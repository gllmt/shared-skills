"""Guide a local installation. No network, processor calls or background jobs."""
import argparse
from contextlib import ExitStack
import json
import os
from pathlib import Path
import shlex
import shutil
import sys
import tempfile

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL / "scripts"))
import collect
import memory as mem

# Copy the distribution only, even when the checkout also contains private files.
PACKAGE = ("LICENSE", "README.md", "SKILL.md", "agents/openai.yaml",
           "references/setup.md", "references/automation.md", "references/workflows.md",
           "scripts/collect.py", "scripts/memory.py", "scripts/setup.py", "scripts/test_memory.py")
CLIENTS = ("codex", "claude", "antigravity", "both", "none")
MODES = ("manual", "journal", "hourly")


def ask(label, default=""):
    answer = input(label + (f" [{default}]" if default else "") + ": ").strip()
    return answer or default


def interactive(args):
    print("Custom Memory uses local Markdown files. Git and session collection are optional.")
    installed = any(SKILL == path.resolve() for path in destinations("both"))
    args.clients = ask("Install for codex, claude, antigravity, both (Codex + Claude), or none (already installed)",
                       "none" if installed else "both")
    args.root = ask("Private folder to create or reuse", str(mem.root_path()))
    print("manual: choose when to journal. journal: log every requested project save.")
    print("hourly: also prepare a session profile. Scheduling and sending data are separate.")
    args.mode = ask("Mode", mem.settings().get("mode", "journal"))
    if args.mode != "manual":
        args.machine = ask("Machine nickname for journal filenames", mem.settings().get("machine", "laptop"))
    if args.mode == "hourly":
        args.profile = ask("Unique local profile name")
        args.scope = ask("Scope (personal or work)")
        args.project = ask("Project slug")
        args.client = ask("Session format (codex, claude, antigravity)")
        if args.client == "antigravity":
            print("Use an isolated export containing only this project's approved sessions.")
        args.directory = ask("Approved session directory")
        if args.client != "antigravity":
            args.workspace = ask("Exact project directory")
        print("A live run sends selected dialogue to the processor and may incur costs.")
        runner = ask("Future processor (claude or absolute path to a trusted program)")
        args.claude = runner == "claude"
        args.program = None if args.claude else runner


def destinations(clients):
    paths = []
    if clients in ("both", "codex", "antigravity"):
        paths.append(Path.home() / ".agents/skills/custom-memory")
    if clients in ("both", "claude"):
        paths.append(Path.home() / ".claude/skills/custom-memory")
    return paths


def install_plan(targets):
    writes = []
    seen = {SKILL}
    for item in PACKAGE:
        mem.require(mem.regular(SKILL / item).is_file(), f"Incomplete installation. Missing {item}.")
    for path in targets:
        mem.require(not path.is_symlink(), f"Review existing link: {path}")
        # Two clients may share a skills directory through a parent symlink.
        resolved = path.resolve()
        if resolved in seen:
            continue
        seen.add(resolved)
        if path.exists():
            mem.require(all(mem.regular(path / item).is_file()
                            and (path / item).read_bytes() == (SKILL / item).read_bytes()
                            for item in PACKAGE),
                        f"Different skill already at {path}. Compare versions before upgrading.")
            print("Already installed:", path)
        else:
            mem.writable_directory(path.parent)
            writes.append(path)
            print("Install:", path)
    return writes


def stage(path, stack):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = stack.enter_context(tempfile.TemporaryDirectory(dir=path.parent))
    staged = Path(tmp) / "custom-memory"
    for name in PACKAGE:
        dest = staged / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(mem.regular(SKILL / name), dest)
    return staged


def check_profile(path, config):
    if mem.regular(path).exists():
        existing = json.loads(mem.read(path))
        mem.require(isinstance(existing, dict) and existing.get("config") == config,
                    "Existing profile differs. Use a new name or relocate after moving a store.")


