"""Run with python3 -IBS scripts/test_memory.py. Synthetic data only."""
import contextlib
import datetime as dt
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import collect
import memory as mem

TOPIC = """# Accent handling

Updated: 2026-04-04
Source: sample issue 42
Summary: Test accented and unaccented queries.

## Evidence
The fallback used to drop accents.
"""

CARD = """# Search

Updated: 2026-04-04
Source: sample issue 42
Summary: Search passes unit tests. Product has not signed off.

## Goal
Find the same items with either spelling.

## Current
- Checked locally.
- Review requested.

## Waiting for
Product review of matching behavior.

## Next
Check review comments before merging.

## Decisions
Keep the old fallback until acceptance.
"""


def snapshot(root):
    return {str(p.relative_to(root)): (p.stat().st_mtime_ns, p.read_bytes())
            for p in root.rglob("*") if p.is_file()}


def capture(fn, *args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        fn(*args)
    return out.getvalue()


class LocalMemory(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name).resolve()
        self.root = self.directory / "private data"
        mem.init(self.root)
        self.base = mem.open_scope(self.root, "work")
        self.env = dict(os.environ, HOME=str(self.directory), CUSTOM_MEMORY_DIR=str(self.root),
                        CUSTOM_MEMORY_STATE=str(self.directory / "state"))

    def cli(self, *args, script="memory.py", stdin="", code=0):
        result = subprocess.run([sys.executable, "-IBS", str(HERE / script), *args],
                                input=stdin, text=True, capture_output=True,
                                cwd=self.directory, env=self.env, timeout=10)
        self.assertEqual(result.returncode, code, result.stderr + result.stdout)
        return result.stdout + result.stderr


class TestMemory(LocalMemory):
    def test_index_is_readable_but_reserved_even_with_a_version(self):
        index = self.base / "memory/INDEX.md"
        version = mem.digest(index.read_bytes())
        before = snapshot(self.root)
        for name in ("memory/index.md", "memory/INDEX.md"):
            for expected in ("new", version):
                result = self.cli("save", "work", name, "--expect", expected, stdin=TOPIC, code=1)
                self.assertIn("reserved", result)
        self.assertIn(version, self.cli("read", "work", "memory/INDEX.md"))
        self.assertEqual(before, snapshot(self.root))
        mem.save(self.base, "memory/query-index.md", TOPIC)

    def test_legacy_index_collision_never_overwrites_a_topic(self):
        index = self.base / "memory/INDEX.md"
        index.unlink()
        (self.base / "memory/index.md").write_text(TOPIC)
        for name in ("index.md", "INDEX.md"):
            before = snapshot(self.root)
            self.assertIn(name, self.cli("check", "work", code=1))
            self.cli("index", "work", code=1)
            self.cli("save", "work", "memory/new.md", stdin=TOPIC, code=1)
            self.assertEqual(before, snapshot(self.root))
            if name == "index.md":
                (self.base / "memory/index.md").rename(index)

    def test_crlf_read_preserves_byte_versions_and_journal(self):
        version = mem.save(self.base, "projects/search.md", CARD, machine="desktop")
        mem.save(self.base, "memory/accents.md", TOPIC)
        for path in [self.root / ".custom-memory", *self.base.rglob("*.md")]:
            path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
        before = snapshot(self.root)
        self.cli("check", "work")
        self.assertIn("Waiting for: Product review", self.cli("daily", "work", "--date", "2026-04-04"))
        self.cli("save", "work", "projects/search.md", "--expect", version, stdin=CARD, code=1)
        current = mem.digest((self.base / "projects/search.md").read_bytes())
        self.assertIn(current, self.cli("read", "work", "projects/search.md"))
        self.assertEqual(before, snapshot(self.root))
        self.cli("save", "work", "projects/search.md", "--expect", current, "--journal", "desktop",
                 stdin=CARD.replace("Product review", "Second review"))
        daily = self.cli("daily", "work", "--date", "2026-04-04")
        self.assertEqual(daily.count("## search ["), 2)
        self.assertIn("Waiting for: Second review", daily)

    def test_encoding_errors_are_local_and_block_partial_index_writes(self):
        mem.save(self.base, "memory/accents.md", TOPIC)
        mem.save(self.base, "projects/search.md", CARD, machine="desktop")
        names = ("memory/bad.md", "journal/2026-04-04-bad.md", "projects/bad.md")
        for name in names:
            (self.base / name).write_bytes(b"bad \xe9")
        before = snapshot(self.root)
        result = self.cli("check", "work", code=1)
        for name in names:
            self.assertIn(name, result)
        daily = self.cli("daily", "work", "--date", "2026-04-04")
        self.assertIn("Product review", daily)
        self.assertIn("projects/bad.md", daily)
        self.assertIn("journal/2026-04-04-bad.md", daily)
        resumed = self.cli("resume", "work", "search")
        self.assertIn("Test accented", resumed)
        self.assertIn("memory/bad.md", resumed)
        self.assertIn("UTF-8", resumed)
        self.assertIn("Product review", resumed)
        self.assertIn("memory/bad.md", self.cli("index", "work", code=1))
        self.cli("save", "work", "memory/new.md", stdin=TOPIC, code=1)
        self.assertEqual(snapshot(self.root), before)

    def test_unchanged_journal_is_reported(self):
        args = ("save", "work", "projects/search.md", "--journal", "desktop")
        self.cli(*args, stdin=CARD)
        before = snapshot(self.root)
        result = self.cli(*args, "--expect", mem.digest(CARD.encode()), stdin=CARD)
        self.assertIn("Journal unchanged", result)
        self.assertNotIn("Warning:", result)
        self.assertEqual(before, snapshot(self.root))

    def test_git_ssh_and_technical_labels_are_not_credentials(self):
        for line in ("ssh://git@github.com/acme/search.git", "ssh://git@example.invalid:22/group/repo",
                     "Next: password: reset flow", "Waiting for: secret: rotation"):
            mem.check_sensitive(line)
            self.assertEqual(collect.clean(line), line)
        for line in ("git@example.invalid/repo/path", "secret: rotation-123", "password: reset flow 123",
                     "password=reset", "password: reset", "secret: rotation"):
            with self.assertRaises(ValueError):
                mem.check_sensitive(line)

    def test_version_git_and_sensitive_line(self):
        technical = "Updated react@18.3.1 in git@github.com:acme/search.git at 2026-04-04 10:30"
        self.cli("save", "work", "projects/search.md", stdin=CARD + technical)
        self.assertIn(technical, self.cli("resume", "work", "search"))
        for contact in ("report@example.invalid", "git@example.invalid", "a.b+qa@sub.example.invalid"):
            result = self.cli("save", "work", "projects/new.md", stdin=CARD + contact, code=1)
            self.assertIn(f"line {len(CARD.splitlines()) + 1}", result)
            self.assertNotIn(contact, result)

    def test_unexpected_filenames_do_not_block_valid_records(self):
        self.cli("save", "work", "projects/search.md", "--journal", "laptop", stdin=CARD)
        invalid = ["memory/Search conflict.md", "projects/README.md",
                   "journal/2026-04-05 notes.md", "journal/2026-02-31.md"]
        for name in invalid:
            (self.base / name).write_text("unrelated content")
        before = snapshot(self.root)
        resume = self.cli("resume", "work", "search")
        daily = self.cli("daily", "work", "--date", "2026-04-04")
        check = self.cli("check", "work", code=1)
        for name in invalid:
            self.assertIn(name, check)
            self.assertIn(name, resume + daily)
        for result in (resume, daily):
            self.assertIn("Product review", result)
            self.assertNotIn("unrelated content", result)
        self.assertEqual(before, snapshot(self.root))

    def test_journal_path_and_local_date_warning(self):
        today = dt.date.today()
        for name, date in (("current", today), ("past", today - dt.timedelta(days=1))):
            result = self.cli("save", "work", f"projects/{name}.md", "--journal", "desktop",
                              stdin=CARD.replace("2026-04-04", str(date)))
            path = self.base / f"journal/{date}-desktop.md"
            self.assertIn(str(path), result)
            self.assertTrue(path.is_file())
            self.assertEqual("Warning:" in result, name == "past")

    def test_recent_drafts_include_same_machine_and_can_expand(self):
        mem.save(self.base, "projects/search.md", CARD)
        for i in range(8):
            day = "2026-04-04" if i else "2026-04-03"
            mem.apply_change(mem.prepare_entry(self.base, day, "laptop", "search", f"Draft item {i}",
                                               "codex" if i % 2 else "claude", f"draft-{i}"))
        mem.apply_change(mem.prepare_entry(self.base, day, "laptop", "other", "Other project",
                                           "claude", "draft-9"))
        result = self.cli("resume", "work", "search")
        self.assertIn("2 more drafts omitted", result)
        self.assertEqual(result.count("Draft item"), 5)
        self.assertIn("Draft item 6", result)
        self.assertIn("Draft item 7", result)
        full = self.cli("resume", "work", "search", "--all-drafts")
        self.assertEqual(full.count("Draft item"), 7)
        self.assertNotIn("Draft item 0", full)
        self.assertNotIn("Other project", full)

    def test_init_declines_existing_root_and_nonempty_folder(self):
        before = snapshot(self.directory)
        for directory in (self.root, self.directory):
            with self.assertRaises(ValueError):
                mem.init(directory)
        self.assertEqual(snapshot(self.directory), before)

    def test_resume_five_days_later_in_another_client(self):
        self.cli("save", "work", "projects/search.md", "--journal", "desktop", stdin=CARD)
        self.cli("save", "work", "memory/accents.md", stdin=TOPIC)
        before = snapshot(self.root)
        result = self.cli("resume", "work", "search")
        self.assertIn("Product review", result)
        self.assertIn("Test accented", result)
        self.assertNotIn("drop accents", result)
        self.assertIn("drop accents", self.cli("read", "work", "memory/accents.md"))
        self.assertNotIn("Product review", self.cli("resume", "personal", "search"))
        daily = self.cli("daily", "work", "--date", "2026-04-09")
        self.assertIn("Check review comments", daily)
        self.assertIn("Coverage unknown", daily)
        self.cli("check", "work")
        self.assertEqual(snapshot(self.root), before)

    def test_cannot_overwrite_unseen_changes(self):
        path = "projects/search.md"
        v1 = mem.save(self.base, path, CARD)
        replacement = CARD.replace("Product review", "Design review")
        mem.save(self.base, path, replacement, v1)
        for expected in ("new", v1):
            with self.assertRaisesRegex(ValueError, "changed"):
                mem.save(self.base, path, CARD, expected)
        self.assertEqual(mem.read(self.base / path), replacement)

    def test_concurrent_writers_do_not_drop_a_change(self):
        version = mem.save(self.base, "projects/search.md", CARD)
        command = [sys.executable, "-IBS", str(HERE / "memory.py"), "save", "work",
                   "projects/search.md", "--expect", version]
        writers = [subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, text=True, env=self.env) for _ in range(2)]
        for idx, writer in enumerate(writers):
            writer.stdin.write(CARD + f"\nEdit {idx}\n")
            writer.stdin.close()
        for writer in writers:
            writer.wait(timeout=10)
            writer.stdout.close()
            writer.stderr.close()
        self.assertEqual(sorted(w.returncode for w in writers), [0, 1])
        self.assertEqual(mem.read(self.base / "projects/search.md").count("Edit "), 1)

    def test_index_check_and_recovery(self):
        mem.save(self.base, "memory/accents.md", TOPIC)
        index = self.base / "memory/INDEX.md"
        original = mem.read(index)
        index.write_text("stale")
        self.assertIn("stale", self.cli("check", "work", code=1))
        self.assertIn("Test accented", self.cli("resume", "work"))
        self.assertEqual(mem.read(index), "stale")
        self.cli("index", "work")
        self.assertEqual(mem.read(index), original)
        before = snapshot(self.root)
        self.cli("index", "work")
        self.assertEqual(before, snapshot(self.root))

    def test_quality_limits_do_not_cut_off_content(self):
        mem.save(self.base, "memory/accents.md", TOPIC.replace("Test", "a" * 161))
        mem.save(self.base, "projects/search.md",
                 CARD.replace("- Checked locally.", "- Check\n" * 16) + ("z" * 15001))
        issues = list(mem.check(self.base))
        self.assertEqual(len(issues), 3)
        self.assertIn("z" * 15001, mem.read(self.base / "projects/search.md"))

    def test_journal_idempotent_per_machine_and_day(self):
        v1 = mem.save(self.base, "projects/search.md", CARD, machine="desktop")
        mem.save(self.base, "projects/search.md", CARD, v1, "desktop")
        mem.save(self.base, "projects/search.md", CARD, v1, "laptop")
        daily = capture(mem.daily, self.base, dt.date(2026, 4, 4))
        self.assertEqual(daily.count("## search ["), 2)
        self.assertIn("desktop", daily)
        self.assertIn("laptop", daily)

    def test_manual_journal_is_preserved(self):
        name = "journal/2026-04-04-local.md"
        mem.save(self.base, name, TOPIC)
        with self.assertRaisesRegex(ValueError, "hand-written"):
            mem.save(self.base, "projects/search.md", CARD, machine="local")
        self.assertEqual(mem.read(self.base / name), TOPIC)
        self.assertFalse((self.base / "projects/search.md").exists())

    def test_week_includes_each_project_once_and_all_machines(self):
        version = mem.save(self.base, "projects/search.md", CARD, machine="desktop")
        later = CARD.replace("2026-04-04", "2026-04-09")
        mem.save(self.base, "projects/search.md", later, version, "laptop")
        week = self.cli("daily", "work", "--date", "2026-04-09", "--days", "7")
        self.assertIn("2026-04-04-desktop", week)
        self.assertIn("2026-04-09-laptop", week)
        self.assertEqual(week.count("search (2026-04-09)"), 1)
        self.assertEqual(week.count("Coverage unknown"), 5)

    def test_git_clone_with_missing_empty_directories(self):
        (self.base / "projects").rmdir()
        self.cli("save", "work", "projects/search.md", stdin=CARD)
        self.assertIn("review comments", self.cli("resume", "work", "search"))

    def test_captures_sources_and_invalid_paths(self):
        for folder in ("notes", "inbox", "sources"):
            version = mem.save(self.base, folder + "/search.md", TOPIC)
        with self.assertRaises(ValueError):
            mem.save(self.base, "sources/search.md", TOPIC + "changed", version)
        for name in ("../escape.md", "notes/../outside.md", "/tmp/file.md", "memory/INDEX.md",
                     "other/item.md", "journal/2026-02-31.md", "notes/a.txt"):
            with self.assertRaises(ValueError):
                mem.save(self.base, name, TOPIC)

    def test_symlinks_and_hardlinks_rejected(self):
        external = self.directory / "outside"
        external.write_text("unrelated")
        for i in ("linked", "hard"):
            path = self.base / ("notes/" + i + ".md")
            if i == "linked":
                path.symlink_to(external)
            else:
                os.link(external, path)
            with self.assertRaises(ValueError):
                mem.target(self.base, "notes/" + path.name)
        (self.base / "projects").rmdir()
        (self.base / "projects").symlink_to(self.directory)
        self.cli("save", "work", "projects/search.md", stdin=CARD, code=1)
        self.assertEqual(external.read_text(), "unrelated")
        self.assertFalse((self.directory / "search.md").exists())

    def test_missing_metadata_and_sensitive_text(self):
        before = snapshot(self.root)
        for text in ("", "untitled", CARD.replace("## Next", "## Later"), CARD.replace("Source:", ""),
                     CARD + "\ntest@example.invalid", CARD + "\napi_key=example"):
            with self.assertRaises(ValueError):
                mem.save(self.base, "projects/search.md", text)
        self.assertEqual(snapshot(self.root), before)


