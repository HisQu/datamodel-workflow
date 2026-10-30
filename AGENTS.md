# Agent instructions (DMW v2)

Each rule carries a stable slug (`<!-- rule:… -->`) so it can be discussed and moved by ID.
Evidence for a rule sits beside it as a `DMW:` comment; the register is
[docs/process-retro-2026-10-20.md](docs/process-retro-2026-10-20.md).

## Current phase: building the MVP

DMW v2 is a clean-room redesign. Johannes approved the requirements and the
architecture on 2026-10-19 ([requirements](docs/requirements.md),
[architecture](docs/architecture.md), ADR-0003 to ADR-0006). The MVP is built in the
milestone order of [architecture §9](docs/architecture.md#9-mvp-build-order).

<!-- rule:engineering-bar -->
The MVP completes the architecture and system design properly; it is not the fastest
thing out. Code is strongly typed and explicitly named. Status changes are explicit
state machines. Domain logic is stateless where possible. Concerns are separated and
nothing is duplicated. Tests defend the agreed design and the crucial behaviour, not
trivia or implementation details, so they never block unifying code. Build only what the
requirements' MVP rows ask for, and leave room for what comes after.

<!-- rule:code-organisation -->
Code organisation (Johannes, 2026-10-19): keep files under about 500 lines where it makes
sense, and modular. Group files into subfolders by concern; a flat folder with around
twenty files is a sign to split. Reducing, condensing and fixing code is welcome as long
as the functionality still works and the result is cleaner.

- **The ontology moves with DMW.** <!-- rule:ontology-moves-with-dmw --> (Johannes,
  2026-10-28) A change to DMW's process model changes `dmw-process.ttl` in the same commit;
  `just check-process-model` enforces it, with today's gaps in its baseline.
  <!-- DMW: "Make sure the ontology model for the DMW is ALWAYS updated also with the rest of the DMW itself to stay consistant and adequate to build this upon" (docs/sources/johannes-intent-2026-10-26.md, 28 Oct evening). -->
- **Checks start as ratchets.** <!-- rule:ratchet-baselines --> A new check lists today's
  violations in a baseline next to it, each with a reason. The baseline only shrinks.
- **Reuse components, don't rebuild them.** <!-- rule:reuse-components --> Large, maintained
  projects with a use of their own elsewhere stay their own repos; DMW pins them and improves
  them through pull requests there. Small code only DMW needs moves under DMW, into the
  module that owns its job, and its copies go (2026-10-26). Decide by size, outside use and
  maintenance, and report every copy, move or rebuild with its reason. Ask Johannes first
  only for a large, maintained component, a HisQu component NFR-17 names, or a move that
  can't be undone.
  <!-- DMW: GTA's provider work was ported into the connector without asking (2026-10-20). -->
  <!-- DMW: context. 2026-10-20, after that silent port: "you haven't ever presented me with the decision and benefits/concerns or downsides" (docs/sources/johannes-intent-2026-10-20.md:159). Later he gave the criteria himself, 2026-10-26 JD-1: "reuse them if they are small can sometimes mean incoporate them … if they are large and have use on their own elsewhere … we can maybe pin them" (johannes-intent-2026-10-26.md:522-525); for the night of 2026-10-28 only: "take decisions where you think you got a good recommendation … if they can still be 'reversed'" (:1075). Rule-context audit R3, 2026-10-28. -->
- **Discover, don't hardcode.** <!-- rule:discover-provider-facts --> Provider and model
  facts come from the providers at run time, never from constants in code.
- **Native and memory-light.** <!-- rule:native-low-memory --> Prefer native dependencies
  with a small memory footprint, above all for long-running services; name a non-JVM option
  first (Johannes, 2026-10-19). A working JVM tool that saves a rebuild is weighed by its
  memory cost, not excluded.
  <!-- DMW: context. 2026-10-19: "We don'T want Java if possible, anythign thats RAM hogging is not possible for us" (docs/sources/johannes-intent-2026-10-19.md:123). Later: mongot, "if thats mongot then yes" (johannes-intent-2026-10-20.md:269); ROBOT, "i asked for ROBOT to be a tool we can use … Did we assess its better to just redo the parts we need ourselves?" (2026-10-27, johannes-intent-2026-10-26.md:873). Rule-context audit R7, 2026-10-28. -->

## How decisions are made

- **Johannes designs; agents give input.** <!-- rule:johannes-designs --> His words come in
  chat and are recorded verbatim in `docs/sources/johannes-intent-*.md`; `docs/notes/` is
  open to him. Never edit his notes or his recorded words. When asked, sort them into design
  documents using `docs/outlines/`, keep his intent and link each item back to its source.
  Ask when his intent or the domain is unclear; agents fill design and implementation gaps,
  following established practice, and report them. Where the spec and his words disagree,
  report it. Before asking him, look up how v1 decided it (`../legacy/`, and the branches
  in `docs/carry-over/v1-branches.md`) or what established practice does, and answer with
  that evidence. Proposals go to [docs/open-questions.md](docs/open-questions.md), or to the
  orchestrator if your brief says so.
  <!-- DMW: context. "Ask instead of filling gaps" belonged to the design phase of 2026-10-18 and -19; he has never written in docs/notes/. Later: "i am trusting you to also come up with some good solutions throughout the app design whiel implementing!" (johannes-intent-2026-10-19.md:276); "i think you can figure out the correct way to model my intent" (2026-10-26, johannes-intent-2026-10-26.md:228); "take decisions where you think you got a good recommendation … if they can still be 'reversed'" (for the night of 2026-10-28 only, :1075); balanced by "please ask if thigns become unclear" (johannes-intent-2026-10-20.md:528). Rule-context audit R11, 2026-10-28. -->
- **Top-down order:** <!-- rule:top-down-order --> requirements → architecture →
  component specs → carry-over. A lower document never decides something a higher one
  leaves open; raise it as an open question.
- **v1 is evidence, not a template.** <!-- rule:v1-is-evidence --> Cite v1 as
  `legacy/<group>/<repo>/<path>`. Nothing enters v2 by default. It enters through an
  explicit row in `docs/carry-over/carry-over-matrix.md`.
- **Decisions** <!-- rule:provisional-builds --> that are hard to reverse get an ADR in
  `docs/adr/`. Johannes accepts ADRs.
  <!-- DMW: seven proposed ADRs and the creator_curates self-merge default were built before acceptance (audit AUD-49, §6.5). -->
  Build a proposed ADR, or a fixed default that decides who may merge, approve or run
  something, only as far as the MVP row needs, and call it "built provisionally, awaiting
  acceptance" in the commit message and the report. A default that is a setting in the
  permission system can be changed later, so it follows the normal decision rules.
  <!-- DMW: context. On defaults he asked for settings: D3, "This is a permission system and setting question rather than a specific one" (2026-10-26, johannes-intent-2026-10-26.md:85-87); D24, "i accept the defaults as defaults but i asked for this to be configurable in the permission system" (:201-202); MA-C1, "Yes accepted as default and configurable in permissions" (2026-10-28, :1105). Rule-context audit R12, 2026-10-28. -->
- **Owner and level first** <!-- rule:owner-and-level-first --> (Johannes, 2026-10-21).
  Before building, fixing or reviewing, question the design: what abstraction level and
  owner should hold this job? Keep one owner for each job, state and decision; reuse or fix
  it there, or route the issue with evidence. Use
  [architect/references/design-red-flags.md](.claude/skills/architect/references/design-red-flags.md)
  for the check. Resolve authority through the existing decision rules. Before each step,
  ask what it would change: skip a step whose result is already known or can't change the
  decision, and give every loop a budget and a stop condition (2026-10-26).
- **Writing:** <!-- rule:writing --> plain English, short sentences, no filler. Stable
  IDs (`FR-…`, `NFR-…`, `C-…`, `ADR-…`, `Q-…`) so items can be discussed by ID. Diagrams
  in Mermaid.

## Workspace rules

- **`../legacy/` is read-only reference.** <!-- rule:legacy-read-only --> Don't commit,
  push, rebase or clean anything there without being asked. Its repos contain
  uncommitted and local-only work.
- **One checkout by default.** <!-- rule:one-checkout --> (Johannes, 2026-10-25) When
  several agents change code at once, each active package may get its own worktree under
  `../.local/wt/<package>/` with an owner file; made with `just wt new` and removed with
  `just wt retire` once merged; it is merged and removed when the package ends. No receipt
  folders, hash proofs or parked candidate branches. Commit small, coherent changes.
  <!-- DMW: in the shared checkout, three commits swept up another agent's uncommitted files in one week, one of them the orchestrator's (2026-10-25). -->
- **Push only gated commits.** <!-- rule:push-gated --> Push only when asked. Helpers
  never push; the orchestrator pushes only commits that passed the gate (`ci-on-demand`).
- **Reference branches** <!-- rule:reference-branches --> (Johannes, 2026-10-20): `mvp-1`
  (the signed-off demo, `demo-2026-10-21`), `mvp-2` (the finished prototype) and, once it
  works end to end, `mvp-3` (ResearchSpace and source connections). Never commit to, move
  or delete them; only Johannes moves one.
- **The checkout is shared.** <!-- rule:shared-checkout -->
  <!-- DMW: d1675063 swept up another agent's staged files; ad0d306c dropped a section 4f4ff6f6 had just added; temporary-index commits left the shared index stale; a `uv run` sync deleted launchers of running servers (2026-10-20). -->
  <!-- DMW: 91b3de4c's index was read before a long verify run, so it silently reverted 4bd03d1e (2026-10-20); 62717ef7 took another process's index and reverted two commits (2026-10-21). -->
  Commit only your own paths or
  hunks, on top of the current HEAD, one commit at a time across agents. Here, commit only
  through the lock commit tool, today `../.local/relay2/safe-commit.sh`, which reads HEAD
  inside its lock; without it, don't commit: ask the orchestrator. In a worktree that is
  yours alone, plain `git commit` is fine. Never stash, reset others' files, amend or
  rewrite commits. While any agent's server runs from this shared checkout, use
  `uv run --no-sync` (`UV_NO_SYNC=1` for `just`); a package worktree doesn't need it.
- **Checks before every commit.** <!-- rule:pre-commit-checks -->
  <!-- DMW: helpers skipped /verify as "not available to me"; commits said "full just check pending: other agents' WIP" (audit AUD-54). -->
  Run `/simplify` (or
  `/code-review` on the diff), then `/verify` as far as the change needs. Where slash
  skills aren't available, review your own diff with the design lens
  (`owner-and-level-first`) and run `just verify`. Docs-only commits need no test run. Name
  any check you couldn't run in the commit message.
- **One gate; cloud CI on demand.** <!-- rule:ci-on-demand --> `just gate` is the gate
  before a push. Cloud CI does not run on push; start it only when someone needs it
  (`just ci-cloud`, or label a pull request `ci`). After changing `.github/workflows`, run
  `just check-ci`.
- **Clean up what you made, keep what has use.** <!-- rule:resources-cleanup --> Remove
  only what your own work created and no longer needs; keep results, documentation and
  reusable scripts where they are, or move them where they belong. Temporary things clean
  themselves up: temp folders on every exit path, and containers you start carry an owner
  label, limits and `--rm`. Scratch under `../.local/` names its owner and expiry. Never
  remove what another owner made, and never prune Docker; when unsure whether something
  is still needed, ask. Stop only your own processes, by exact PID. Run at most one web dev
  server and one server process, only while you use them.
  <!-- DMW: 186 dangling anonymous Docker volumes (≈7.6 GB) and 130+ `dmw-*` temp folders had piled up by 2026-10-25. -->
- Project skills and the built-ins we rely on are listed in
  [.claude/skills/README.md](.claude/skills/README.md).

## Privacy and diagnostic access (carried from v1)

<!-- rule:privacy -->
- Never access, search, collect or expose personal data. Existing sign-ins or browser
  permissions do not authorize access to personal content.
- Do not read secret files (`.env`, `*.pem`, keyrings, tokens). A configuration check may
  report whether a value is present, never its value.
- Never access the server database, real user records or personal threads. Database work
  uses disposable test databases with fictional fixtures only.
- Screenshots and reports show fictional or sanitized content only.
- **Exception, v1 server transition** <!-- rule:v1-server-transition; expires when the transition is done -->
  (Johannes, 2026-10-20): for this one job, Claude may
  SSH to the v1 server for a read-only inventory, a backup of DMW-only data, and copying it
  to Khaleesi. The plan is talked through with Johannes before any backup. Nothing on the
  server is deleted or changed unless Johannes approves an explicit list. Other apps on the
  server are not touched. Inventories show names, sizes and counts, never document contents
  or secret values. The exception ends when the transition is done.

## Delegation

<!-- rule:delegation -->
Start helpers with your harness's orchestration tool, so that Johannes can see their
threads. Hand rules over by reference, not by copy: point to this file and the brief, and
put only the task in the brief.
<!-- DMW: helpers can't run slash skills, so /verify and the reuse check of /blast-radius were skipped (2026-10-20). -->
A helper can't run slash skills: name the skill file to follow
(`.claude/skills/<name>/SKILL.md`) and `just verify` in the handoff.

<!-- rule:one-owner-per-file -->
Give each concurrent agent its own files or folders. When two agents must touch the same
file, one owns it and the other proposes changes to the owner.
