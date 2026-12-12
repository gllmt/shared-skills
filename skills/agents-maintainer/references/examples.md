# Worked examples

These projects are fictional. Use the actual project's evidence for each
decision. In audit mode, present proposed changes without editing files.

## Fix a command and keep an unexplained check

The root `package.json` declares `pnpm@9.0.0` and defines `test`. It has no
`test:unit` script. The CI job for unit tests runs `pnpm test` at the root.

Before

```markdown
Run `npm run test:unit` before finishing. Always double-check everything.
Run the integration suite twice before a release.
This project was migrated from Webpack in 2023.
Never call the payment provider without explicit permission.
Changes to the public API require updating the client SDK.
```

After an authorized edit

```markdown
Run `pnpm test` from the repository root before finishing.
Run the integration suite twice before a release.
Never call the payment provider without explicit permission.
Changes to the public API require updating the client SDK.
```

CI establishes which command covers the intended tests. Remove the generic
reminder and obsolete history. Keep the permission boundary, the API coupling
and both integration runs. Ask why the second run is needed in the report.

## Add guidance where it arrives in time

In a different repository the root test script skips `packages/parser/`.
The parser CI job sets `working-directory: packages/parser` and runs
`npm test`. Its generated code points to `grammar/source.txt`.

A root instruction can cover a session that starts above the module.

```markdown
For parser changes, edit `packages/parser/grammar/source.txt` before
regenerating the parser. Run `npm test` in `packages/parser/`. The root
suite skips this package.
```

If the only copy lived in `packages/parser/AGENTS.md`, a Codex session
starting at the root could miss it. Keep detailed regeneration steps in a
linked guide if the agent knows when to open it. Check the same path for
each supported client before removing a duplicate.

## Check a skill without executing it

A report skill selects a date range and writes a CSV. A neighboring skill
sends an existing report. The first skill's script requires `--from` and
`--to` and only supports `--format csv`. Its example uses `--date`.

In the editable source, correct the example against the argument parser.
Make the description specific to producing a CSV. Keep sending out of scope.
Walk through both "prepare last week's report" and "send this CSV" to check
selection. If the file is a managed copy, propose the same diff upstream.
