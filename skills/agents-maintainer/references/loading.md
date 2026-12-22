# Which instructions reach the agent?

Compare starting at the project root and opening a module file with starting
inside that module. For each important rule, identify its source, trigger and
first use. A warning about a command must arrive before anyone runs it.
Confirm version-sensitive behavior against the client's settings and official
guide. Report any gaps in coverage.

## Inventory and ownership

The optional [inventory](../scripts/inventory.py) lists common candidate names
in one Git tree, including tracked files and untracked files that Git does
not ignore. Numbers are working-tree byte counts. `link` marks a symlink.
The helper does not read candidate contents or descend through linked
directories. Check link targets separately within scope.

With `--status`, the helper asks Git for short status and branch information
instead. Both modes clear inherited Git directory, worktree, common directory,
index, object directory and pathspec overrides. Other Git configuration,
including filters, still applies.

Inspect relevant ignored overrides, custom names, parent files and imports
separately. Repeat for each in-scope, already checked-out submodule or nested
repository. Exclude unrelated dependencies, examples and archives. An entry
in the list says nothing about whether a client loaded it.

Distinguish a skill's source from installed copies and links. For
[skills CLI](https://github.com/vercel-labs/skills) installs, check the
relevant entry in the project's `skills-lock.json` and the global lock when
available (`~/.agents/.skill-lock.json` or `$XDG_STATE_HOME/skills/.skill-lock.json`).
Absence from a lock does not establish ownership. For managed files or
blocks, inspect the source and regeneration rules without running the
generator. Propose fixes upstream when ownership is unclear.

## Codex

Follow the [AGENTS.md guide](https://learn.chatgpt.com/docs/agent-configuration/agents-md).
After global instructions, trace the startup chain from the project root to
the working directory. With no detected root, check the working directory
alone. Deeper guidance comes later. Starting at the root leaves child files
out of this initial chain.

At each level, check `AGENTS.override.md`, `AGENTS.md`, then
`project_doc_fallback_filenames` in order. At most one contributes. Empty
content contributes no guidance. Verify selection in the installed version
before relying on fallback past an empty override. Check
`project_doc_max_bytes` (32 KiB by default) if later guidance is missing.

## Claude Code

Check [project instructions](https://code.claude.com/docs/en/memory) and
the enabled settings sources. Direct `AGENTS.md` support requires Claude
Code 2.1.277 or newer and its built-in plugin. Check the effective **Project
instructions** mode.

- In the default `claude-md-or-agents-md` mode, any `CLAUDE.md`,
  `.claude/CLAUDE.md` or `CLAUDE.local.md` in the starting directory or its
  ancestors suppresses direct `AGENTS.md` discovery, even below it.
  Personal `~/.claude/CLAUDE.md` and user rules do not count for this test.
  Without a match, check `AGENTS.md` and `.claude/AGENTS.md` along the startup
  path. A `Read` in a child directory can load its `AGENTS.md` if that
  directory has none of the three CLAUDE files.
- `claude-md-and-agents-md` reads both formats. Neither `claude-md` nor
  `managed-only` reads `AGENTS.md` directly. `AGENTS.override.md` is outside
  direct discovery in every mode.
- By default, unscoped rules under `.claude/rules/` and `~/.claude/rules/`
  load at launch. `managed-only` skips project, local and user instructions
  at launch. Even then, matching file reads or writes can load project or
  user rules filtered by `paths`, and work in a subdirectory can load its
  CLAUDE files and rules.
- Follow `@path` imports relative to the importing file. They add content to
  context. Ordinary Markdown links do not. Check `claudeMdExcludes` against
  both the link path and its target.
- Check external import approval for project imports and linked rules outside
  the working directory. A directly discovered `AGENTS.md` needs prior
  approval for external imports. Even with approval, external symlinks in
  `.claude/rules/` only load rules without `paths`. Keep local guidance if
  the replacement might not load.

## Antigravity

Follow the [discovery guide](https://antigravity.google/docs/customization-discovery/).
Check the workspace folder and each parent up to the repository root.
Starting at the root and reading `api/index.ts` does not load `api/AGENTS.md`.

- At each level, look for `AGENTS.md` and `GEMINI.md` directly and under
  `.agents/`. Check [modular rules](https://antigravity.google/docs/rules/)
  in `.agents/rules/*.md` and legacy `.agent/rules/*.md`. Antigravity skips
  modular rules without a valid `trigger` (`always_on`, `model_decision`,
  `glob` or `manual`). In a rule, `@[label](path)` includes the file contents
  while `@path` only references the file.
- Check direct entries in `.agents/rules/` and `.agents/skills/`. Inspect
  `rules.json`, `skills.json` and `agents.json` under `.agents/` for additional
  paths, including nested files the inventory lists but the client may skip.
  Check the active profile and any personal folder set in `.gemini/config.json`.
- If a rule is incomplete, check its size after includes. Each rule is
  truncated at 24,000 bytes. When global and `always_on` rules exceed their
  shared 20,000-token budget, the largest become on-demand references.

## Skill discovery

Trace what is visible for selection, what loads on invocation and what the
agent must open separately. Check the name, description, links and nearby
skills with overlapping triggers. Invoking a skill does not grant permission
to perform the actions it describes.

- [Codex](https://learn.chatgpt.com/docs/build-skills) looks for project
  skills in `.agents/skills/` from the working directory up to the repository
  root. Under `policy` in `agents/openai.yaml`, `allow_implicit_invocation: false`
  disables automatic selection while keeping explicit invocation available.
- [Claude Code](https://code.claude.com/docs/en/skills) uses `.claude/skills/`.
  Nested skills can become available as work moves into a subdirectory.
  In the frontmatter, `disable-model-invocation: true` blocks automatic use.
  Check `user-invocable` separately for manual access.
- [Antigravity](https://antigravity.google/docs/skills/) can still select a
  skill automatically when `disable-slash-command: true` blocks manual use.
  The CLI prioritizes `~/.gemini/antigravity-cli/skills/` and `~/.gemini/skills/`.
  Among global locations, `~/.gemini/config/skills/` takes precedence over
  `~/.agents/skills/`. Check the active profile's `config/skills.json` for
  additional locations. If a skill appears without its description, check
  the separate 20,000-token budget shared by user skill names, paths and
  descriptions, custom agents, workflows and MCP tools.

For other clients, verify their own selection and loading rules.
