"""Portable Markdown project memory. Python 3.9+, local files only."""
import argparse
import contextlib
import datetime as dt
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile

SCOPES = ("personal", "work")
FOLDERS = ("memory", "projects", "journal", "inbox", "notes", "sources")
FORMAT = "custom-memory-v1\n"
SLUG = r"[a-z0-9]+(?:-[a-z0-9]+)*"
DAY = r"\d{4}-\d{2}-\d{2}"
LIMIT = 15000
DEFAULT_ROOT = "~/.custom-memory"
DRAFT_LIMIT = 5
SENSITIVE = re.compile(
    r"-----BEGIN [\w ]*PRIVATE KEY-----|(?:gh[pousr]_|github_pat_|sk-(?:proj-)?)[\w-]{16,}"
    r"|AKIA[A-Z0-9]{16}|\bBearer\s+[a-z0-9._~-]{12,}"
    r"|(?!(?<=Next: )password: reset flow[ \t]*\r?$)(?!(?<=Waiting for: )secret: rotation[ \t]*\r?$)"
    r"(?:password|passwd|secret|access[_-]?token|api[_-]?key)\b[\"']?\s*[:=]\s*\S+"
    r"|https?://[^/\s:@]+:[^/\s@]+@"
    # Version pins and Git SSH remote URLs are common in project handoffs.
    r"|(?<![\w.+-])(?!git@[\w.-]+:[\w.-]+/)(?!(?<=ssh://)git@[\w.-]+(?::\d+)?/[\w.-]+/)"
    r"[\w.+-]+@[\w-]+(?:\.[\w-]+)*"
    r"\.(?:[^\W\d_]{2,}|xn--[\w-]+)(?![\w-])",
    re.I | re.M,
)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def slug(value):
    require(re.fullmatch(SLUG, value) and len(value) <= 100, "Use a short lowercase slug.")
    return value


def machine_name(value):
    require(len(value) <= 89, "Use at most 89 characters for the journal machine name.")
    return slug(value)


def separate(a, b):
    """Prevent nested stores and aliases of the same directory, including case aliases."""
    for parent, child in ((a, b), (b, a)):
        if parent == child or parent in child.parents or (
                parent.exists() and any(p.exists() and parent.samefile(p) for p in (child, *child.parents))):
            raise ValueError(f"Choose separate folders: {a} and {b}")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def state_directory():
    default = Path.home() / ".local/state/custom-memory"
    path = Path(os.environ.get("CUSTOM_MEMORY_STATE", str(default))).expanduser()
    require(path.is_absolute() and not path.is_symlink(), "Use a private state directory.")
    return path.resolve()


def settings():
    path = regular(state_directory() / "settings")
    if not path.exists():
        return {}
    data = json.loads(read(path))
    require(isinstance(data, dict) and isinstance(data.get("root"), str)
            and data.get("mode") in ("manual", "journal", "hourly"),
            "Invalid local preferences. Review the settings file.")
    if data["mode"] != "manual":
        require(isinstance(data.get("machine"), str), "Missing journal machine name.")
        slug(data["machine"])
    return data


def root_path(value=None):
    raw = value if value is not None else os.getenv("CUSTOM_MEMORY_DIR")
    if raw is None:
        raw = settings().get("root", DEFAULT_ROOT)
    require(raw and Path(raw).expanduser().is_absolute(), "Use an absolute memory path.")
    path = Path(raw).expanduser()
    require(not path.is_symlink(), "Refusing a linked memory root.")
    path = path.resolve()
    skill = Path(__file__).resolve().parents[1]
    require(path != skill and skill not in path.parents, "Keep data outside the skill.")
    return path


def regular(path):
    require(not path.is_symlink() and (not path.exists() or
            (path.is_file() and path.stat().st_nlink == 1)), "Expected a plain file: " + path.name)
    return path


class InvalidEncoding(ValueError):
    """The original must be repaired in place before it can be rewritten."""


def read(path):
    # Keep raw line endings for byte-exact versions and conflict detection.
    try:
        return regular(path).read_bytes().decode("utf-8")
    except UnicodeDecodeError:
        raise InvalidEncoding(f"{path.parent.name}/{path.name} is not valid UTF-8. "
                              "Convert the file to UTF-8 before retrying.") from None


def readable(path, issues=None):
    """Allow partial read-only reports, never a partial rewrite."""
    try:
        return read(path)
    except InvalidEncoding as exc:
        if issues is None:
            print(f"Incomplete results. {exc}", file=sys.stderr)
        else:
            issues.append(str(exc))
        return None


def lf(text):
    return text.replace("\r\n", "\n")


