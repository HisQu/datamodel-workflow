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

## AGENTS.md rule evidence (moved 2026-10-30)

These comments moved from AGENTS.md without changes. The rules stay in AGENTS.md.
Each heading uses the rule's stable slug. A section without a comment means
the source rule had no inline DMW evidence comment.

### engineering-bar

No inline DMW evidence comment in the source.

### code-organisation

No inline DMW evidence comment in the source.

### ontology-moves-with-dmw

  <!-- DMW: "Make sure the ontology model for the DMW is ALWAYS updated also with the rest of the DMW itself to stay consistant and adequate to build this upon" (docs/sources/johannes-intent-2026-10-26.md, 28 Oct evening). -->

### ratchet-baselines

No inline DMW evidence comment in the source.

### reuse-components

  <!-- DMW: GTA's provider work was ported into the connector without asking (2026-10-20). -->

  <!-- DMW: context. 2026-10-20, after that silent port: "you haven't ever presented me with the decision and benefits/concerns or downsides" (docs/sources/johannes-intent-2026-10-20.md:159). Later he gave the criteria himself, 2026-10-26 JD-1: "reuse them if they are small can sometimes mean incoporate them … if they are large and have use on their own elsewhere … we can maybe pin them" (johannes-intent-2026-10-26.md:522-525); for the night of 2026-10-28 only: "take decisions where you think you got a good recommendation … if they can still be 'reversed'" (:1075). Rule-context audit R3, 2026-10-28. -->

### discover-provider-facts

No inline DMW evidence comment in the source.

### native-low-memory

  <!-- DMW: context. 2026-10-19: "We don'T want Java if possible, anythign thats RAM hogging is not possible for us" (docs/sources/johannes-intent-2026-10-19.md:123). Later: mongot, "if thats mongot then yes" (johannes-intent-2026-10-20.md:269); ROBOT, "i asked for ROBOT to be a tool we can use … Did we assess its better to just redo the parts we need ourselves?" (2026-10-27, johannes-intent-2026-10-26.md:873). Rule-context audit R7, 2026-10-28. -->

### johannes-designs

  <!-- DMW: context. "Ask instead of filling gaps" belonged to the design phase of 2026-10-18 and -19; he has never written in docs/notes/. Later: "i am trusting you to also come up with some good solutions throughout the app design whiel implementing!" (johannes-intent-2026-10-19.md:276); "i think you can figure out the correct way to model my intent" (2026-10-26, johannes-intent-2026-10-26.md:228); "take decisions where you think you got a good recommendation … if they can still be 'reversed'" (for the night of 2026-10-28 only, :1075); balanced by "please ask if thigns become unclear" (johannes-intent-2026-10-20.md:528). Rule-context audit R11, 2026-10-28. -->

### top-down-order

No inline DMW evidence comment in the source.

### v1-is-evidence

No inline DMW evidence comment in the source.

### provisional-builds

  <!-- DMW: seven proposed ADRs and the creator_curates self-merge default were built before acceptance (audit AUD-49, §6.5). -->

  <!-- DMW: context. On defaults he asked for settings: D3, "This is a permission system and setting question rather than a specific one" (2026-10-26, johannes-intent-2026-10-26.md:85-87); D24, "i accept the defaults as defaults but i asked for this to be configurable in the permission system" (:201-202); MA-C1, "Yes accepted as default and configurable in permissions" (2026-10-28, :1105). Rule-context audit R12, 2026-10-28. -->

### owner-and-level-first

No inline DMW evidence comment in the source.

### writing

No inline DMW evidence comment in the source.

### legacy-read-only

No inline DMW evidence comment in the source.

### one-checkout

  <!-- DMW: in the shared checkout, three commits swept up another agent's uncommitted files in one week, one of them the orchestrator's (2026-10-25). -->

### push-gated

No inline DMW evidence comment in the source.

### reference-branches

No inline DMW evidence comment in the source.

### shared-checkout

  <!-- DMW: d1675063 swept up another agent's staged files; ad0d306c dropped a section 4f4ff6f6 had just added; temporary-index commits left the shared index stale; a `uv run` sync deleted launchers of running servers (2026-10-20). -->

  <!-- DMW: 91b3de4c's index was read before a long verify run, so it silently reverted 4bd03d1e (2026-10-20); 62717ef7 took another process's index and reverted two commits (2026-10-21). -->

### pre-commit-checks

  <!-- DMW: helpers skipped /verify as "not available to me"; commits said "full just check pending: other agents' WIP" (audit AUD-54). -->

### ci-on-demand

No inline DMW evidence comment in the source.

### resources-cleanup

  <!-- DMW: 186 dangling anonymous Docker volumes (≈7.6 GB) and 130+ `dmw-*` temp folders had piled up by 2026-10-25. -->

### privacy

No inline DMW evidence comment in the source.

### v1-server-transition

No inline DMW evidence comment in the source.

### delegation

<!-- DMW: helpers can't run slash skills, so /verify and the reuse check of /blast-radius were skipped (2026-10-20). -->

### one-owner-per-file

No inline DMW evidence comment in the source.

