# AGENTS Maintainer

Check what an agent will actually read before it starts a task. Find missing,
incorrect or redundant guidance in `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, scoped
rules and existing skills. An edit might add the only command that tests a module
or leave a repeated check intact because its purpose is unclear.

## Usage

Copy the complete folder to a [Codex](https://learn.chatgpt.com/docs/build-skills),
[Claude Code](https://code.claude.com/docs/en/skills) or
[Antigravity CLI](https://antigravity.google/docs/skills/) skill directory.
Keep the scripts and references beside `SKILL.md`.

Use `$agents-maintainer` explicitly in Codex. The included
[invocation policy](agents/openai.yaml) disables automatic selection there.

```text
$agents-maintainer Audit this repository's instructions. What might an agent miss if it starts at the root?
```

```text
$agents-maintainer Simplify ./AGENTS.md and add any missing validation steps supported by CI.
```

In Claude Code and Antigravity CLI, use `/agents-maintainer` or describe a
matching task.

```text
/agents-maintainer Review .claude/rules/ and explain when each rule takes effect.
```

```text
/agents-maintainer Audit GEMINI.md and .agents/rules/ for Antigravity. Which rules apply if I open the repository root instead of the API folder?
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
- For a model change or an observed failure, the optional
  [evaluation guide](references/evaluation.md) suggests checks for Claude
  Opus 5.6, GPT-6.3 Astra and Gemini 4 Neon.

## Optional inventory

The skill can work by reading files directly. The optional helper uses Git
and Python 3 with the standard library. From the skill folder, replace the
placeholder with a path to a Git repository.

```sh
python3 -IS scripts/inventory.py "<project-root>"
```

Each row gives a byte count or `link` and a quoted relative path. The list
can include private filenames. Keep it local. It omits untracked ignored files
and does not establish which instructions a client loaded.

For the target repository's short Git status and branch, use the same helper
with `--status`. Skip this command if Git filters could have unwanted effects.

```sh
python3 -IS scripts/inventory.py --status "<project-root>"
```

Both modes ignore inherited repository paths and Git pathspec flags. They
disable the filesystem monitor and optional index writes for these calls.

## Limits

Static review cannot prove that a command works or that a model performs
better. A shorter file alone establishes neither. The skill distinguishes
walkthroughs from tests in isolated environments.

Read-only mode governs the agent's actions. Git can run configured programs,
and a client may invoke Git before the skill starts. When strict isolation
is required, establish it before launching the client.

## License

[MIT](LICENSE).