def profile_plan(args, root, state, location):
    mem.require(args.profile and args.scope in mem.SCOPES and args.project
                and args.client in collect.CLIENTS and args.directory,
                "Hourly mode needs profile, scope, project, source and directory.")
    if args.client != "antigravity":
        mem.require(args.workspace, "Choose an exact workspace.")
    config = collect.source_config(args, root)
    path = state / (mem.slug(args.profile) + ".json")
    check_profile(path, config)
    command = [sys.executable, "-IBS", str(location / "scripts/collect.py"), "tick", args.profile]
    if args.claude:
        processor = ["--claude"]
    else:
        mem.require(args.program and Path(args.program).is_absolute() and Path(args.program).is_file()
                    and os.access(args.program, os.X_OK), "Select --claude or an absolute executable.")
        processor = ["--program", args.program]
    print("Session directory:", config["directory"])
    print("Project:", config["scope"], config["project"], config["workspace"] or "(dedicated export)")
    print("Profile:", path)
    print("Dry run:", shlex.join(command))
    print("For an approved scheduler only:", shlex.join(command + ["--limit", "1"] + processor))
    print("Live runs send selected messages to the chosen processor. No timer will be installed.")
    return path, config


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--show", action="store_true", help="show current preferences only")
    parser.add_argument("--apply", action="store_true", help="apply the requested local setup")
    parser.add_argument("--clients", choices=CLIENTS, help="which user skill folders to copy to")
    parser.add_argument("--root", help="absolute memory folder to create or reuse")
    parser.add_argument("--mode", choices=MODES)
    parser.add_argument("--machine", help="stable journal nickname for journal or hourly mode")
    hourly = parser.add_argument_group("optional hourly profile")
    hourly.add_argument("--profile")
    hourly.add_argument("--scope", choices=mem.SCOPES)
    hourly.add_argument("--project")
    hourly.add_argument("--source", choices=collect.CLIENTS, dest="client")
    hourly.add_argument("--directory", help="approved transcript folder")
    hourly.add_argument("--workspace", help="required for Codex and Claude")
    processors = hourly.add_mutually_exclusive_group()
    processors.add_argument("--program")
    processors.add_argument("--claude", action="store_true")
    args = parser.parse_args()
    state = mem.state_directory()
    if args.show:
        mem.require(all(value is None or value is False for key, value in vars(args).items()
                        if key not in ("show", "root")), "--show only accepts --root.")
        root = mem.root_path(args.root)
        prefs = mem.settings()
        print("Selected folder:" if args.root else "Active folder:", root)
        ready = (root / ".custom-memory").is_file()
        if ready:
            for scope in mem.SCOPES:
                mem.open_scope(root, scope)
        print("Initialized:", ready)
        print("Preferences:", state / "settings")
        mode = prefs["mode"] if prefs.get("root") == str(root) else "manual"
        print("Save mode:", mode)
        if mode != "manual":
            print("Journal machine:", prefs["machine"])
        if mode == "hourly":
            print("Collection requires an external schedule. Scheduler status is unknown.")
        if prefs and prefs["root"] != str(root):
            print("Configured folder:" if args.root else "Environment overrides configured folder:", prefs["root"])
        return
    args.clients = args.clients or "none"
    wizard = len(sys.argv) == 1
    if wizard:
        interactive(args)
    mem.require(args.clients in CLIENTS and args.mode in MODES, "Choose clients and a valid mode.")
    root = mem.root_path(args.root)
    if "CUSTOM_MEMORY_DIR" in os.environ:
        mem.require(root == mem.root_path(), "Update or unset CUSTOM_MEMORY_DIR before changing folders.")
    mem.separate(root, state)
    for path in [SKILL] + destinations("both"):
        mem.separate(root, path.resolve())
        mem.separate(state, path.resolve())
    mem.writable_directory(root)
    mem.writable_directory(state)
    if (root / ".custom-memory").exists():
        for scope in mem.SCOPES:
            mem.open_scope(root, scope)
        print("Reuse:", root)
    else:
        mem.require(not root.exists() or (root.is_dir() and not any(root.iterdir())),
                    "Select an empty folder or an existing Custom Memory store.")
        print("Create:", root)
    prefs = {"root": str(root), "mode": args.mode}
    if args.mode != "manual":
        mem.require(args.machine, "Choose --machine for journal or hourly mode.")
        prefs["machine"] = mem.machine_name(args.machine)
    else:
        mem.require(not args.machine, "Manual mode does not need a machine name.")
    print("Save mode:", args.mode, prefs.get("machine", ""))
    print("Local preferences:", state / "settings")
    current = mem.settings()
    if current and current["root"] != str(root):
        print("Switching folders. Existing files stay in place. Relocate existing collection profiles.")
    if current.get("mode") == "hourly":
        print("External schedules are independent. Disable any you no longer want.")
    targets = destinations(args.clients)
    writes = install_plan(targets)
    if args.mode == "hourly":
        profile, config = profile_plan(args, root, state, targets[0] if targets else SKILL)
    else:
        mem.require(not any((args.profile, args.scope, args.project, args.client, args.directory,
                             args.workspace, args.program, args.claude)), "Session options require hourly mode.")
    if wizard:
        args.apply = ask("Apply this local setup? (yes/no)", "no").lower() == "yes"
    if not args.apply:
        print("Preview only. No changes.")
        return
    with ExitStack() as stack:
        # Finish every copy before publishing a client or initializing the store.
        staged = [(path, stage(path, stack)) for path in writes]
        if not state.exists():
            state.mkdir(mode=0o700, parents=True, exist_ok=True)
            print("Created state folder:", state)
        # A previously absent folder may now reveal a case alias on this volume.
        mem.separate(root, state)
        stack.enter_context(mem.locked(state))
        mem.require(current == mem.settings(), "Preferences changed. Run setup again.")
        if args.mode == "hourly":
            check_profile(profile, config)
        for path, _ in staged:
            mem.require(not path.exists() and not path.is_symlink(), f"Destination changed: {path}")
        if (root / ".custom-memory").exists():
            for scope in mem.SCOPES:
                mem.open_scope(root, scope)
        else:
            mem.init(root)
            print("Initialized memory:", root)
        for path, copy in staged:
            mem.require(not path.exists() and not path.is_symlink(), f"Destination changed: {path}")
            copy.rename(path)
            print("Installed:", path)
        if args.mode == "hourly" and not profile.exists():
            collect.enroll(config, profile)
            print("Created profile:", profile)
        if prefs != current:
            mem.replace(state / "settings", json.dumps(prefs, indent=2) + "\n")
            print("Saved preferences:", state / "settings")
    for scope in mem.SCOPES:
        base = mem.open_scope(root, scope)
        print(f"{scope}: {base}/projects, {base}/memory/INDEX.md, {base}/journal")
    print("Setup complete. No session text sent, no Git operations or scheduler changes.")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, EOFError, KeyboardInterrupt) as exc:
        sys.exit(f"custom-memory: {exc or 'setup cancelled'}")
