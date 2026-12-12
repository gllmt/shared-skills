# Shared Skills

Reusable skills for coding agents. Each folder under `skills/` contains a
self-contained skill, its instructions and supporting resources.

## Available skills

| Skill | Purpose | Target tools |
| --- | --- | --- |
| [agents-maintainer](skills/agents-maintainer/README.md) | Find and fix gaps, errors and repetition in AGENTS.md, CLAUDE.md, scoped rules and skills. | Codex, Claude Code |

Each skill's README describes its requirements, examples and limitations.

## Installation

From a local copy of this repository, copy the complete `skills/<skill>/`
folder into one location per tool.

| Tool | For your account | For a project |
| --- | --- | --- |
| Codex | `~/.agents/skills/<skill>/` | `.agents/skills/<skill>/` |
| Claude Code | `~/.claude/skills/<skill>/` | `.claude/skills/<skill>/` |

For example, copy `skills/agents-maintainer/` to
`~/.agents/skills/agents-maintainer/` for Codex or
`~/.claude/skills/agents-maintainer/` for Claude Code.
Keep all resources in the folder. If the destination already exists, compare
the versions before updating it.

See the installation locations in the [Codex skills](https://learn.chatgpt.com/docs/build-skills)
and [Claude Code skills](https://code.claude.com/docs/en/skills) guides.

## License

[MIT](LICENSE). Each skill includes its own license file so it can be copied independently.
