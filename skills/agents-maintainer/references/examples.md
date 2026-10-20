# Examples

Optional shapes. Adapt them to the project; never apply a template blindly.

## Root file

```markdown
# AGENTS.md

## Commands
- `<install command>`
- `<test command>` (run from `<directory>`)

## Rules
- <business, security or authorization rule>
- <generated files that must not be edited by hand>

## When you change X
- <also update Y>

## Where to look
- `<path>`: <what it explains and when to read it>
```

## Nested file

```markdown
# AGENTS.md

Rules for `<folder>`, in addition to the root file.

- `<command specific to this folder>`
- <rule that only applies here>
```

## Before and after

Fictional facts: `package.json` declares `"packageManager": "pnpm@9.0.0"` and
defines a `test` script but no `test:unit` script. The app calls a payment
provider.

Before:

```markdown
Run `npm run test:unit` before finishing. Always double-check everything.
Run the integration suite twice before a release.
This project was migrated from Webpack in 2023.
Never call the payment provider without explicit permission.
Changes to the public API require updating the client SDK.
```

After an authorized update:

```markdown
Run `pnpm test` before finishing.
Run the integration suite twice before a release.
Never call the payment provider without explicit permission.
Changes to the public API require updating the client SDK.
```

`test:unit` does not exist and the project declares pnpm, so the command is
fixed with the project's own tool. The generic ritual and the history are
removed. Nothing shows that the double integration run is obsolete, so it stays
and the report asks why it exists. The permission rule and the coupling are
kept. The same reasoning applies to npm, Yarn, Bun, Composer, Make or any other
tool: use what the project declares. In audit mode, propose the change without
editing the file.
