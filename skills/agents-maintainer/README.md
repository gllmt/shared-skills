# AGENTS Maintainer

Keep a repository's `AGENTS.md` and `CLAUDE.md` accurate, concise and useful
by checking them against how the project actually works. The skill works with
any stack (PHP, JavaScript, Python, etc.) and requires no additional
dependencies: it reads the project files and, in update mode, edits only the
requested instruction files.

Designed for Codex (GPT-6 Astra) and Claude Code (Claude Opus 5.5), with one
`SKILL.md` for both.

## What it does

- **Audit** (default): read-only. Reports errors, unverified points and
  questions that need a decision, with a proposed diff when useful.
- **Update**: corrects and simplifies the requested files without changing
  the rest of the repository.

It removes repetition, generic advice and unnecessary rituals. It preserves
business rules, required validations and authorization limits. It uses the
tools declared by the project (pnpm, Bun, npm, Yarn, Composer, Make, etc.)
without imposing its own preferences. It does not run project commands.
Git is optional.

## Usage

In Codex, invoke the skill explicitly:

```text
$agents-maintainer Audit this repository's instruction files.
```

```text
$agents-maintainer Simplify ./AGENTS.md while preserving business rules.
```

In Claude Code:

```text
/agents-maintainer Audit this repository's instruction files.
```

```text
/agents-maintainer Simplify ./AGENTS.md and ./CLAUDE.md while preserving business rules.
```

Claude Code can also select the skill automatically when the request matches
its description. A filename without a path refers to the file in the target
directory, never every file with that name.

## Limitations

The audit is static: it does not prove that a command works. A shorter file
is not, by itself, evidence of better results.

Read-only behavior applies to the agent's actions. Codex and Claude Code may
run Git at startup, before the skill runs, and trigger configured filters.
Copying the repository alone does not guarantee the absence of side effects.
If that guarantee is required, execution and permission isolation must be
established before starting the client.

## License

[MIT](LICENSE).
