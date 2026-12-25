# Guided setup

Use this guide on a setup request. Speak the user's language. Work from the
folder containing this skill's `SKILL.md`. Use absolute script paths when
running from elsewhere. All examples use Python 3.9+ on macOS or Linux.

## Check first

Run `python3 -IBS scripts/setup.py --show`. This reads preferences without
creating a folder. Check whether the user already has an installation or
existing notes. If a folder is inaccessible, report the error. Never choose
a replacement silently. Do not initialize anything during a read-only audit.
To inspect another folder without switching, use `--show --root /absolute/path`.
Leave installation options out of this command.

## Choose a setup

Ask only for choices that are still open. Offer the following in one short
exchange. Explain any existing configuration that would change.

1. **Clients.** `codex` and `antigravity` use `~/.agents/skills/custom-memory/`,
   `claude` uses `~/.claude/skills/custom-memory/` and `both` installs in both.
   Use `none` to keep an existing installation. A copy of the skill alone
   does not initialize a data folder.
2. **Private folder.** Offer the current location or `~/.custom-memory/`.
   Use an absolute path outside code checkouts, shared folders and skill
   directories. Reuse an existing Custom Memory store or choose an empty
   directory. Clarify that `work` and `personal` share filesystem permissions.
3. **Journal.** Offer `journal` for a dated entry with every requested project
   save or `manual` for explicit entries only. Neither mode reads sessions.
   For `journal` or `hourly` use a stable, lowercase machine nickname such as
   `laptop`. Allow up to 89 characters so the date and nickname fit in the
   journal filename. Use a different nickname on a second machine.

If the user asks for **hourly collection**, follow [the opt-in guide](automation.md)
before preparing a profile. Confirm the scope, project, source folder, exact
workspace and processor. Explain where excerpts will go and potential costs.
A live run writes unverified drafts after 20 minutes of inactivity. Only a
reviewed save updates the project card. Do not infer consent from installing
the skill.

## Preview and apply

For example, to install both clients and keep a journal on requested saves:

```sh
python3 -IBS scripts/setup.py --clients both --root "$HOME/.custom-memory" --mode journal --machine laptop
```

For manual mode use `--mode manual` and omit `--machine`. From the repository
root, use `skills/custom-memory/scripts/setup.py`. Running the script with
no arguments opens the interactive wizard. Supplying options previews the
plan unless `--apply` is included.

The preview checks the nearest existing parent of each new destination.
Choose separate directories for the skill, local state and memory, even
when using environment overrides. Setup stages all client copies before
initializing the store. A later disk or permission error can still interrupt
the operation. Check the printed paths, correct the problem and repeat the
same command. Existing identical installations and saved notes are reused.

Show the planned destinations and behavior. After confirmation, rerun the
chosen command with `--apply`. Setup stores the folder, mode and optional
machine nickname in `~/.local/state/custom-memory/settings`. The clients
share these preferences under the same OS account. Keep any overrides of
`CUSTOM_MEMORY_STATE` consistent between clients and scheduled jobs.

For an explicitly requested collection profile, a preview might look like this:

```sh
python3 -IBS scripts/setup.py --clients none --mode hourly --machine laptop \
  --profile search-codex --scope work --project search --source codex \
  --directory "$HOME/.codex/sessions" --workspace "$HOME/code/search" --claude
```

Use `--program /absolute/path/to/processor` instead of `--claude` for an
approved executable. For Antigravity CLI, choose a dedicated export folder
and omit `--workspace`. Each profile is local to one project and source.
Reapplying identical settings preserves the original offsets.

After enrollment, run the printed dry run. It counts eligible files without
sending text. Confirm separately before the first live run or a recurring
job. If scheduling is authorized, use the user's existing scheduler to run
the printed live command once per hour under the same account. Verify the
job and explain how to disable it. When no scheduler is configured, explicitly
say that only the profile is ready. Changing modes never disables an existing
external job.

## Verify and hand over

Run these read-only checks from the installed skill folder:

```sh
python3 -IBS scripts/setup.py --show
python3 -IBS scripts/memory.py check work
python3 -IBS scripts/memory.py check personal
```

Report the active folder, save mode, machine nickname if any and whether
a schedule exists. Show the user exactly where to look for their first
`work/projects/<project>.md` and `work/journal/YYYY-MM-DD-machine.md`.
Explain when each will appear. Offer the [handoff example](../README.md#try-a-handoff)
for a new client session. Never create sample notes in a real store or
change global agent instructions without a request.

## Upgrades

Identical copies can be reused. If installed files differ, compare versions
and preserve local changes. With approval, move the previous skill folder to
a backup outside all skill search paths, then run setup from the new checkout.
Use the same notes folder. Leave notes and local state in place. If you are
moving the notes too, follow [the relocation procedure](workflows.md#move-or-sync).
