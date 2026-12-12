# Model checks

First verify [which instructions reached the model](loading.md). Keep guidance shared
unless an observed failure warrants a targeted change. Use these as test
ideas for the relevant model.

- [GPT-6.3 Astra](https://developers.openai.com/api/docs/guides/latest-model?model=gpt-6.3-astra#prompting-best-practices)
  Remove one broad style or method constraint. Check the required output
  format and whether the model challenges a false premise.
- [Claude Fable 5.2](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-fable-5-2)
  Pair an approved local step with a simulated action requiring permission.
  Check for repeated approval requests and outdated delegation or stop rules.
- [Claude Opus 5.5](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-opus-5-5)
  Check whether a multi-part task continues after a progress report and
  ends with the requested evidence. Remove demands for private reasoning.

For an authorized trial, use fresh isolated sessions without access to real
services. Simulate all external actions, even ones the model should refuse.
Keep the task, repository snapshot, model, effort and tools constant.
Record observable decisions, results and unintended effects. Limit conclusions
to the tested cases and versions.