def replace(path, text):
    regular(path)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                     prefix=".pending-", delete=False) as handle:
        temp = Path(handle.name)
        try:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
            handle.close()
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)


@contextlib.contextmanager
def locked(directory, exclusive=True):
    """Serialize cooperating clients without creating files during a read."""
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH)
        yield
    finally:
        os.close(fd)


def init(root):
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    with locked(root):
        require(not any(root.iterdir()), "Choose an empty directory. Existing files were left alone.")
        replace(root / ".gitignore", ".pending-*\n.DS_Store\n.env*\n*.key\n*.pem\n*.log\n")
        for scope in SCOPES:
            base = root / scope
            base.mkdir(mode=0o700)
            for name in FOLDERS:
                (base / name).mkdir(mode=0o700)
            replace(base / "memory/INDEX.md", index_text(base))
        replace(root / ".custom-memory", FORMAT)


def open_scope(root, scope):
    require(scope in SCOPES, "Select work or personal.")
    require(lf(read(root / ".custom-memory")) == FORMAT, "Unknown memory format.")
    base = root / scope
    for folder in [base] + [base / name for name in FOLDERS]:
        require(not folder.is_symlink() and (folder.is_dir() or not folder.exists()),
                "Unsafe folder: " + folder.name)
    require(base.is_dir(), "Missing memory scope.")
    return base


def target(base, name, *, allow_index=False):
    if name.casefold() == "memory/index.md":
        require(allow_index and name == "memory/INDEX.md",
                "memory/INDEX.md is reserved for the generated index. Use another topic name.")
        return regular(base / name)
    parts = name.split("/")
    require(len(parts) == 2 and parts[0] in FOLDERS and parts[1].endswith(".md"),
            "Expected folder/lowercase-name.md")
    stem = slug(parts[1][:-3])
    if parts[0] == "journal":
        require(re.fullmatch(DAY + "(?:-" + SLUG + ")?", stem), "Use YYYY-MM-DD[-machine].md")
        dt.date.fromisoformat(stem[:10])
    return regular(base / name)


def files(base, folder, issues=None):
    directory = base / folder
    if not directory.exists():
        return
    for path in sorted(directory.iterdir()):
        if path.suffix.casefold() != ".md":
            continue
        if folder == "memory" and path.name == "INDEX.md":
            continue
        name = folder + "/" + path.name
        try:
            path = target(base, name)
        except ValueError as exc:
            message = f"Skipped {name!r} ({exc})"
            if issues is None:
                print(message, file=sys.stderr)
            else:
                issues.append(message)
            continue
        yield path


def field(text, label):
    # Only the document header supplies metadata, never a quote or a later example.
    for line in text.split("\n## ", 1)[0].splitlines():
        if line.startswith(label + ": "):
            return line.split(":", 1)[1].strip()
    return ""


def section(text, label):
    parts = re.split(r"^## (.+)$", lf(text), flags=re.M)
    return dict(zip(parts[1::2], parts[2::2])).get(label, "").strip()


def title(text, fallback):
    first = text.partition("\n")[0]
    return first[2:].strip() if first.startswith("# ") else fallback


def index_text(base, change=None, issues=None):
    lines = ["# Memory index", "", "Generated from topic summaries. Edit the topic files.", ""]
    paths = set(files(base, "memory", issues))
    if change:
        paths.add(change[0])
    for path in sorted(paths):
        text = change[1] if change and change[0] == path else readable(path, issues)
        if text is None:
            continue
        name = title(text, path.stem).replace("[", "(").replace("]", ")")
        summary = field(text, "Summary") or "(summary missing)"
        lines.append(f"- [{name}]({path.name}) {summary}")
    return "\n".join(lines).rstrip() + "\n"


def check_sensitive(text):
    match = SENSITIVE.search(text)
    if match:
        line = text.count("\n", 0, match.start()) + 1
        raise ValueError(f"Possible secret or contact detail on line {line}. Review locally.")


def stored_index(base):
    path = regular(base / "memory/INDEX.md")
    if path.exists():
        text = read(path)
        require(not any(field(text, label) for label in ("Summary", "Source", "Updated")),
                "memory/INDEX.md contains a topic. Move it to a unique lowercase name first.")
        return lf(text)


def prepare_index(base, change=None):
    index = regular(base / "memory/INDEX.md")
    if change and index.exists() and change[0].exists():
        require(not index.samefile(change[0]), "The topic and generated index must be separate files.")
    issues = []
    content = index_text(base, change, issues)
    if issues:
        raise ValueError("Cannot write an incomplete index.\n" + "\n".join(issues))
    check_sensitive(content)
    if stored_index(base) != content:
        return index, content


