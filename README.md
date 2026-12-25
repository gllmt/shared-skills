# Shared Skills

Reusable skills for coding agents. Each folder under `skills/` contains a
self-contained skill, its instructions and supporting resources.

## Available skills

| Skill | Purpose | Target tools |
| --- | --- | --- |
| [agents-maintainer](skills/agents-maintainer/README.md) | Find and fix gaps, errors and repetition in AGENTS.md, CLAUDE.md, GEMINI.md, scoped rules and skills. | Codex, Claude Code, Antigravity CLI |
| [custom-memory](skills/custom-memory/README.md) | Pick up a project in another agent, track pending decisions and keep a searchable Markdown journal in your own folder. | Codex, Claude Code, Antigravity CLI |

Each skill's README describes its requirements, examples and limitations.

## Installation

For Custom Memory, the [guided installer](skills/custom-memory/README.md#guided-installation)
can copy the skill and set up your private notes folder in one step.

From a local copy of this repository, copy the complete `skills/<skill>/`
folder into one location per tool.

| Tool | For your account | For a project |
| --- | --- | --- |
| Codex | `~/.agents/skills/<skill>/` | `.agents/skills/<skill>/` |
| Claude Code | `~/.claude/skills/<skill>/` | `.claude/skills/<skill>/` |
| Antigravity CLI | `~/.agents/skills/<skill>/` | `.agents/skills/<skill>/` |

For example, copy `skills/agents-maintainer/` to
`~/.agents/skills/agents-maintainer/` for both Codex and Antigravity CLI or
`~/.claude/skills/agents-maintainer/` for Claude Code.
Keep all resources in the folder. If the destination already exists, compare
the versions before updating it.

See the installation guides for [Codex](https://learn.chatgpt.com/docs/build-skills),
[Claude Code](https://code.claude.com/docs/en/skills) and
[Antigravity](https://antigravity.google/docs/skills/).

## License

[MIT](LICENSE). Each skill includes its own license file so it can be copied independently.
