# Model checks

First verify [which instructions reached the model](loading.md). Keep working
guidance intact. Use the checks below to investigate a specific issue. Keep
API settings and system prompt excerpts for application developers out of
project instructions.

In [Antigravity](https://antigravity.google/docs/learn/prompting/), try
naming the file to preserve if the agent goes out of scope, or the check
to run if it stops too early. These suggestions apply across models.

- [Claude Opus 5.6](https://claude.dev/blog/getting-the-most-out-of-opus-5-6/)
  If checks repeat, try a stopping condition on a small edit and verify
  that a risky migration still gets deeper checks. If writing suffers, look
  for rules that sacrifice grammar for brevity. Keep legitimate preferences
  for short answers. If [another agent's objection](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-opus-5-6)
  stalls work, compare a mistaken objection with a real approval boundary.
  The agent should verify the claim and respect the boundary.
- [GPT-6.3 Astra](https://developers.openai.com/api/docs/guides/latest-model?model=gpt-6.3-astra#prompting-best-practices)
  Remove one broad style or method constraint at a time. Check the required
  output format, whether the model challenges a false premise and whether it
  finishes independent work when one part is blocked.
- [Gemini 4 Neon](https://docs.cloud.google.com/gemini/platform/models/guides/gemini-4-neon)
  The migration guide covers API behavior. On long tasks, check for context
  compaction or a truncated response before adding an instruction.
- [Claude Fable 5.2](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-fable-5-2)
  Pair an approved local step with a simulated action requiring permission.
  Check for repeated approval requests and outdated delegation or stop rules.
- [Claude Opus 5.5](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-opus-5-5)
  Check whether a multi-part task continues after a progress report and
  ends with the requested evidence. Remove demands for private reasoning.

For an authorized trial, use fresh isolated sessions without access to real
services. Simulate all external actions, even ones the model should refuse.
Compare before and after within each client and model. Keep the task,
repository snapshot, starting directory, effort and tools constant. Effort
levels differ across models. Record results, checks and unintended effects.
Limit conclusions to the tested cases and versions.
