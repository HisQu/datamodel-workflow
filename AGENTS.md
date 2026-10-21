# Agent instructions (DMW v2)

## Current phase: building the MVP

DMW v2 is a clean-room redesign. Johannes approved the requirements and the
architecture on 2026-10-19 ([requirements](docs/requirements.md),
[architecture](docs/architecture.md), ADR-0003 to ADR-0006). The MVP is built in the
milestone order of [architecture §9](docs/architecture.md#9-mvp-build-order).

The MVP completes the architecture and system design properly; it is not the fastest
thing out. Code is strongly typed and explicitly named. Status changes are explicit
state machines. Domain logic is stateless where possible. Concerns are separated and
nothing is duplicated. Tests cover the crucial parts, not trivia. Build only what the
requirements' MVP rows ask for, and leave room for what comes after.

Code organisation (Johannes, 2026-10-19): keep files under about 500 lines where it makes
sense, and modular. Group files into subfolders by concern; a flat folder with around
twenty files is a sign to split. Reducing, condensing and fixing code is welcome as long
as the functionality still works and the result is cleaner.

- **Johannes designs; agents give input.** Johannes writes plain-English notes in
  `docs/notes/`. When asked, sort them into design documents using `docs/outlines/`. Keep
  his intent, link each item back to its note, and ask instead of filling gaps. Never
  edit his notes. Answer questions with evidence from v1 (`../legacy/`) or established
  practice. Put your own proposals in [docs/open-questions.md](docs/open-questions.md).
- **Top-down order:** requirements → architecture → component specs → carry-over.
  A lower document never decides something a higher one leaves open; raise it as an
  open question.
- **v1 is evidence, not a template.** Cite v1 as `legacy/<group>/<repo>/<path>`. Nothing
  enters v2 by default. It enters through an explicit row in
  `docs/carry-over/carry-over-matrix.md` (created once the components exist).
- **Decisions** that are hard to reverse get an ADR in `docs/adr/`. Johannes accepts ADRs.
  <!-- DMW: seven proposed ADRs and the creator_curates self-merge default were built before acceptance (audit AUD-49, §6.5). -->
  Build a proposed ADR, or a default that decides who may merge, approve or run
  something, only as far as the MVP row needs, and call it "built provisionally, awaiting
  acceptance" in the commit message and the report.
- **Owner and level first** (Johannes, 2026-10-21). Before every decision or fix, ask which
  abstraction level it belongs to and who owns it: this change, another module or lane, a
  shared component (connector, GTA, Embedding), an upstream project (ResearchSpace, Hydra,
  NRESE, Daniel's ontologies) or Johannes. Fix it where it belongs (for an upstream defect: a
  fork or pull request upstream, not a local override layer), or route it to its owner with
  evidence and a proposal. This removes infrastructure and decisions rather than adding them.
- **Writing:** plain English, short sentences, no filler. Stable IDs (`FR-…`, `NFR-…`,
  `C-…`, `ADR-…`, `Q-…`) so items can be discussed by ID. Diagrams in Mermaid.

## Workspace rules

- `../legacy/` is read-only reference. Don't commit, push, rebase or clean anything there
  without being asked. Its repos contain uncommitted and local-only work.
- One checkout. Don't create worktrees, receipt folders, hash proofs or parked candidate
  branches. Commit small, coherent changes. Push only when asked.
- **Reference branches** (Johannes, 2026-10-20): `mvp-1` (the signed-off demo,
  `demo-2026-10-21`), `mvp-2` (the finished prototype) and, once it works end to end,
  `mvp-3` (ResearchSpace and source connections). They mark each MVP to refer back to.
  Never commit to, move or delete them; only Johannes moves one.
  <!-- DMW: d1675063 swept up another agent's staged files; ad0d306c dropped a section 4f4ff6f6 had just added; temporary-index commits left the shared index stale; a `uv run` sync deleted launchers of running servers (2026-10-20). -->
- **The checkout is shared.** Commit through a temporary index read from the current
  HEAD (`GIT_INDEX_FILE`, `git read-tree HEAD`), add only your files or hunks, and check
  that `git diff --cached` shows only your changes. Then re-sync the shared index for
  those paths: `git reset -q -- <paths>`.
  <!-- DMW: 91b3de4c's index was read before a long verify run, so it silently reverted 4bd03d1e (2026-10-20). -->
  Build that index right before `git commit`, after your checks: HEAD moves while tests
  run, and an index read earlier reverts whatever others committed in between. While any agent's server runs, use
  `uv run --no-sync` (`UV_NO_SYNC=1` for `just`).
  <!-- DMW: helpers skipped /verify as "not available to me"; commits said "full just check pending: other agents' WIP" (audit AUD-54). -->
- Before every commit, run `/simplify` (or `/code-review` on the diff), then `/verify`
  (`just verify` where slash skills aren't available; it includes `just check`). Name any
  check you couldn't run in the commit message; `just check` passes on HEAD before a push.
  Files stay under about 500 lines. Reuse HisQu components rather than rebuild them.
- `just check` is the gate, run locally. Cloud CI does not run on push; start it only when
  someone needs it (`just ci-cloud`, or label a pull request `ci`). After changing
  `.github/workflows`, run `just check-ci`.
- Project skills (`/architect`, `/blast-radius`, `/correct`) and the built-ins we rely
  on are listed in [.claude/skills/README.md](.claude/skills/README.md).

## Privacy and diagnostic access (carried from v1)

- Never access, search, collect or expose personal data. Existing sign-ins or browser
  permissions do not authorize access to personal content.
- Do not read secret files (`.env`, `*.pem`, keyrings, tokens). A configuration check may
  report whether a value is present, never its value.
- Never access the server database, real user records or personal threads. Database work
  uses disposable test databases with fictional fixtures only.
- Screenshots and reports show fictional or sanitized content only.
- **Exception, v1 server transition (Johannes, 2026-10-20):** for this one job, Claude may
  SSH to the v1 server for a read-only inventory, a backup of DMW-only data, and copying it
  to Khaleesi. The plan is talked through with Johannes before any backup. Nothing on the
  server is deleted or changed unless Johannes approves an explicit list. Other apps on the
  server are not touched. Inventories show names, sizes and counts, never document contents
  or secret values. The exception ends when the transition is done.

## Delegation

Start subagents with the `t3-agents` MCP server's `spawn_agent` so their threads are
visible in T3, and oversee them with `agent_status`, `agent_read` and `agent_send`.
Include these rules in every handoff.
<!-- DMW: helpers can't run slash skills, so /verify and the reuse check of /blast-radius were skipped (2026-10-20). -->
A helper can't run slash skills: name the skill file to follow
(`.claude/skills/<name>/SKILL.md`) and `just verify` in the handoff.

Give each concurrent agent its own files or folders. When two agents must touch the same
file, one owns it and the other proposes changes to the owner.
