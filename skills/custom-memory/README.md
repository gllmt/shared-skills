# Custom Memory

Start a feature in Codex and ask Claude Code to review it five days later.
The diff shows what changed. Your project card explains which behavior is
still waiting for product approval and why you kept a fallback.

Custom Memory is a portable skill and a small set of Python scripts. It keeps
your data in a separate folder of Markdown files. You can read and edit the
files with a text editor, move them to another machine or put them in a private
Git repository. The folder starts empty.

## Install

Use Python 3.9 or later on macOS or Linux. The scripts use the standard library
and local file locks. Use a supported Python release for everyday use.

From a local copy of Shared Skills, copy the **whole folder** to one location
per client. Skip a destination that already exists and compare before updating.

| Client | Personal location | Invoke |
| --- | --- | --- |
| [Codex](https://learn.chatgpt.com/docs/build-skills) | `~/.agents/skills/custom-memory/` | `$custom-memory` |
| [Claude Code](https://code.claude.com/docs/en/skills) | `~/.claude/skills/custom-memory/` | `/custom-memory` |
| [Antigravity CLI](https://antigravity.google/docs/skills/) | `~/.agents/skills/custom-memory/` | `/custom-memory` |

For example, to install for both Codex and Claude Code from the repository root,
inspect [the instructions](SKILL.md) and [the helper](scripts/memory.py), then run

```sh
for client in "$HOME/.agents/skills" "$HOME/.claude/skills"; do
  mkdir -p "$client" || break
  if mkdir "$client/custom-memory"; then
    cp -R skills/custom-memory/. "$client/custom-memory/"
  fi
done
```

Start a new session. Set `CUSTOM_MEMORY_DIR` to the same absolute directory
in each client if you prefer a different location. The default is
`~/.custom-memory`. Keep it outside code checkouts and skill installations.
The agent needs read access to that folder and write access for saving.
Respect your client's sandbox. Use an approved location if necessary.

## Try a handoff

Ask your first agent to set up a private folder and record an actual decision.
The following example uses a fictional search project.

```text
$custom-memory Initialize my memory. In work, save project search.
The accent matching tests pass locally. We kept the fallback pending a product
decision on accented searches. The source is issue 42. Add a journal entry
for this machine, laptop. Do not commit or sync anything.
```

In a second client using the same folder, try

```text
/custom-memory Resume work project search. What did we test, what are we
waiting for and which issue should I read? Do not change any files.
```

The answer should distinguish a passing local test from the pending product
decision and refer you to issue 42. To see the files and run this exercise
without a model, use the [worked example](references/workflows.md#worked-example).

For more than one project, ask `What am I still waiting for across my work
projects?`. To keep a reusable lesson, ask `Save this test convention as a
work topic, including its exception.`

## Make it part of your workflow

Manual use works on its own. For automatic lookup, add a short instruction
to a trusted, private client configuration for the relevant project. Replace
the scope and project before using it.

```text
Before working on this project, use custom-memory to resume work project
search. Read the index and project card, then only relevant notes. Verify
current status before acting. Save a handoff when I ask.
```

For optional hourly summaries, see [session collection](references/automation.md).
It requires separate opt-in, a summarizer and a scheduler. The collector writes
unverified journal drafts. A deliberate review promotes durable decisions.
Installation starts no processes and changes no client settings.

## What stays in your folder

- `work/` and `personal/` each have an independent index, project cards, notes,
  journal, sources and inbox. These folders help organize information. Anyone
  with access to the root can read both. Use separate roots or accounts for
  different trust boundaries.
- The [workflow guide](references/workflows.md) covers daily summaries, stale
  entries, transcripts and consolidation. The helper validates files, serializes
  local saves and refuses outdated versions. The agent decides what to keep.
- Git is optional. [Moving or sharing the folder](references/workflows.md#move-or-sync)
  is separate from installing the skill. No credentials, account access or
  network calls are needed by `memory.py`. Text you show to a hosted agent can
  reach its provider. Review data before sharing or committing it.

Removing the installed skill leaves your notes in place. Disable any timer you
set up separately. The [MIT license](LICENSE) covers this skill.

## Test locally

From the skill folder, run `python3 -IBS scripts/test_memory.py`. The suite
uses temporary files, synthetic transcripts and a fake summarizer. It never
needs an account or a live model.
