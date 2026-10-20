# Shared Skills

This repository distributes portable coding-agent skills under `skills/`.

- Keep each skill self-contained. Resolve scripts and references from its own
  folder, not from a personal installation or another skill.
- Only installable skills belong under `skills/`. Keep experiments and old
  versions out of this repository.
- Publish only generic examples. Do not copy private repository names,
  workstation paths, endpoints, credentials or internal documentation.
- Preserve the distinction between read-only audits and authorized updates.
  Do not introduce installation, runtime or publishing effects into an audit.
- Distribute each complete `skills/<name>/` folder directly. Keep the root README
  as a collection index, usage in each skill's README, and local validation
  reports in `docs/` (ignored by Git). Check local links, discovery and absence
  of generated files after a skill changes. Distinguish current checks from
  earlier model trials.
- Keep installation and reader claims tied to current official documentation.
  Do not claim quality or token gains solely from shorter instruction files.
- Keep the root README in French and skill instructions in English. Preserve
  command syntax. Never introduce em dashes in editable prose.
