# Project skills

Adapted copies from pstack, pinned and reviewed (see [NOTICE.md](NOTICE.md)):

- **`/architect`:** before a new component or non-trivial change. Two candidate shapes, Johannes signs off, then build and record "As built".
- **`/ui-review`:** every UI/UX review of DMW screens: meaning first, the process made visible, focus, established practice, his intent decides (Johannes, 4 Nov).
- **`/blast-radius`:** before designing against a claim about existing code, or before merging a diff you don't trust. Checks v1 and HisQu for reuse first.
- **`/correct`:** when the same mistake has been corrected twice. Makes it impossible by types, lint, import-linter or a test.

The shared design lens, [architect/references/design-red-flags.md](architect/references/design-red-flags.md), is the one owner and level check for designing, building and reviewing (AGENTS.md, `owner-and-level-first`). Builder and reviewer briefs name it.

For screens, the DMW UI standard at the top of [frontend/docs/ui-primitives.md](../../frontend/docs/ui-primitives.md) binds first, over any design skill: the shared part for each job, the same look and words, no new look. Then:

- **`/design-with-intent`**: when building or reshaping UI, within the standard. It is a Lords global skill (`lords-command/stack/global/skills/design-with-intent`); Lords installs it into this folder, and Git ignores that copy, so a checkout without Lords lacks it.
- **`/ui-review`:** to judge the result.

Anthropic's `frontend-design` (unchanged and pinned, see [NOTICE.md](NOTICE.md)) was retired in Lords on 17 Nov: it asks for a new look per page. Don't use it for DMW screens.

DMW's own skill:

- **`/research-task`:** when the state of the art is uncertain. Writes 1–2 neutral, self-contained research prompts (results in English, every source named) for Johannes to run, then takes the results into `docs/research/`.

Built-ins we rely on instead of more skills: `/simplify` and `/code-review` for code quality, `/verify` to see a change work.

Project recipe: **`/verify`** ([verify/SKILL.md](verify/SKILL.md)) records how DMW v2 is verified: `just check`, GTA against a local fake provider, and one live Claude Code and Codex turn.
