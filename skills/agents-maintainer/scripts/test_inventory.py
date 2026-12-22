"""Exercise the inventory in disposable Git repositories."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from inventory import git, inventory


class InventoryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = {"HOME": tmp.name, "PATH": os.environ["PATH"], "GIT_CONFIG_NOSYSTEM": "1"}
        isolated = patch.dict(os.environ, env, clear=True)
        isolated.start()
        self.addCleanup(isolated.stop)
        self.repo = Path(tmp.name) / "sample project"
        subprocess.run(["git", "init", "-q", "--template=", self.repo], check=True)
        self.shared = Path(tmp.name) / "shared"
        self.shared.mkdir()
        (self.shared / "AGENTS.md").write_bytes(b"external")

    def link_directories(self, names):
        for name in names:
            path = self.repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.symlink_to(self.shared, target_is_directory=True)

    def test_linked_configuration_directories(self):
        links = (
            ".claude", ".agents", ".agent", ".gemini", ".codex", ".cursor", ".github", ".windsurf",
            "api/.agents/rules", "api/.agents/agents", "api/.agent/rules", "api/.agent/skills",
            "api/.claude/commands", "api/.claude/agents", "api/.codex/agents",
            "api/.github/prompts", "api/.github/agents",
        )
        unrelated = ("api/.github/workflows/other", "api/.claude/cache", "api/.gemini/cache")
        self.link_directories(links + unrelated)
        self.assertCountEqual(inventory(self.repo), [("link", Path(name)) for name in links])

    def test_links_and_regular_files(self):
        links = (
            ".claude/rules/shared", "api/.claude/rules", ".cursor/rules/web/team",
            ".codex/skills/test", ".agents/skills/group/test", ".claude/skills",
            ".agents/rules/group/test", ".agents/agents/team", ".agent/rules/ui",
            ".agent/skills/group/test",
        )
        self.link_directories(links)
        (self.repo / ".claude/rules/local.md").write_bytes(b"local")
        (self.repo / ".agents/skills/README.md").touch()
        (self.repo / ".agents/skills/AGENTS.md").touch()
        (self.repo / ".gitignore").write_text("CLAUDE.local.md\n")
        (self.repo / "CLAUDE.local.md").touch()

        expected = [("link", Path(name)) for name in links]
        expected.append((5, Path(".claude/rules/local.md")))
        expected.append((0, Path(".agents/skills/AGENTS.md")))
        self.assertCountEqual(inventory(self.repo), expected)

    def test_antigravity_files(self):
        names = (
            ".gemini/config.json", ".agents/rules.json", ".agents/skills.json",
            ".agents/agents.json", ".agents/rules/one.md", ".agent/rules/legacy.md",
            ".agents/agents/one.md", "api/.agents/rules/ui/two.md",
            "api/.agent/rules/ui/two.md", "api/.agents/agents/team/two.md",
        )
        for name in (*names, ".gemini/other.json", ".agents/other.md", ".agent/agents/one.md"):
            path = self.repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"test")
        self.assertCountEqual(inventory(self.repo), [(4, Path(name)) for name in names])

    def replace_tracked_directory(self, name, *files):
        directory = self.repo / name
        for filename in files:
            file = directory / filename
            file.parent.mkdir(parents=True, exist_ok=True)
            file.touch()
        subprocess.run(["git", "add", "--", name], cwd=self.repo, check=True)
        target = self.shared / name
        target.parent.mkdir(parents=True, exist_ok=True)
        directory.rename(target)
        directory.symlink_to(target, target_is_directory=True)

    def test_tracked_directory_replaced_by_link(self):
        self.replace_tracked_directory(".claude/rules", "AGENTS.md")
        self.assertEqual(list(inventory(self.repo)), [("link", Path(".claude/rules"))])

    def test_replaced_module_and_skill_report_each_link_once(self):
        self.replace_tracked_directory("packages/api", "AGENTS.md", "sub/CLAUDE.md")
        self.replace_tracked_directory("skills/example", "SKILL.md", "agents/openai.yaml")
        self.assertEqual(list(inventory(self.repo)), [
            ("link", Path("packages/api")),
            ("link", Path("skills/example")),
        ])

    def test_ignored_link_above_tracked_rules(self):
        self.replace_tracked_directory(".claude/rules", "a.md", "b.md")
        (self.repo / ".gitignore").write_text(".claude/\n")
        self.assertEqual(list(inventory(self.repo)), [("link", Path(".claude/rules"))])

    def test_first_link_above_tracked_rules(self):
        self.replace_tracked_directory("api", ".agents/rules/ui/test.md", ".gemini/config.json")
        rules = self.shared / "api/.agents/rules"
        rules.rename(self.shared / "rules")
        rules.symlink_to(self.shared / "rules", target_is_directory=True)
        self.assertEqual(list(inventory(self.repo)), [("link", Path("api"))])

    def test_current_sizes_and_deleted_files(self):
        guidance = self.repo / "AGENTS.md"
        guidance.touch()
        deleted = self.repo / "CLAUDE.md"
        deleted.touch()
        subprocess.run(["git", "add", "--", "AGENTS.md", "CLAUDE.md"], cwd=self.repo, check=True)
        guidance.write_bytes(b"\xc3\xa9")
        deleted.unlink()
        (self.repo / ".gitignore").write_text("*.md\n")
        (self.repo / "AGENTS.override.md").touch()

        self.assertEqual(list(inventory(self.repo)), [(2, Path("AGENTS.md"))])

    def test_module_scope_and_skill_metadata(self):
        (self.repo / "AGENTS.md").touch()
        module = self.repo / "module"
        skill = module / ".agents/skills/example"
        (skill / "agents").mkdir(parents=True)
        (skill / "SKILL.md").touch()
        (skill / "agents/openai.yaml").write_bytes(b"example")
        (module / "CLAUDE.md").symlink_to(self.shared / "missing.md")

        self.assertCountEqual(inventory(module), [
            (0, Path(".agents/skills/example/SKILL.md")),
            (7, Path(".agents/skills/example/agents/openai.yaml")),
            ("link", Path("CLAUDE.md")),
        ])

    def test_explicit_target_wins_over_inherited_git_directory(self):
        subprocess.run(["git", "init", "-q", "--template=", self.shared], check=True)
        (self.repo / "SKILL.md").touch()
        inherited = {"GIT_DIR": str(self.shared / ".git"), "GIT_WORK_TREE": str(self.shared)}
        with patch.dict(os.environ, inherited):
            self.assertEqual(list(inventory(self.repo)), [(0, Path("SKILL.md"))])

    def test_inherited_git_paths_and_pathspecs_are_ignored(self):
        (self.repo / "AGENTS.md").touch()
        (self.repo / "api").mkdir()
        (self.repo / "api/agents.md").touch()
        invalid_path = str(self.shared / "AGENTS.md")
        inherited = {
            "GIT_COMMON_DIR": invalid_path, "GIT_INDEX_FILE": invalid_path,
            "GIT_OBJECT_DIRECTORY": invalid_path, "GIT_LITERAL_PATHSPECS": "1",
            "GIT_ICASE_PATHSPECS": "1", "GIT_GLOB_PATHSPECS": "1", "GIT_NOGLOB_PATHSPECS": "1",
        }
        for key, value in inherited.items():
            with self.subTest(key=key), patch.dict(os.environ, {key: value}):
                self.assertEqual(list(inventory(self.repo)), [(0, Path("AGENTS.md"))])

    def test_git_options_and_environment(self):
        inherited = {
            "GIT_NO_LAZY_FETCH": "0", "GIT_TERMINAL_PROMPT": "1",
            "GIT_GLOB_PATHSPECS": "1", "GIT_NOGLOB_PATHSPECS": "1",
        }
        with patch.dict(os.environ, inherited), patch("subprocess.run") as run:
            git(self.repo, "status", "--short", "--branch")
        args = run.call_args.args[0]
        self.assertIn("--no-optional-locks", args)
        self.assertIn("core.fsmonitor=false", args)
        env = run.call_args.kwargs["env"]
        self.assertEqual(env["GIT_NO_LAZY_FETCH"], "1")
        self.assertEqual(env["GIT_TERMINAL_PROMPT"], "0")
        self.assertNotIn("GIT_GLOB_PATHSPECS", env)
        self.assertNotIn("GIT_NOGLOB_PATHSPECS", env)

    def run_cli(self, *args):
        script = Path(__file__).resolve().with_name("inventory.py")
        return subprocess.run(
            [sys.executable, "-IS", script, *args, self.repo], cwd=self.shared,
            capture_output=True, text=True, check=True,
        )

    def test_cli_status_from_another_repo_preserves_target_index(self):
        subprocess.run(["git", "init", "-q", "--template=", self.shared], check=True)
        guidance = self.repo / "SKILL.md"
        guidance.write_bytes(b"test")
        subprocess.run(["git", "add", "--", "SKILL.md"], cwd=self.repo, check=True)
        # A stale timestamp normally causes status to refresh the index.
        os.utime(guidance, (1000, 1000))
        index = self.repo / ".git/index"
        before = (index.stat().st_mtime_ns, index.read_bytes())
        inherited = {"GIT_DIR": str(self.shared / ".git"), "GIT_WORK_TREE": str(self.shared)}
        with patch.dict(os.environ, inherited):
            result = self.run_cli("--status")
        self.assertTrue(result.stdout.startswith("## "))
        self.assertEqual(result.stdout.splitlines()[1:], ["A  SKILL.md"])
        self.assertEqual(result.stderr, "")
        self.assertEqual((index.stat().st_mtime_ns, index.read_bytes()), before)

    def test_cli_prints_only_sizes_and_quoted_relative_paths(self):
        (self.repo / "AGENTS.md").write_bytes(b"private text")
        (self.repo / "CLAUDE.md").symlink_to(self.shared / "AGENTS.md")
        result = self.run_cli()
        self.assertEqual(result.stdout, "      12  'AGENTS.md'\n    link  'CLAUDE.md'\n")
        self.assertEqual(result.stderr, "")


if __name__ == "__main__":
    unittest.main()