class TestSetup(LocalMemory):
    def setUp(self):
        super().setUp()
        del self.env["CUSTOM_MEMORY_DIR"]
        del self.env["CUSTOM_MEMORY_STATE"]
        self.default = self.directory / ".custom-memory"
        self.state = self.directory / ".local/state/custom-memory"
        self.codex = self.directory / ".agents/skills/custom-memory"
        self.claude = self.directory / ".claude/skills/custom-memory"

    def test_show_uses_explicit_root_and_rejects_mutation_flags(self):
        result = self.cli("--show", "--root", self.root, script="setup.py")
        self.assertIn(str(self.root), result)
        self.assertIn("Initialized: True", result)
        self.cli("--show", "--apply", script="setup.py", code=1)
        self.cli("--show", "--clients", "both", script="setup.py", code=1)
        self.assertFalse(self.state.exists())

    def test_machine_must_fit_the_dated_filename(self):
        for size, code in ((90, 1), (89, 0)):
            self.cli("--mode", "journal", "--machine", "x" * size, script="setup.py", code=code)
        self.assertFalse(self.state.exists())

    def test_setup_checks_both_clients_before_creating_any_files(self):
        self.claude.parent.mkdir(parents=True)
        self.claude.parent.chmod(0o555)
        self.addCleanup(self.claude.parent.chmod, 0o755)
        if os.access(self.claude.parent, os.W_OK):
            # Privileged test processes can write through mode bits.
            self.claude.parent.rmdir()
            self.claude.parent.touch()
        for flags in ([], ["--apply"]):
            result = self.cli("--clients", "both", "--mode", "manual", *flags, script="setup.py", code=1)
            self.assertIn(str(self.claude.parent), result)
            for path in (self.codex, self.default, self.state):
                self.assertFalse(path.exists())

    def test_setup_never_locks_a_case_alias_of_new_state(self):
        state = self.directory / "Private"
        self.env["CUSTOM_MEMORY_STATE"] = str(state)
        store = self.directory / "private"
        case_sensitive = not (self.directory / "PRIVATE DATA").exists()
        self.cli("--mode", "manual", "--root", store, "--apply", script="setup.py",
                 code=0 if case_sensitive else 1)
        self.assertEqual((store / ".custom-memory").exists(), case_sensitive)

    def test_preview_cancel_and_show_leave_home_unchanged(self):
        before = snapshot(self.directory)
        self.assertIn("Initialized: False", self.cli("--show", script="setup.py"))
        self.assertIn("Preview only", self.cli("--mode", "manual", "--clients", "both", script="setup.py"))
        self.assertIn("Preview only", self.cli(script="setup.py", stdin="both\n\njournal\nlaptop\nno\n"))
        self.assertEqual(before, snapshot(self.directory))
        for folder in (self.default, self.state, self.codex, self.claude):
            self.assertFalse(folder.exists())

    def test_wizard_installs_two_clients_and_preserves_notes(self):
        answers = "both\n\njournal\nlaptop\nyes\n"
        self.cli(script="setup.py", stdin=answers)
        self.assertIn("Journal machine: laptop", self.cli("--show", script="setup.py"))
        save = self.cli("save", "work", "projects/search.md", stdin=CARD,
                        script=self.codex / "scripts/memory.py")
        self.assertIn(str(self.default / "work/journal/2026-04-04-laptop.md"), save)
        self.cli("save", "work", "projects/other.md", "--no-journal", stdin=CARD)
        self.cli("save", "work", "memory/accents.md", stdin=TOPIC)
        report = self.cli("daily", "work", "--date", "2026-04-04",
                          script=self.claude / "scripts/memory.py")
        self.assertEqual(report.count("## search ["), 1)
        self.assertNotIn("## other [", report)
        before = snapshot(self.directory)
        self.cli(script="setup.py", stdin=answers)
        self.assertEqual(before, snapshot(self.directory))
        self.assertEqual(list(self.state.iterdir()), [self.state / "settings"])
        self.assertTrue((self.codex / "references/setup.md").is_file())
        self.assertFalse((self.default / ".git").exists())

    def test_manual_and_override_are_explicit(self):
        self.cli("--mode", "manual", "--root", self.root, "--apply", script="setup.py")
        self.cli("save", "personal", "projects/search.md", stdin=CARD)
        self.assertFalse(list((self.root / "personal/journal").iterdir()))
        self.cli("--mode", "journal", "--machine", "laptop", "--root", self.root, "--apply",
                 script="setup.py")
        other = self.directory / "another store"
        self.env["CUSTOM_MEMORY_DIR"] = str(other)
        self.cli("init")
        self.assertIn("Environment overrides", self.cli("--show", script="setup.py"))
        self.cli("save", "work", "projects/search.md", stdin=CARD)
        self.assertFalse(list((other / "work/journal").iterdir()))
        self.assertFalse((self.root / "work/projects/search.md").exists())
        self.cli("--mode", "manual", "--root", self.root, "--apply", script="setup.py", code=1)

    def test_clients_sharing_a_skills_directory_install_once(self):
        self.codex.parent.mkdir(parents=True)
        self.claude.parent.parent.mkdir()
        self.claude.parent.symlink_to(self.codex.parent)
        output = self.cli("--mode", "manual", "--clients", "both", "--apply", script="setup.py")
        self.assertEqual(output.count("Install:"), 1)
        self.assertTrue((self.claude / "SKILL.md").samefile(self.codex / "SKILL.md"))
        self.cli("check", "work", script=self.claude / "scripts/memory.py")

    def test_preserve_other_folders_and_existing_installations(self):
        unrelated = self.directory / "other data"
        unrelated.mkdir()
        (unrelated / "notes.md").write_text("preserve")
        link = self.directory / "link"
        link.symlink_to(self.root)
        args = ("--mode", "manual", "--apply")
        for path in (unrelated, link, self.state, self.codex / "data"):
            self.cli(*args, "--root", path, script="setup.py", code=1)
        self.claude.mkdir(parents=True)
        (self.claude / "SKILL.md").write_text("local edits")
        before = snapshot(self.directory)
        self.cli(*args, "--clients", "both", script="setup.py", code=1)
        self.assertEqual(before, snapshot(self.directory))
        self.assertFalse(self.default.exists())
        self.assertFalse(self.codex.exists())

    def test_hourly_enrolls_without_sending_or_resetting_offsets(self):
        sessions = self.directory / "sessions"
        sessions.mkdir()
        log = sessions / "rollout-sample.jsonl"
        log.write_text("existing data\n")
        stub = self.directory / "fake processor"
        stub.write_text('#!/bin/sh\ntouch "$HOME/called"\n')
        stub.chmod(0o700)
        args = ("--mode", "hourly", "--machine", "laptop", "--profile", "sample", "--scope", "work",
                "--project", "search", "--source", "codex", "--directory", sessions,
                "--workspace", self.directory)
        self.cli(*args, "--apply", script="setup.py", code=1)
        self.assertFalse(self.default.exists())
        preview = self.cli(*args, "--program", stub, script="setup.py")
        self.assertIn("Dry run:", preview)
        self.assertIn("--limit 1 --program", preview)
        self.assertFalse(self.state.exists())
        self.cli(*args, "--program", stub, "--apply", script="setup.py")
        profile = self.state / "sample.json"
        saved = mem.read(profile)
        self.assertEqual(next(iter(json.loads(saved)["cursors"].values()))["end"], log.stat().st_size)
        log.write_text("existing data\nadditional data\n")
        self.cli(*args, "--program", stub, "--apply", script="setup.py")
        self.assertEqual(saved, mem.read(profile))
        self.assertIn("external schedule", self.cli("--show", script="setup.py"))
        conflicting = tuple("other" if arg == "search" else arg for arg in args)
        self.cli(*conflicting, "--program", stub, "--apply", script="setup.py", code=1)
        self.assertEqual(saved, mem.read(profile))
        self.assertFalse((self.directory / "called").exists())
        self.assertIn("Last run: never", self.cli("status", "sample", script="collect.py"))


