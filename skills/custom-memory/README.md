# Custom Memory

Start a feature in Codex. Five days later, ask Claude Code what still needs
product approval. Both agents can read the same project card, including the
decision you made about a case that will wait until the next release.

The skill contains instructions and Python scripts. Your notes go in a separate
folder on your machine, by default `~/.custom-memory/`. You can edit the
Markdown files, move them or keep them in a private Git repository.

## Guided installation

Use Python 3.9 or later on macOS or Linux. The scripts use the standard library.
From a local copy of Shared Skills, ask your agent:

```text
Read skills/custom-memory/SKILL.md and guide me through installation.
Help me choose the clients, the folder for my notes and when to write the
journal. Show me the plan before applying it, then check the installation.
```

Or run the [setup assistant](scripts/setup.py) from the repository root:

```bash
python3 -IBS skills/custom-memory/scripts/setup.py
```

It shows what will change and asks before writing. Choose `both` for Codex
and Claude Code, or `none` to configure a skill you already installed.
Pick an empty folder or reuse an existing Custom Memory store. Choose a
short lowercase machine nickname such as `laptop` for journal filenames
(89 characters maximum). Use a different nickname on each machine.

| Mode | When the journal changes |
| --- | --- |
| `manual` | Only when you explicitly include a journal entry in a project save. |
| `journal` (suggested) | Each time you ask to save a project card. Identical handoffs for the day are skipped. |
| `hourly` (experimental) | Same as `journal`, plus a profile for optional session summaries. An external scheduler and a processor are required to produce drafts. |

For a repeatable installation with the suggested settings, run the following
from the repository root. Omit `--apply` to preview it.

```sh
python3 -IBS skills/custom-memory/scripts/setup.py --clients both --mode journal --machine laptop --apply
```

Setup checks the destination folders and stages all copies before installing
the skill. It never starts a timer, contacts a model, enables Git sync or changes your
agent's general instructions. It leaves differing installations untouched.
See [setup and upgrades](references/setup.md) for all choices. Start a fresh
client session after installation.

| Client | Personal skill folder | Invoke |
| --- | --- | --- |
| [Codex](https://learn.chatgpt.com/docs/build-skills) | `~/.agents/skills/custom-memory/` | `$custom-memory` |
| [Claude Code](https://code.claude.com/docs/en/skills) | `~/.claude/skills/custom-memory/` | `/custom-memory` |
| [Antigravity CLI](https://antigravity.google/docs/skills/) | `~/.agents/skills/custom-memory/` | `/custom-memory` |

If you already installed the full skill and only need an empty store in
manual mode, run this once. Skip this step after guided setup.

```sh
python3 -IBS "$HOME/.agents/skills/custom-memory/scripts/memory.py" init
```

For Claude Code alone, replace `.agents` with `.claude`. Both clients need
access to the same data folder. Respect your client's sandbox.

## Where the files live

A new store starts with two empty indexes. The examples below appear as you
save your own content. The `personal` folder has the same layout as `work`.

```text
~/.custom-memory/
  .custom-memory
  work/
    projects/search.md
    journal/2026-04-04-laptop.md
    memory/INDEX.md
    memory/query-tests.md
    notes/
    inbox/
    sources/
  personal/
    ...
```

| Inside each scope | What writes it |
| --- | --- |
| `projects/<project>.md` | A requested project save records status, decisions, pending work and the next step. |
| `journal/YYYY-MM-DD-machine.md` | A new entry uses the card's `Updated` date. The command prints the path and warns if the date differs from today. Repeated saves report an unchanged journal. |
| Drafts in the same journal | An approved live collector run adds unverified summaries after at least 20 minutes of inactivity. It never updates project cards. |
| `memory/<topic>.md` and `memory/INDEX.md` | Saving a reusable lesson updates the topic and rebuilds the index. The name `index.md` is reserved in this folder on every system. |
| `notes/`, `inbox/`, `sources/` | Requested notes, captures and approved transcript excerpts. |

Your local preferences and collection profiles stay in
`~/.local/state/custom-memory/`, outside the notes. Run
`python3 -IBS skills/custom-memory/scripts/setup.py --show` from the repository
to see your active folder and mode. `CUSTOM_MEMORY_DIR` overrides the saved path.

## Try a handoff

In Codex, try this fictional example with a new project:

```text
$custom-memory Save work project search with a journal entry for laptop.
The accent matching tests pass locally. We kept the fallback pending a product
decision on accented searches. The source is issue 42. Do not commit or sync.
```

In Claude Code on the same machine:

```text
/custom-memory Resume work project search. What did we test, what are we
waiting for and which issue should I read? Do not change any files.
```

The answer should distinguish a passing local test from the pending product
decision and refer you to issue 42. The [worked example](references/workflows.md#worked-example)
replays this without a model.

For automatic lookup, you can add a short instruction to a trusted, private
project configuration. Replace the scope and project name first.

```text
Before working on this project, use custom-memory to resume work project
search. Read the index and project card, then only relevant notes. Verify
current status before acting. When I ask, save a handoff with a journal entry.
```

## Privacy and maintenance

- Keep notes in UTF-8. Both LF and CRLF line endings work. Before moving a
  store, run `python3 -IBS scripts/memory.py check work` and repeat for
  `personal` from the skill folder. [Resolve any naming or encoding conflicts](references/workflows.md#choose-a-destination)
  before rebuilding the index.
- `work` and `personal` organize information. Anyone with access to the root
  can read both. Use separate roots or accounts for different trust boundaries.
- Text shown to a hosted agent can reach its provider. Review data before
  sharing it. [Session collection](references/automation.md) requires separate
  approval for the source and processor. It excludes pre-enrollment history.
- The [workflow guide](references/workflows.md) covers daily summaries,
  consolidation and [moving the folder](references/workflows.md#move-or-sync).
  Removing a skill leaves your notes in place. Disable any schedule separately.
- From the skill folder, run `python3 -IBS scripts/test_memory.py` to test with
  temporary folders, synthetic sessions and a fake processor. [MIT license](LICENSE).