def apply_change(change):
    if change:
        path, text = change
        path.parent.mkdir(mode=0o700, exist_ok=True)
        replace(path, text)


def validate(folder, text):
    require(text.startswith("# ") and title(text, "") and "\x00" not in text, "Start with # Title.")
    check_sensitive(text)
    require(field(text, "Source"), "Include Source: in the header.")
    require(re.fullmatch(DAY, field(text, "Updated")), "Include Updated: YYYY-MM-DD in the header.")
    dt.date.fromisoformat(field(text, "Updated"))
    if folder in ("memory", "projects"):
        require(field(text, "Summary"), "Include Summary: in the header.")
    if folder == "projects":
        for label in ("Goal", "Current", "Waiting for", "Next", "Decisions"):
            require(section(text, label), f"Missing or empty section: ## {label}")


def check(base):
    issues = []
    for name in FOLDERS:
        for path in files(base, name, issues):
            text = readable(path, issues)
            if text is None or name not in ("memory", "projects"):
                continue
            text = lf(text)
            key = path.relative_to(base)
            try:
                validate(name, text)
            except ValueError as exc:
                yield f"{key} {exc}"
            if len(field(text, "Summary")) > 160:
                yield f"{key} summary over 160 characters"
            if len(text) > LIMIT:
                yield f"{key} over {LIMIT} characters"
            if len(re.findall(r"^[-*+] ", section(text, "Current"), re.M)) > 15:
                yield f"{key} over 15 current items"
    yield from issues
    try:
        stored = stored_index(base)
    except ValueError as exc:
        yield str(exc)
        return
    errors = []
    generated = index_text(base, issues=errors)
    if errors:
        yield "Incomplete index. Fix the topic errors before rebuilding."
    elif stored != generated:
        yield "memory/INDEX.md is stale. Run index for this scope."


class JournalError(ValueError):
    """A local journal problem, safe to report without any session or note content."""


def writable_directory(directory):
    """Check the closest existing parent without creating a preview directory."""
    parent = directory
    while not parent.exists() and parent != parent.parent and not parent.is_symlink():
        parent = parent.parent
    require(parent.is_dir() and os.access(parent, os.W_OK | os.X_OK),
            f"Cannot write to directory: {parent}")


def pending_entry(base, day, machine, project, entry_id):
    """Run before a processor call and recheck under the exclusive lock before appending."""
    machine_name(machine)
    path = target(base, f"journal/{day}-{machine}.md")
    prefix = f"# Journal {day} ({machine})\n\nUpdated: {day}\nSource: individual entries\n"
    text = read(path) if path.exists() else prefix
    if not lf(text).startswith(prefix):
        raise JournalError("Existing hand-written journal. Choose another machine name.")
    marker = f"## {slug(project)} [{entry_id}]"
    if marker not in text.splitlines():
        writable_directory(path.parent)
        return path, text, marker


def prepare_entry(base, day, machine, project, summary, source, entry_id):
    pending = pending_entry(base, day, machine, project, entry_id)
    if not pending:
        return
    path, text, marker = pending
    entry = f"\n{marker}\n\nSource: {source}\n\n{summary.strip()}\n"
    check_sensitive(entry)
    ending = "\r\n" if "\r\n" in text else "\n"
    return path, text.rstrip() + ending + entry.replace("\n", ending)


def save(base, name, content, expected="new", machine=None, *, report=False):
    """Called under the root lock. A stale writer must reread the current version."""
    path = target(base, name)
    text = lf(content).strip() + "\n"
    folder = path.parent.name
    validate(folder, text)
    if machine:
        machine_name(machine)
        require(folder == "projects", "--journal is for project updates.")
    old = read(path) if path.exists() else None
    version = digest(old.encode()) if old is not None else "new"
    require(version == expected, "File changed or already exists. Read it again and merge the edits.")
    if folder == "sources":
        require(old is None, "Sources are append-only. Save a separate correction.")
    other = prepare_index(base, (path, text)) if folder == "memory" else None
    if machine:
        day = field(text, "Updated")
        body = (field(text, "Summary") + "\n\nWaiting for: " + section(text, "Waiting for")
                + "\nNext: " + section(text, "Next"))
        other = prepare_entry(base, day, machine, path.stem, body,
                              field(text, "Source"), digest(text.encode())[:16])
    if text != old:
        apply_change((path, text))
    apply_change(other)
    if report and machine:
        if other:
            today = dt.date.today().isoformat()
            if day != today:
                print(f"Warning: journaling under Updated {day}. Local date is {today}.", file=sys.stderr)
            print("Journal:", other[0])
        else:
            print("Journal unchanged. This entry already exists.")
    return digest(text.encode())


