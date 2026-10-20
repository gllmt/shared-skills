# How instruction files load

Read this when checking which files load or before moving a rule. A file that
exists is not necessarily loaded. Check what the client actually supports and
how it is configured, without changing its settings.

## Codex

- In each directory from the project root down to the working directory,
  Codex picks at most one file: `AGENTS.override.md`, otherwise `AGENTS.md`,
  otherwise a fallback name configured by the user.
- If Codex finds no project root, it only checks the working directory.
- Files closer to the working directory come later and refine earlier rules.
- The combined project files have a size limit (32 KiB by default). Keep
  essential rules early and short.
- A file in a subfolder is not loaded when Codex starts from the root.

Source: [Custom instructions with AGENTS.md](https://learn.chatgpt.com/docs/agent-configuration/agents-md)

## Claude Code

These rules describe the default behavior of recent versions. A client
setting can change them.

- Claude reads `AGENTS.md` only when there is no `CLAUDE.md`,
  `.claude/CLAUDE.md` or `CLAUDE.local.md` in the working directory or above
  it. Otherwise it reads the CLAUDE files instead. A personal
  `~/.claude/CLAUDE.md` does not count.
- So adding a root `CLAUDE.md`, even one containing only `@AGENTS.md`, stops
  nested `AGENTS.md` files from loading.
- A subfolder's `CLAUDE.md` loads when Claude works on files there. A
  subfolder's `AGENTS.md` does too, but only when Claude is reading AGENTS
  files and that subfolder has no CLAUDE file of its own.
- `@path` imports a file into context, relative to the importing file. It
  organizes text but does not reduce its size. `AGENTS.override.md` is not
  read.

Source: [How Claude remembers your project](https://code.claude.com/docs/en/memory)

## Other tools

Check the tool's own documentation. The same filename does not guarantee the
same loading rules.