def message(text, role="user"):
    return {"type": "event_msg", "payload": {"type": role + "_message", "message": text}}


class TestCollection(LocalMemory):
    def setUp(self):
        super().setUp()
        self.folder = self.directory / "sessions"
        self.folder.mkdir()
        self.log = self.folder / "rollout-sample.jsonl"
        self.state = self.directory / "state" / "sample.json"
        self.meta = {"type": "session_meta", "payload": {"cwd": str(self.directory)}}
        self.config = {"client": "codex", "workspace": str(self.directory)}

    def rows(self, *rows):
        with self.log.open("a", encoding="utf-8") as handle:
            for row in rows:
                handle.write(json.dumps(row) + "\n")

    def selection(self, cursor=None):
        return collect.session(self.log, self.config, cursor or {}, self.log.stat().st_size)[0]

    def enroll(self):
        self.cli("enroll", "sample", "work", "search", "desktop", "codex",
                 str(self.folder), "--workspace", str(self.directory), script="collect.py")
        # Simulate the passage of time without waiting or touching real sessions.
        data = json.loads(mem.read(self.state))
        data["started"] -= 3600
        mem.replace(self.state, json.dumps(data))

    def idle(self):
        when = time.time() - 1500
        os.utime(self.log, (when, when))

    def processor(self, summary="Local checks passed"):
        stub = self.directory / "processor"
        stub.write_text('#!/bin/sh\ncat >/dev/null\necho used >> "$HOME/calls"\ncat "$HOME/response"\n')
        stub.chmod(0o700)
        (self.directory / "response").write_text(json.dumps(dict(summary=summary, waiting="", next="", lesson="")))
        return "tick", "sample", "--program", str(stub)

    def test_equal_size_exports_are_distinct_and_replay_is_free(self):
        sizes = set()
        for profile in ("first", "other"):
            directory = self.folder / profile
            directory.mkdir()
            self.cli("enroll", profile, "work", "search", "desktop", "antigravity", directory,
                     script="collect.py")
            state = self.state.with_name(profile + ".json")
            data = json.loads(mem.read(state))
            data["started"] -= 3600
            mem.replace(state, json.dumps(data))
            self.log = directory / "transcript_full.jsonl"
            self.rows({"type": "USER_INPUT", "content": profile},
                      {"type": "USER_INPUT", "content": "Finish"})
            self.idle()
            sizes.add(self.log.stat().st_size)
            command = ("tick", profile, *self.processor(profile)[2:])
            self.cli(*command, script="collect.py")
            # Simulate interruption between the journal append and the cursor checkpoint.
            mem.replace(state, json.dumps(data))
            self.cli(*command, script="collect.py")
            self.assertIn("0 eligible", self.cli("tick", profile, script="collect.py"))
        self.assertEqual(len(sizes), 1)
        journal = self.cli("resume", "work", "search")
        for profile in ("first", "other"):
            self.assertEqual(journal.count("Draft: " + profile), 1)
        self.assertNotIn(str(self.directory), journal)
        self.assertEqual((self.directory / "calls").read_text().splitlines(), ["used", "used"])

    def test_journal_conflict_does_not_spend_attempts(self):
        self.enroll()
        self.rows(self.meta, message("First"), message("Second"))
        self.idle()
        day = dt.date.fromtimestamp(self.log.stat().st_mtime)
        journal = self.base / f"journal/{day}-desktop.md"
        journal.write_text("Manual notes")
        command = self.processor()
        for args in (command[:2], command, command, command):
            output = self.cli(*args, script="collect.py", code=1)
            self.assertIn("hand-written", output)
            self.assertNotIn("Manual notes", output)
        self.assertNotIn("attempts", mem.read(self.state))
        self.assertFalse((self.directory / "calls").exists())
        self.assertEqual(mem.read(journal), "Manual notes")
        journal.rename(journal.with_name(f"{day}-manual.md"))
        self.cli(*command, script="collect.py")
        self.assertIn("Local checks passed", mem.read(journal))
        self.assertEqual((self.directory / "calls").read_text().splitlines(), ["used"])

    def test_enrollment_and_existing_profiles_check_machine_and_state(self):
        args = ("enroll", "sample", "work", "search")
        source = ("codex", str(self.folder), "--workspace", str(self.directory))
        self.cli(*args, "a" * 90, *source, script="collect.py", code=1)
        with patch.dict(self.env, CUSTOM_MEMORY_STATE=str(self.root / "state")):
            self.cli(*args, "desktop", *source, script="collect.py", code=1)
            self.assertFalse((self.root / "state").exists())
        self.enroll()
        self.rows(self.meta, message("First"), message("Second"))
        self.idle()
        data = json.loads(mem.read(self.state))
        data["config"]["machine"] = "a" * 90
        mem.replace(self.state, json.dumps(data))
        command = self.processor()
        self.assertIn("89", self.cli(*command, script="collect.py", code=1))
        data["config"]["machine"] = "desktop"
        moved = self.root / "sample.json"
        mem.replace(moved, json.dumps(data))
        before = snapshot(self.root)
        self.env["CUSTOM_MEMORY_STATE"] = str(self.root)
        self.assertIn("separate", self.cli(*command, script="collect.py", code=1))
        self.assertEqual(before, snapshot(self.root))
        self.assertFalse((self.directory / "calls").exists())

    def test_workspace_aliases_must_still_point_to_the_enrolled_directory(self):
        link = self.directory / "link"
        link.symlink_to(self.directory, target_is_directory=True)
        for client in ("claude", "codex"):
            self.config["client"] = client
            def meta(cwd):
                if client == "claude":
                    return {"type": "user", "message": {"content": "Check"}, "cwd": cwd}
                return {"type": "turn_context", "payload": {"cwd": cwd}}
            self.log.unlink(missing_ok=True)
            self.rows(meta(str(link)), meta(str(self.directory)), message("First"), message("Second"))
            self.assertIsNotNone(self.selection())
            link.unlink()
            self.assertIsNone(self.selection())
            link.symlink_to(self.folder, target_is_directory=True)
            self.assertIsNone(self.selection())
            link.unlink()
            link.symlink_to(self.directory, target_is_directory=True)
            self.rows(meta("."))
            self.assertIsNone(self.selection())

    def test_complete_metadata_is_removed_before_filtering(self):
        prefix = "<system-reminder>internal\ninstructions</system-reminder>\n"
        self.rows(self.meta, message(prefix + "First"), message(prefix + "Second"),
                  message(prefix + "# AGENTS.md instructions"), message("<system-reminder>incomplete"),
                  message("hidden</system-reminder>"), message("<t3_context id='a'>hidden"))
        self.assertEqual([x["text"] for x in self.selection()["messages"]], ["First", "Second"])
        header = "-----begin " + "private key-----"
        self.assertNotIn("sensitive body", collect.clean(header + "\nsensitive body"))

    def test_null_content_and_invalid_structures(self):
        self.config["client"] = "claude"
        self.rows({"type": "user", "cwd": str(self.directory), "message": {"content": "First"}},
                  {"type": "assistant", "message": {"content": None}},
                  {"type": "user", "message": {"content": "Second"}})
        self.assertEqual([x["text"] for x in self.selection()["messages"]], ["First", "Second"])
        for kind, row in (("antigravity", {"type": "USER_INPUT", "content": None}),
                          ("codex", {"type": "response_item", "payload": {"type": "message",
                           "role": "assistant", "content": None}})):
            self.assertFalse(collect.extract(kind, row)[1])
        self.rows({"type": "user", "cwd": ["invalid"], "message": {"content": "hidden"}})
        self.assertIsNone(self.selection())

    def test_old_imports_are_counted(self):
        self.enroll()
        self.rows(self.meta, message("First"), message("Second"))
        when = time.time() - 7200
        os.utime(self.log, (when, when))
        self.assertIn("pre-enrollment=1", self.cli(*self.processor(), script="collect.py"))
        self.assertIn("pre-enrollment=1", self.cli("status", "sample", script="collect.py"))
        self.assertFalse((self.directory / "calls").exists())

    def test_upgrade_rechecks_skips_but_preserves_offsets(self):
        self.rows(self.meta, message("Already excluded"))
        self.enroll()
        self.rows(message("<system-reminder>metadata</system-reminder>First"), message("Second"))
        self.idle()
        state = json.loads(mem.read(self.state))
        cursor = next(iter(state["cursors"].values()))
        cursor.update(reason="too-short", inspected=[self.log.stat().st_mtime_ns, self.log.stat().st_size])
        mem.replace(self.state, json.dumps(state))
        self.assertIn("1 eligible", self.cli("tick", "sample", script="collect.py"))
        with patch.dict(os.environ, self.env), \
                patch.object(collect, "summarize", return_value="Draft: Ready") as processor:
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(collect.tick(self.state, state, "/unused", 1), 0)
                self.assertEqual(collect.tick(self.state, state, "/unused", 1), 0)
            processor.assert_called_once()
            sent = processor.call_args.args[0]["messages"]
            self.assertEqual([m["text"] for m in sent], ["First", "Second"])

    def test_journal_is_checked_again_after_processing(self):
        self.enroll()
        self.rows(self.meta, message("First"), message("Second"))
        self.idle()
        day = dt.date.fromtimestamp(self.log.stat().st_mtime)
        journal = self.base / f"journal/{day}-desktop.md"
        state = json.loads(mem.read(self.state))

        def intervene(*_):
            journal.write_text("Manual note added during processing")
            return "Draft: Ready"

        with patch.dict(os.environ, self.env), patch.object(collect, "summarize", side_effect=intervene), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(collect.tick(self.state, state, "/unused", 1), 1)
        self.assertEqual(mem.read(journal), "Manual note added during processing")
        self.assertNotIn("end", next(iter(state["cursors"].values())))

    def test_symlinked_home_is_not_a_dedicated_export(self):
        alias = self.directory / "home-link"
        alias.symlink_to(self.directory, target_is_directory=True)
        self.env["HOME"] = str(alias)
        self.cli("enroll", "sample", "work", "search", "desktop", "antigravity", self.directory,
                 script="collect.py", code=1)
        self.assertFalse(self.state.exists())

    def test_technical_numbers_and_ambiguous_numbers(self):
        for value in ("192.168.100.200", "10.100.200.10", "20260404153000", "CI run #14253678901",
                      "timestamp 1775300000", "epoch: 1775300000000"):
            self.assertEqual(collect.clean(value), value)
            obj = dict(summary=value, waiting="", next="", lesson="")
            result = subprocess.CompletedProcess([], 0, json.dumps(obj))
            with patch("subprocess.run", return_value=result):
                self.assertIn(value, collect.summarize({}, "claude"))
        for value in ("0123456789", "+33 6 12 34 56 78", "00\u202f11\u202f22\u202f33\u202f44"):
            self.assertEqual(collect.clean(value), "[number]")

    def test_summary_accepts_technical_text_and_filters_contacts(self):
        technical = "2026-04-04 10:30 react@18.3.1 git@github.com:acme/search.git"
        self.assertEqual(collect.clean(technical), technical)
        self.assertEqual(collect.clean("00 11 22 33 44 user@example.invalid"), "[number] [redacted]")
        self.assertEqual(collect.clean("00\u202f11\u202f22\u202f33\u202f44"), "[number]")
        self.enroll()
        self.rows(self.meta, message("First"), message("Second"))
        self.idle()
        self.cli(*self.processor(technical), script="collect.py")
        self.assertIn(technical, self.cli("resume", "work", "search"))

    def test_processor_cost_is_bounded_and_retry_is_explicit(self):
        self.enroll()
        self.rows(self.meta, message("First"), message("Second"))
        self.idle()
        cmd = self.processor("sensitive@example.invalid")
        for expected in ("Retry next run", "Paused.", "paused=1"):
            result = self.cli(*cmd, script="collect.py", code=1)
            self.assertIn(expected, result)
            self.assertNotIn("sensitive@example.invalid", result)
        self.assertIn("Paused: 1", self.cli("status", "sample", script="collect.py", code=1))
        self.rows(message("same input", role="system"))
        self.idle()
        self.assertIn("paused=1", self.cli(*cmd, script="collect.py", code=1))
        self.cli("retry", "sample", script="collect.py")
        self.assertEqual((self.directory / "calls").read_text().count("used"), 2)
        self.cli(*self.processor(), script="collect.py")
        self.assertEqual((self.directory / "calls").read_text().count("used"), 3)
        self.cli("status", "sample", script="collect.py")

    def test_new_dialogue_can_recover_a_paused_session(self):
        self.enroll()
        self.rows(self.meta, message("First"), message("Second"))
        self.idle()
        for _ in range(2):
            self.cli(*self.processor("00 11 22 33 44"), script="collect.py", code=1)
        self.rows(message("New information"))
        self.idle()
        self.cli(*self.processor(), script="collect.py")
        self.assertIn("Local checks passed", self.cli("resume", "work", "search"))
        self.cli("status", "sample", script="collect.py")

    def test_moved_folder_stops_dispatch_until_relocated(self):
        self.enroll()
        self.rows(self.meta, message("First"), message("Second"))
        self.idle()
        dest = self.directory / "moved memory"
        shutil.copytree(self.root, dest)
        before = snapshot(self.root)
        cursors = json.loads(mem.read(self.state))["cursors"]
        self.env["CUSTOM_MEMORY_DIR"] = str(dest)
        command = self.processor()
        for operation in (command, ("status", "sample")):
            self.assertIn("relocate", self.cli(*operation, script="collect.py", code=1))
        result = self.cli("relocate", "sample", "--root", self.root, script="collect.py", code=1)
        self.assertIn("CUSTOM_MEMORY_DIR", result)
        self.assertFalse((self.directory / "calls").exists())
        result = self.cli("relocate", "sample", "--root", dest, script="collect.py")
        self.assertIn("successful live run", result)
        self.cli("status", "sample", script="collect.py", code=1)
        self.assertEqual(cursors, json.loads(mem.read(self.state))["cursors"])
        self.cli(*command, script="collect.py")
        self.cli("status", "sample", script="collect.py")
        self.assertIn("Local checks passed", self.cli("resume", "work", "search"))
        self.assertEqual(before, snapshot(self.root))

    def test_changed_setup_also_blocks_old_profile(self):
        self.enroll()
        del self.env["CUSTOM_MEMORY_DIR"]
        self.cli("--mode", "manual", "--root", self.directory / "other", "--apply", script="setup.py")
        self.assertIn("relocate", self.cli("tick", "sample", script="collect.py", code=1))

    def test_skipped_counts_are_visible_without_disclosing_paths(self):
        self.enroll()
        changed = {"type": "turn_context", "payload": {"cwd": str(self.directory / "src")}}
        self.rows(self.meta, message("First"), changed, message("Second"))
        self.idle()
        self.log = self.folder / "rollout-short.jsonl"
        self.rows(self.meta, message("Short"))
        self.idle()
        self.log = self.folder / "rollout-partial.jsonl"
        self.log.write_text("{")
        self.idle()
        dry = self.cli("tick", "sample", script="collect.py")
        first = self.cli(*self.processor(), script="collect.py")
        repeat = self.cli(*self.processor(), script="collect.py")
        status = self.cli("status", "sample", script="collect.py")
        for report in (dry, first, repeat, status):
            for reason in ("too-short=1", "workspace-mismatch=1", "writing=1"):
                self.assertIn(reason, report)
            self.assertNotIn("rollout-", report)
        self.assertFalse((self.directory / "calls").exists())

    def test_deleted_failure_clears_after_one_live_notice(self):
        self.enroll()
        self.log.write_text("invalid\n")
        self.idle()
        cmd = self.processor()
        self.cli(*cmd, script="collect.py", code=1)
        self.log.unlink()
        before = mem.read(self.state)
        self.cli("tick", "sample", script="collect.py", code=1)
        self.assertEqual(before, mem.read(self.state))
        self.assertIn("source-missing=1", self.cli(*cmd, script="collect.py"))
        self.cli("status", "sample", script="collect.py")
        self.assertNotIn("source-missing", self.cli(*cmd, script="collect.py"))
        self.assertFalse((self.directory / "calls").exists())

    def test_codex_filters_and_role_fallback(self):
        self.rows(self.meta, message("# AGENTS.md instructions"), message("First"),
                  message("Second"), message("Delegated task node: ignore"),
                  {"type": "response_item", "payload": {"type": "message", "role": "user",
                   "content": [{"type": "input_text", "text": "duplicate"}]}},
                  {"type": "response_item", "payload": {"type": "message", "role": "assistant",
                   "content": [{"type": "output_text", "text": "Final"}]}},
                  {"type": "response_item", "payload": {"type": "function_call_output", "output": "hidden"}})
        self.assertEqual([x["text"] for x in self.selection()["messages"]], ["First", "Second", "Final"])

    def test_codex_rejects_mixed_and_child_sessions(self):
        self.rows(self.meta, message("First"), message("Second"))
        self.rows({"type": "turn_context", "payload": {"cwd": "/another"}})
        self.assertIsNone(self.selection())
        self.log.unlink()
        self.rows({"type": "session_meta", "payload": {"cwd": str(self.directory),
                   "source": {"subagent": {}}}}, message("First"), message("Second"))
        self.assertIsNone(self.selection())

    def test_short_followup_and_long_single_request(self):
        self.rows(self.meta, message("Done"))
        self.assertIsNone(self.selection())
        self.assertIsNotNone(self.selection({"processed": True}))
        self.rows(*[{"type": "response_item", "payload": {"type": "function_call"}}] * 8)
        self.assertIsNotNone(self.selection())
        self.log.unlink()
        self.rows(self.meta, message("a" * 800))
        self.assertIsNotNone(self.selection())

    def test_claude_text_only_and_contacts_masked(self):
        self.config["client"] = "claude"
        self.rows({"type": "user", "cwd": str(self.directory),
                   "message": {"content": "Email test@example.invalid"}},
                  {"type": "user", "message": {"content": "api_key=example"}},
                  {"type": "user", "isSidechain": True, "message": {"content": "unrelated"}},
                  {"type": "assistant", "message": {"content": [
                      {"type": "tool_use", "input": "hidden"}, {"type": "text", "text": "Yes"}]}})
        self.assertEqual([x["text"] for x in self.selection()["messages"]],
                         ["Email [redacted]", "[redacted]", "Yes"])

    def test_sensitive_block_and_injected_metadata_excluded(self):
        header = "-----BEGIN " + "PRIVATE KEY-----"
        self.assertNotIn("sensitive body", collect.clean(header + "\nsensitive body"))
        self.assertEqual(collect.clean("Question<t3_context>metadata</t3_context>"), "Question")

    def test_invalid_runner_does_not_send_data(self):
        self.enroll()
        before = snapshot(self.directory)
        self.cli("tick", "sample", "--program", "claude", script="collect.py", code=1)
        self.assertEqual(snapshot(self.directory), before)

    def test_bad_session_does_not_starve_others(self):
        self.enroll()
        self.log.write_text("invalid\n")
        self.idle()
        bad = self.log
        self.log = self.folder / "rollout-other.jsonl"
        self.rows(self.meta, message("First"), message("Second"))
        self.idle()
        stub = self.directory / "skip"
        stub.write_text("#!/bin/sh\necho '{}'\n")
        stub.chmod(0o700)
        cmd = ("tick", "sample", "--program", str(stub), "--limit", "1")
        self.assertIn("failed 1", self.cli(*cmd, script="collect.py", code=1))
        self.assertIn("Processed 1", self.cli(*cmd, script="collect.py", code=1))
        bad.write_text(self.log.read_text())
        os.utime(bad, (time.time() - 1500,) * 2)
        self.cli(*cmd, script="collect.py")
        self.cli("status", "sample", script="collect.py")

    def test_antigravity_user_request_and_exclusions(self):
        self.config["client"] = "antigravity"
        self.rows({"type": "USER_INPUT", "content": "<user_request>First</user_request>metadata"},
                  {"type": "USER_INPUT", "content": "<USER_REQUEST>Second</USER_REQUEST>"},
                  {"type": "PLANNER_RESPONSE", "content": "Result"},
                  {"type": "TOOL_RESPONSE", "content": "hidden"})
        self.assertEqual([x["text"] for x in self.selection()["messages"]], ["First", "Second", "Result"])

    def test_summarizer_without_tools_and_output_validation(self):
        data = {"messages": []}
        for payload in ("[]", "not json", '{"summary":"unsupported"}',
                        '{"summary":"a\\n## b","waiting":"","next":"","lesson":""}'):
            with patch("subprocess.run", return_value=subprocess.CompletedProcess([], 0, payload)) as fn:
                with self.assertRaises(ValueError):
                    collect.summarize(data, "claude")
                args = fn.call_args[0][0]
                self.assertIn("--bare", args)
                self.assertEqual(args[args.index("--tools") + 1], "")
                self.assertIn("--no-session-persistence", args)

    def test_dry_run_idle_retry_and_journal(self):
        self.rows(self.meta, message("Old input"), message("Old request"))
        self.enroll()
        self.rows(message("First change"), message("Second change"))
        self.assertIn("0 eligible", self.cli("tick", "sample", script="collect.py"))
        self.idle()
        before = snapshot(self.directory)
        self.assertIn("1 eligible", self.cli("tick", "sample", script="collect.py"))
        self.assertEqual(snapshot(self.directory), before)
        failing = self.directory / "failure"
        failing.write_text("#!/bin/sh\nexit 1\n")
        failing.chmod(0o700)
        self.cli("tick", "sample", "--program", str(failing), script="collect.py", code=1)
        self.assertIn("Retry pending", self.cli("status", "sample", script="collect.py", code=1))
        stub = self.directory / "summarize"
        stub.write_text("#!/bin/sh\ncase $(cat) in *Old*) exit 7 ;; esac\n"
                        "echo '{\"summary\":\"local check\",\"waiting\":\"approval\","
                        "\"next\":\"read review\",\"lesson\":\"\"}'\n")
        stub.chmod(0o700)
        self.assertIn("Processed 1", self.cli("tick", "sample", "--program", str(stub),
                                              script="collect.py"))
        self.assertNotIn("Retry", self.cli("status", "sample", script="collect.py"))
        self.assertIn("Processed 0", self.cli("tick", "sample", "--program", str(stub),
                                              script="collect.py"))
        result = self.cli("resume", "work", "search")
        self.assertIn("unverified draft", result)
        self.assertIn("local check", result)
        self.assertFalse((self.base / "projects/search.md").exists())
        self.rows(message("Approved"))
        self.idle()
        self.assertIn("1 eligible", self.cli("tick", "sample", script="collect.py"))

    def test_health_indicators(self):
        result = capture(collect.report, {"started": time.time() - 90000,
                                           "failed_since": time.time() - 7300})
        self.assertIn("ALERT", result)
        self.assertIn("24 hours", result)


if __name__ == "__main__":
    unittest.main()
