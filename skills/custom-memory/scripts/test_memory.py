"""Run with python3 -IBS scripts/test_memory.py. Synthetic data only."""
import contextlib
import datetime as dt
import io
import json
import os
from pathlib import Path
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
        self.env = dict(os.environ, CUSTOM_MEMORY_DIR=str(self.root),
                        CUSTOM_MEMORY_STATE=str(self.directory / "state"))

    def cli(self, *args, script="memory.py", stdin="", code=0):
        result = subprocess.run([sys.executable, "-IBS", str(HERE / script), *args],
                                input=stdin, text=True, capture_output=True,
                                cwd=self.directory, env=self.env)
        self.assertEqual(result.returncode, code, result.stderr + result.stdout)
        return result.stdout + result.stderr


class TestMemory(LocalMemory):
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
        return collect.session(self.log, self.config, cursor or {}, self.log.stat().st_size)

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
