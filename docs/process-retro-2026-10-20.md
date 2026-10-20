# Process retro, 2026-10-20

Johannes asked for the skills behind the mishaps of 2026-10-20 to be improved slightly,
without generalising. Sources: [the audit](architecture-audit-2026-10-20.md) (§6.5,
AUD-49, AUD-54, RC-1, RC-3) and the session's commits. Each change carries a
`<!-- DMW: … -->` comment naming its mishap.

This table is also the start of the security and process review register the audit asks
for (AUD-54). Add a row per review finding or process mishap; keep the residual risk.

## Process register

| ID | Mishap (evidence) | Cause | Change made |
|---|---|---|---|
| PR-1 | Helpers said `/verify` and `/simplify` "aren't available to me" and skipped the verify recipe. | Delegated helpers can't run slash skills; the recipe existed only as a skill. | `just verify` runs verify §1–2. `verify/SKILL.md` and AGENTS.md (pre-commit, Delegation) point helpers to it and to the skill file. |
| PR-2 | The pre-commit gate was skipped: "Full just check pending: other agents' WIP in the tree" (`d1675063`; AUD-54). | Others' unfinished edits break the full gate in the shared checkout. | AGENTS.md: name every check you couldn't run in the commit message; `just check` passes on HEAD before a push. Residual: serialised integration (audit §6.5 item 6) is Johannes's call. |
| PR-3 | 166 MongoDB tests skip in `just check` (AUD-54). | `server/tests/conftest.py` skips `mongo_integration` tests when `DMW_TEST_MONGO_URL` is unset. | `just verify` refuses to run without `DMW_TEST_MONGO_URL`. Proposed, not done (outside the skill scope): the conftest fails instead of skipping unless an explicit opt-out is set. |
| PR-4 | `d1675063` (security M-1) also committed the vector agent's connector files. | Plain `git add`/`git commit` in a shared index. The practice was only in one agent's memory. | AGENTS.md "The checkout is shared": temporary index from current HEAD, only your paths or hunks. |
| PR-5 | `ad0d306c` dropped the "As built: reuse first" section `4f4ff6f6` had just added; restored in `2180ee3e`. | The file was staged from a HEAD older than `4f4ff6f6`. | Same rule: read the index from the *current* HEAD and check `git diff --cached` shows only your changes. |
| PR-6 | Temporary-index commits left the shared index out of step. | No re-sync after committing. | Same rule: `git reset -q -- <paths>` afterwards. |
| PR-7 | A `uv run` deleted command launchers while other agents' servers ran. | `uv run` (also inside `just`) syncs the environment and replaces locked launchers. | Same rule: `uv run --no-sync`, `UV_NO_SYNC=1` for `just`. |
| PR-8 | Helpers designed or rebuilt before checking for existing components (the GTA lesson). | No reuse check before design. | None now: `blast-radius` and `architect` Phase A already require it. The remaining gap was PR-1 (helpers couldn't invoke the skill); the Delegation line covers it. |
| PR-9 | Corpus specifics in generic items: annual-report table columns in the web app, "invented register of petitions" in the generic prompts. | Built against one example corpus; nothing checks domain neutrality (requirements §2.3) in content or UI wording. | `architect` red flag "Corpus specifics in a generic item". Proposed, not done: a check over the generic seed items and the core (`scripts/core_boundary.toml` covers libraries only), per `/correct`. |
| PR-10 | Seven proposed ADRs built before acceptance (AUD-49); decisions outrun acceptance (§6.5). | Nothing said how far a proposed ADR may be built. | AGENTS.md Decisions and `architect` Phase C: build only as far as the MVP row needs, marked "built provisionally, awaiting acceptance". Residual: the decision docket (audit D-3) is Johannes's call. |
| PR-11 | `creator_curates` let a project's creator approve their own changes, tools included (`41f50b58`); four eyes for tools came later (`02f1b600`, H-1). | An authority default was treated as reversible engineering. | AGENTS.md Decisions: a default that decides who may merge, approve or run something is built provisionally like a proposed ADR. |
| PR-12 | RC-1 (Git and MongoDB effects not durable) and RC-3 (checks validate the parts, not the merged result). | Design gaps in the merge and effect code. | None: not a skill problem. That code predates `blast-radius` (`a83732c2`, 2026-10-19 18:41); the fix is the audit's command primitive, effect journal and merged-tree check. |

No change to `correct` or `research-task`: no mishap traces to them.

## Security review register

The series H-1 to L-10 has commits for H-1 to H-3, M-1 to M-6, M-8, L-1 to L-7, L-9
and L-10 (subjects name the ID). M-7 is fixed by installation account approval (2026-10-20): invited accounts now require
their own sign-up, email verification and installation approval; project administrators
cannot activate accounts. See [accounts, As built](components/accounts.md#as-built-installation-account-approval-m-7-2026-10-20).
No commit names L-8. The residual risks are not yet
recorded; take them from the series' reports when they are filed here.
