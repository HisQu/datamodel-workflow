# Project skills

Adapted copies from pstack, pinned and reviewed (see [NOTICE.md](NOTICE.md)):

- **`/architect`:** before a new component or non-trivial change. Two candidate shapes, Johannes signs off, then build and record "As built".
- **`/blast-radius`:** before designing against a claim about existing code, or before merging a diff you don't trust. Checks v1 and HisQu for reuse first.
- **`/correct`:** when the same mistake has been corrected twice. Makes it impossible by types, lint, import-linter or a test.

Anthropic's skill, unchanged and pinned (see [NOTICE.md](NOTICE.md)):

- **`/frontend-design`:** when building or reshaping UI. Grounds visual choices in the subject, avoids templated defaults, and treats interface text as design content: plain, specific, one job per element.

DMW's own skill:

- **`/one-owner-review`:** in every code review. Looks beyond the diff for jobs, rules, constants, formats and components that now exist twice or sit at the wrong owner. Reviewers' briefs name this file.
- **`/research-task`:** when the state of the art is uncertain. Writes 1–2 neutral, self-contained research prompts (results in English, every source named) for Johannes to run, then takes the results into `docs/research/`.

Built-ins we rely on instead of more skills: `/simplify` and `/code-review` for code quality, `/verify` to see a change work.

Project recipe: **`/verify`** ([verify/SKILL.md](verify/SKILL.md)) records how DMW v2 is verified: `just check`, GTA against a local fake provider, and one live Claude Code and Codex turn.
