# AGENTS Maintainer

Check what an agent will actually read before it starts a task. Find missing,
incorrect or redundant guidance in `AGENTS.md`, `CLAUDE.md`, scoped rules and
existing skills. A useful edit might add the only command that tests a module,
or leave a repeated check intact because its purpose is unclear.

## Usage

Copy the complete folder to a [Codex](https://learn.chatgpt.com/docs/build-skills)
or [Claude Code](https://code.claude.com/docs/en/skills) skill directory.
Keep the scripts and references beside `SKILL.md`.

Use `$agents-maintainer` explicitly in Codex. The included
[invocation policy](agents/openai.yaml) disables automatic selection there.

```text
$agents-maintainer Audit this repository's instructions. What might an agent miss if it starts at the root?
```

```text
$agents-maintainer Simplify ./AGENTS.md and add any missing validation steps supported by CI.
```

In Claude Code, use `/agents-maintainer` or describe a matching task.

```text
/agents-maintainer Review .claude/rules/ and explain when each rule takes effect.
```

```text
/agents-maintainer Update the instructions in skills/example/SKILL.md. Preserve its inputs and output format.
```

## What to expect

- **Audit** is the default. It leaves files unchanged and reports findings
  with file and line evidence, open questions and a proposed diff when useful.
- **Update** edits only the requested guidance. A bare filename refers to the
  target directory. Personal overrides and nested repositories need explicit
  targeting. For generated content or installed third-party skills, expect a
  proposed change at the source.
- Both modes check commands against their definitions without running project
  workflows. They preserve permissions, business rules and required checks.
  See [examples](references/examples.md) and [loading rules](references/loading.md).

## Optional inventory

The skill can work by reading files directly. For a large Git repository,
the bundled helper uses Git and Python 3 with the standard library. Run this
from the skill folder, replacing the placeholder with the project path.

```sh
python3 -IS scripts/inventory.py "<project-root>"
```

Each row gives a byte count or `link` and a quoted relative path. The list
can include private filenames. Keep it local. It omits untracked ignored files
and does not establish which instructions a client loaded.

## Limits

Static review cannot prove that a command works or that a model performs
better. A shorter file alone establishes neither. The skill distinguishes
walkthroughs from tests in isolated environments.

Read-only mode governs the agent's actions. Git can run configured programs,
and a client may invoke Git before the skill starts. When strict isolation
is required, establish it before launching the client.

## License

[MIT](LICENSE).