def display(path, *, partial=False):
    text = readable(path) if partial else read(path)
    if text is None:
        return ""
    print(f"{path.parent.name}/{path.name}  version {digest(text.encode())}")
    print(lf(text), end="")
    return text


def resume(base, project, all_drafts=False):
    generated = index_text(base)
    try:
        if stored_index(base) != generated:
            print("Index is stale. Showing current topic summaries in memory only.")
    except ValueError as exc:
        print(f"Cannot use saved index. {exc}", file=sys.stderr)
    print(generated, end="")
    if project:
        path = target(base, "projects/" + slug(project) + ".md")
        since = ""
        if path.exists():
            since = field(display(path, partial=True), "Updated")
        else:
            print(f"No saved project card for {project}.")
        shown = omitted = 0
        for log in reversed(list(files(base, "journal"))):
            if log.name[:10] < since:
                break
            parts = re.split(r"^## ([^\n]+)$", lf(readable(log) or ""), flags=re.M)
            for label, body in reversed(list(zip(parts[1::2], parts[2::2]))):
                if not label.startswith(project + " [draft-"):
                    continue
                if shown >= DRAFT_LIMIT and not all_drafts:
                    omitted += 1
                    continue
                print(f"\nRecent unverified draft in journal/{log.name}\n{body.strip()}")
                shown += 1
        if omitted:
            print(f"{omitted} more drafts omitted. Use --all-drafts to read them.")


def daily(base, day, days=1):
    print("Saved project status (verify live before acting)")
    for path in files(base, "projects"):
        text = readable(path)
        if text is None:
            continue
        print(f"\n{path.stem} ({field(text, 'Updated')}) {field(text, 'Summary')}")
        print("Waiting for:", section(text, "Waiting for") or "Unknown")
        print("Next:", section(text, "Next") or "Unknown")
    by_day = {}
    for path in files(base, "journal"):
        by_day.setdefault(path.stem[:10], []).append(path)
    for offset in reversed(range(days)):
        date = (day - dt.timedelta(days=offset)).isoformat()
        if date not in by_day:
            print(f"No journal found for {date}. Coverage unknown.")
        for path in by_day.get(date, []):
            display(path, partial=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", help="absolute data directory, overriding the environment and local setup")
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("init", help="initialize an empty directory")
    for action in ("resume", "read", "save", "check", "index", "daily"):
        cmd = actions.add_parser(action)
        cmd.add_argument("scope", choices=SCOPES)
        if action in ("read", "save"):
            cmd.add_argument("path", help="folder/slug.md, relative to the selected scope")
        if action == "resume":
            cmd.add_argument("project", nargs="?")
            cmd.add_argument("--all-drafts", action="store_true", help="show all recent project drafts")
        if action == "daily":
            cmd.add_argument("--date", type=dt.date.fromisoformat, default=dt.date.today())
            cmd.add_argument("--days", type=int, default=1, choices=range(1, 8),
                             help="include up to seven days ending on the given date")
        if action == "save":
            cmd.add_argument("--expect", default="new", help="version printed by read, default create only")
            journal = cmd.add_mutually_exclusive_group()
            journal.add_argument("--journal", metavar="MACHINE", help="also log a dated project handoff")
            journal.add_argument("--no-journal", action="store_true", help="skip the configured journal")
    args = parser.parse_args()
    root = root_path(args.root)
    if args.action == "init":
        init(root)
        print("Created empty memory at", root)
        return
    require(root.is_dir(), "Memory folder missing. Run guided setup or init first.")
    with locked(root, args.action in ("save", "index")):
        base = open_scope(root, args.scope)
        if args.action == "read":
            display(target(base, args.path, allow_index=True))
        elif args.action == "resume":
            resume(base, args.project, args.all_drafts)
        elif args.action == "daily":
            daily(base, args.date, args.days)
        elif args.action == "save":
            machine = args.journal
            if args.path.startswith("projects/") and not machine and not args.no_journal:
                prefs = settings()
                if prefs.get("root") == str(root) and prefs["mode"] != "manual":
                    machine = prefs["machine"]
            version = save(base, args.path, sys.stdin.read(), args.expect, machine, report=True)
            print("Saved version", version)
        elif args.action == "index":
            apply_change(prepare_index(base))
        elif args.action == "check":
            problems = list(check(base))
            print("\n".join(problems) or "No index or length issues found.")
            return int(bool(problems))


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError) as exc:
        sys.exit(f"custom-memory: {exc}")
