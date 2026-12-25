# Optional session collection

Manual handoffs work without this feature. Use the collector only for
sessions you are allowed to process. It reads local JSONL files, selects
new user and assistant messages and can send them to a summarizer of your
choice. The result is a draft in a dated journal. Only a separate, reviewed
save changes a project card or reusable topic.

## Choose the input

The [setup assistant](setup.md) can create one profile in `hourly` mode.
Skip `enroll` for a profile it already created. Follow the steps below for
additional sources or to configure collection directly.

Use a distinct profile name per project, client and machine. These examples
run from the installed skill folder after `memory.py init`. Replace the
example paths and names with your own. Keep the state directory local,
private and outside the data folder. It holds absolute paths, byte offsets
and timestamps. Its default is `~/.local/state/custom-memory`. Set
`CUSTOM_MEMORY_STATE` to override it. The data and state folders must be
separate. Neither may be inside the other.

```sh
python3 -IBS scripts/collect.py enroll search-codex work search laptop codex \
  "$HOME/.codex/sessions" --workspace "$HOME/code/search"
python3 -IBS scripts/collect.py tick search-codex
```

Arguments to `enroll` are a unique profile name, scope, project slug,
machine nickname (up to 89 characters), client and transcript directory. It records current file
lengths as a baseline. No existing content is summarized at enrollment.
`tick` without a runner counts eligible files without saving or sending data.

| Client | Expected files under the selected folder | Project boundary |
| --- | --- | --- |
| `codex` | `rollout-*.jsonl` | Required `--workspace`. Session and turn working directories must match exactly. Subagent sessions are skipped. |
| `claude` | `*.jsonl` in the selected Claude Code project folder | Required `--workspace`. Mixed or unknown working directories are skipped. Sidechain and tool results are ignored. |
| `antigravity` | `transcript_full.jsonl` in a dedicated project export | Use **only** a folder containing approved sessions for one project. This adapter cannot infer a workspace. Omit `--workspace`. |

For Codex and Claude, absolute paths through links are accepted only while
they resolve to the enrolled directory. Mixed, missing or unverifiable
workspaces are excluded. Null text blocks supply no dialogue. Recognized
metadata blocks are removed before selecting requests. An unmatched metadata
tag excludes that message.

Treat this as a best-effort import of local file formats. It does not read
a provider account or verify that an agent stayed within its working
directory. Use a dedicated source folder for sensitive projects. A client
update may change the format. A zero count does not prove complete coverage.

- Wait for 20 minutes without a file change. New sessions need two user
  messages, one request of at least 800 characters or a request with at least
  eight tool actions. One short correction is enough in a processed thread.
- After processing, the cursor advances to the last observed byte. Keep files
  append-only. A new filename can look like a new conversation. Re-enroll
  under a new name before importing an archive or rotating logs.
- The collector reads metadata to check the project, excludes known tool
  outputs and masks common secrets and contact patterns. Messages are
  shortened to a combined budget of 24,000 characters, with priority for
  user requests and the final reply. This cannot guarantee confidentiality.
  Never point it at conversations that must stay out of the chosen service.
  IPv4 addresses, valid migration dates and numbers labeled as timestamps
  or CI runs can pass through. Ambiguous long numbers are masked even if
  they might be identifiers.

## Choose a processor

Use **one** of these options only after approving the source and destination.
A live run may consume credits. The default limit is three eligible sessions
per invocation. Set `--limit 1` to try one. Before dispatch, the collector
checks the journal for a conflicting hand-written file or an existing draft.
A conflict leaves the cursor in place and consumes no processor attempts.
Preserve the manual journal and resolve the filename conflict before retrying.
The collector checks the destination again under a lock before appending.

- `tick search-codex --program /absolute/path/to/summarizer` runs a trusted
  executable of your choice. It receives JSON on standard input with
  `instruction` and `input`. The latter contains `messages` (each with `role`
  and `text`) and `omitted`. A custom program runs as your account and inherits
  its environment. Review it first. To keep messages local, use a processor
  you have verified runs entirely locally.
- `tick search-codex --claude` invokes [Claude Code in print mode](https://code.claude.com/docs/en/cli-reference).
  This sends approved excerpts to your configured provider. It uses
  `--bare`, no built-in tools, disabled MCP tools and no session persistence.
  It requires a CLI version with these flags and authentication supported by
  bare mode. Check `claude --help`. An interactive login alone may not work.

The processor must return a JSON object with four single-line strings of
at most 500 characters each. Use an empty string for unknown fields or `{}`
for no durable information. No Markdown fences.

```json
{"summary":"Local tests passed.","waiting":"Product review","next":"Check issue 42","lesson":""}
```

The processor cannot choose the output path through its response. Each
draft is labeled unverified and appended once to the session file's local
modification date, in `journal/YYYY-MM-DD-machine.md`. A conversation that
spans midnight can contribute to one date. `resume work search` shows up to
five drafts for the project from the card date onward, including multiple
drafts from one machine. Use `--all-drafts` for the rest or
`daily work --date YYYY-MM-DD` to inspect work journals for a day. Verify
the source before using a draft as evidence. Run consolidation on one machine.
Each new draft ID incorporates the source directory, relative file identity,
byte range and content digest. Paths stay out of the draft ID. Existing
profiles retain their offsets. The first run after upgrading rechecks cached
exclusions. Preview it without a runner before resuming automation. If a
previous run advanced a cursor without saving a draft, review the original
session locally. Upgrading does not replay processed history.

## Run and monitor

If you want hourly collection, first test the approved command manually.
A scheduler can then run that exact command once an hour. Use absolute paths,
a stable environment and the same user. Run `status` separately and monitor
its exit code. This example uses a processor you provide.

```sh
python3 -IBS scripts/collect.py tick search-codex --limit 1 --program /absolute/path/to/summarizer
python3 -IBS scripts/collect.py status search-codex
```

`tick` counts skipped files by reason. `workspace-mismatch` includes sessions
that switched into a subdirectory. `active` and `writing` indicate a recent or
incomplete file. `too-short` means the threshold has not been reached.
`pre-enrollment` identifies new or changed files whose modification time
predates or equals the enrollment time. `already-saved` means the entry
exists and a live run can restore the cursor without another processor call.
`status` shows counts from the last live run. Counts cover only the files
inspected before the run limit. A dry run never changes state.

Fresh sessions get priority over retries. After two failed processor attempts
for the same input, that session pauses. A different input can be processed
again. Inspect the error and fix the processor before using
`python3 -IBS scripts/collect.py retry search-codex`. This resets paused
attempts for that profile without sending anything. The next live run can
incur costs. A missing failed source is reported once on a live scan and
cleared from pending failures. Its content cannot be recovered by the collector.

Pending failures produce a nonzero exit code. `status` warns after two hours
of failures or 24 hours without a run. It sends no notifications. A folder
mismatch stops the run before dispatch. Follow [the move procedure](workflows.md#move-or-sync)
to update a profile. Re-enroll on a new machine. Never sync local state in Git.

To stop collection, disable the external schedule. Move or rename the local
profile file if you want to retire it. The collector never edits a scheduler.
