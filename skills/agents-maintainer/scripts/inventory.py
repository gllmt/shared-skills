"""List instruction files by byte size and flag links, or show short Git status."""

import argparse
import os
from pathlib import Path
import stat
import subprocess


FILES = (
    "AGENTS.md", "AGENTS.override.md", "CLAUDE.md", "CLAUDE.local.md", "GEMINI.md",
    "SKILL.md", "agents/openai.yaml", ".codex/config.toml", ".codex/agents/*.toml",
    ".gemini/config.json", ".agents/rules.json", ".agents/skills.json", ".agents/agents.json",
    ".agents/rules/**/*.md", ".agent/rules/**/*.md", ".agents/agents/**/*.md",
    ".claude/rules/**/*.md", ".claude/agents/**/*.md", ".claude/commands/**/*.md",
    ".claude/settings.json", ".claude/settings.local.json",
    ".cursorrules", ".cursor/rules/**/*.mdc", ".cursor/rules/**/*.md",
    ".github/copilot-instructions.md", ".github/instructions/**/*.instructions.md",
    ".github/agents/**/*.agent.md", ".github/prompts/**/*.prompt.md",
    ".windsurf/rules/**/*.md",
)
DIRECTORIES = (
    ".agents/rules", ".agents/agents", ".agent/rules", ".agent/skills",
    ".agents/skills", ".claude/skills", ".codex/skills", ".cursor/skills",
    ".claude/rules", ".claude/commands", ".claude/agents", ".codex/agents",
    ".cursor/rules", ".windsurf/rules",
    ".github/instructions", ".github/prompts", ".github/agents",
)
# Include linked parents without scanning unrelated trees such as .github/workflows.
PARENTS = tuple(sorted({directory.partition("/")[0] for directory in DIRECTORIES} | {".gemini"}))


def git(root, *args, stdout=None):
    # A launcher such as a Git hook can override the checkout or pathspec syntax.
    env = os.environ.copy()
    for key in (
        "GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY",
        "GIT_LITERAL_PATHSPECS", "GIT_ICASE_PATHSPECS", "GIT_GLOB_PATHSPECS", "GIT_NOGLOB_PATHSPECS",
    ):
        env.pop(key, None)
    env.update(GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0")
    return subprocess.run([
        "git", "--no-optional-locks", "-c", "core.fsmonitor=false", "-C", str(root), *args,
    ], check=True, env=env, stdout=stdout)


def git_paths(root, patterns):
    paths = git(
        root,
        "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        *(f":(glob)**/{pattern}" for pattern in patterns),
        stdout=subprocess.PIPE,
    ).stdout
    return set(paths.split(b"\0")) - {b""}


def inventory(root):
    root = root.resolve(strict=True)
    files = git_paths(root, FILES)
    # A linked directory may have no extension. Git lists only the link.
    links = git_paths(root, PARENTS + DIRECTORIES + tuple(f"{d}/**" for d in DIRECTORIES))
    entries = {}
    for raw in files | links:
        relative = Path(os.fsdecode(raw))
        # Git can list tracked descendants but omit the link replacing their directory.
        # Stop at the first link from the root and report it once for all descendants.
        linked_parent = next(
            (parent for parent in reversed(relative.parents) if (root / parent).is_symlink()),
            None,
        )
        if linked_parent is not None:
            entries[linked_parent] = "link"
            continue
        try:
            info = (root / relative).lstat()
        except (FileNotFoundError, NotADirectoryError):
            continue
        if stat.S_ISLNK(info.st_mode):
            entries[relative] = "link"
        elif raw in files and stat.S_ISREG(info.st_mode):
            entries[relative] = info.st_size

    for path in sorted(entries, key=os.fsencode):
        yield entries[path], path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--status", action="store_true", help="show short Git status and branch (may run Git filters)",
    )
    parser.add_argument("root", type=Path, help="Git repository or module directory")
    args = parser.parse_args()
    try:
        if args.status:
            git(args.root, "status", "--short", "--branch")
        else:
            for size, path in inventory(args.root):
                print(f"{size:>8}  {str(path)!r}")
    except subprocess.CalledProcessError:
        action = "show status" if args.status else "list candidates"
        parser.exit(1, f"Git could not {action}. Inspect the files directly.\n")
    except OSError as error:
        parser.exit(1, f"{error}\n")
