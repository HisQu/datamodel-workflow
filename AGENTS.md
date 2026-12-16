# Agent instructions (DMW v2)

Each rule keeps its stable slug (`<!-- rule:… -->`).
Evidence is in [the register](docs/process-retro-2026-10-20.md).
Each `<!-- evidence:#slug -->` points to that rule's heading there.

## Current phase: building the MVP

DMW v2 is a clean-room redesign. Johannes approved the requirements and the
architecture on 2026-10-19 ([requirements](docs/requirements.md),
[architecture](docs/architecture.md), ADR-0003 to ADR-0006). The MVP is built in the
milestone order of [architecture §9](docs/architecture.md#9-mvp-build-order).

<!-- rule:engineering-bar --> <!-- evidence:#engineering-bar -->
The MVP completes the architecture and system design properly; it is not the fastest
thing out. Code is strongly typed and explicitly named. Status changes are explicit
state machines. Domain logic is stateless where possible. Concerns are separated and
nothing is duplicated. Tests defend the agreed design and the crucial behaviour, not
trivia or implementation details, so they never block unifying code. Build only what the
requirements' MVP rows ask for, and leave room for what comes after.

<!-- rule:code-organisation --> <!-- evidence:#code-organisation -->
Code organisation (Johannes, 2026-10-19): keep files under about 500 lines where it makes
sense, and modular. Group files into subfolders by concern; a flat folder with around
twenty files is a sign to split. Reducing, condensing and fixing code is welcome as long
as the functionality still works and the result is cleaner.

- **The ontology moves with DMW.** <!-- rule:ontology-moves-with-dmw --> <!-- evidence:#ontology-moves-with-dmw --> (Johannes,
  2026-10-28) A change to DMW's process model changes `dmw-process.ttl` in the same commit;
  `just check-process-model` enforces it, with today's gaps in its baseline.
- **Checks start as ratchets.** <!-- rule:ratchet-baselines --> <!-- evidence:#ratchet-baselines --> A new check lists today's
  violations in a baseline next to it, each with a reason. The baseline only shrinks.
- **Reuse components, don't rebuild them.** <!-- rule:reuse-components --> <!-- evidence:#reuse-components --> Large, maintained
  projects with a use of their own elsewhere stay their own repos; DMW pins them and improves
  them through pull requests there. Small code only DMW needs moves under DMW, into the
  module that owns its job, and its copies go (2026-10-26). Decide by size, outside use and
  maintenance, and report every copy, move or rebuild with its reason. Ask Johannes first
  only for a large, maintained component, a HisQu component NFR-17 names, or a move that
  can't be undone.
- **Discover, don't hardcode.** <!-- rule:discover-provider-facts --> <!-- evidence:#discover-provider-facts --> Provider and model
  facts come from the providers at run time, never from constants in code.
- **Native and memory-light.** <!-- rule:native-low-memory --> <!-- evidence:#native-low-memory --> Prefer native dependencies
  with a small memory footprint, above all for long-running services; name a non-JVM option
  first (Johannes, 2026-10-19). A working JVM tool that saves a rebuild is weighed by its
  memory cost, not excluded.

## How decisions are made

- **Johannes designs; agents give input.** <!-- rule:johannes-designs --> <!-- evidence:#johannes-designs --> His words come in
  chat and are recorded verbatim in the project's private record, which is not part of this
  repository; `docs/sources/johannes-intent-*.md` is its index by date and subject, with
  the anchors the design cites (2026-12-16). `docs/notes/` is
  open to him. Never edit his notes or his recorded words. When asked, sort them into design
  documents using `docs/outlines/`, keep his intent and link each item back to its source.
  Ask when his intent or the domain is unclear; agents fill design and implementation gaps,
  following established practice, and report them. Where the spec and his words disagree,
  report it. Before asking him, look up how v1 decided it (`../legacy/`, and the branches
  in `docs/carry-over/v1-branches.md`) or what established practice does, and answer with
  that evidence. Proposals go to [docs/open-questions.md](docs/open-questions.md), or to the
  orchestrator if your brief says so.
- **Top-down order:** <!-- rule:top-down-order --> <!-- evidence:#top-down-order --> requirements → architecture →
  component specs → carry-over. A lower document never decides something a higher one
  leaves open; raise it as an open question.
- **v1 is evidence, not a template.** <!-- rule:v1-is-evidence --> <!-- evidence:#v1-is-evidence --> Cite v1 as
  `legacy/<group>/<repo>/<path>`. Nothing enters v2 by default. It enters through an
  explicit row in `docs/carry-over/carry-over-matrix.md`.
- **Decisions** <!-- rule:provisional-builds --> <!-- evidence:#provisional-builds --> that are hard to reverse get an ADR in
  `docs/adr/`. Johannes accepts ADRs.
  Build a proposed ADR, or a fixed default that decides who may merge, approve or run
  something, only as far as the MVP row needs, and call it "built provisionally, awaiting
  acceptance" in the commit message and the report. A default that is a setting in the
  permission system can be changed later, so it follows the normal decision rules.
- **Owner and level first** <!-- rule:owner-and-level-first --> <!-- evidence:#owner-and-level-first --> (Johannes, 2026-10-21).
  Before building, fixing or reviewing, question the design: what abstraction level and
  owner should hold this job? Keep one owner for each job, state and decision; reuse or fix
  it there, or route the issue with evidence. Use
  [architect/references/design-red-flags.md](.claude/skills/architect/references/design-red-flags.md)
  for the check. Resolve authority through the existing decision rules. Before each step,
  ask what it would change: skip a step whose result is already known or can't change the
  decision, and give every loop a budget and a stop condition (2026-10-26).
- **Writing:** <!-- rule:writing --> <!-- evidence:#writing --> plain English, short sentences, no filler. Stable
  IDs (`FR-…`, `NFR-…`, `C-…`, `ADR-…`, `Q-…`) so items can be discussed by ID. Diagrams
  in Mermaid.

## Workspace rules

- **`../legacy/` is read-only reference.** <!-- rule:legacy-read-only --> <!-- evidence:#legacy-read-only --> Don't commit,
  push, rebase or clean anything there without being asked. Its repos contain
  uncommitted and local-only work.
- **One checkout by default.** <!-- rule:one-checkout --> <!-- evidence:#one-checkout --> (Johannes, 2026-10-25) When
  several agents change code at once, each active package may get its own worktree under
  `../.local/wt/<package>/` with an owner file; made with `just wt new` and removed with
  `just wt retire` once merged; it is merged and removed when the package ends. No receipt
  folders, hash proofs or parked candidate branches. Commit small, coherent changes.
- **Push only gated commits.** <!-- rule:push-gated --> <!-- evidence:#push-gated --> Push only when asked. Helpers
  never push; the orchestrator pushes only commits that passed the gate (`ci-on-demand`).
- **Reference branches** <!-- rule:reference-branches --> <!-- evidence:#reference-branches --> (Johannes, 2026-10-20): `mvp-1`
  (the signed-off demo, `demo-2026-10-21`), `mvp-2` (the finished prototype) and, once it
  works end to end, `mvp-3` (ResearchSpace and source connections). Never commit to, move
  or delete them; only Johannes moves one.
- **The checkout is shared.** <!-- rule:shared-checkout --> <!-- evidence:#shared-checkout -->
  Commit only your own paths or
  hunks, on top of the current HEAD, one commit at a time across agents. Here, commit only
  through the lock commit tool, today `../.local/relay2/safe-commit.sh`, which reads HEAD
  inside its lock; without it, don't commit: ask the orchestrator. In a worktree that is
  yours alone, plain `git commit` is fine. Never stash, reset others' files, amend or
  rewrite commits. While any agent's server runs from this shared checkout, use
  `uv run --no-sync` (`UV_NO_SYNC=1` for `just`); a package worktree doesn't need it.
- **Checks before every commit.** <!-- rule:pre-commit-checks --> <!-- evidence:#pre-commit-checks -->
  Run `/simplify` (or
  `/code-review` on the diff), then `/verify` as far as the change needs. Where slash
  skills aren't available, review your own diff with the design lens
  (`owner-and-level-first`) and run `just verify`. Docs-only commits need no test run. Name
  any check you couldn't run in the commit message.
- **One gate; cloud CI on demand.** <!-- rule:ci-on-demand --> <!-- evidence:#ci-on-demand --> `just gate` is the gate
  before a push. Cloud CI does not run on push; start it only when someone needs it
  (`just ci-cloud`, or label a pull request `ci`). A cloud run is for what only GitHub can
  give: a file someone downloads, or a system the fleet lacks. Whatever can run on the fleet
  or locally runs there, and a commit passes there before any cloud run starts on it
  (Johannes, 2026-11-07 and 2026-11-22). After changing `.github/workflows`, run
  `just check-ci`.
- **Clean up what you made, keep what has use.** <!-- rule:resources-cleanup --> <!-- evidence:#resources-cleanup --> Remove
  only what your own work created and no longer needs; keep results, documentation and
  reusable scripts where they are, or move them where they belong. Temporary things clean
  themselves up: temp folders on every exit path, and containers you start carry an owner
  label, limits and `--rm`. Scratch under `../.local/` names its owner and expiry. Never
  remove what another owner made, and never prune Docker; when unsure whether something
  is still needed, ask. Stop only your own processes, by exact PID. Run at most one web dev
  server and one server process, only while you use them.
- Project skills and the built-ins we rely on are listed in
  [.claude/skills/README.md](.claude/skills/README.md).

## Privacy and diagnostic access (carried from v1)

<!-- rule:privacy --> <!-- evidence:#privacy -->
- Never access, search, collect or expose personal data. Existing sign-ins or browser
  permissions do not authorize access to personal content.
- Do not read secret files (`.env`, `*.pem`, keyrings, tokens). A configuration check may
  report whether a value is present, never its value.
- Never access the server database, real user records or personal threads. Database work
  uses disposable test databases with fictional fixtures only.
- Screenshots and reports show fictional or sanitized content only.
- **Exception, v1 server transition** <!-- rule:v1-server-transition; expires when the transition is done --> <!-- evidence:#v1-server-transition -->
  (Johannes, 2026-10-20): for this one job, Claude may
  SSH to the v1 server for a read-only inventory, a backup of DMW-only data, and copying it
  to Khaleesi. The plan is talked through with Johannes before any backup. Nothing on the
  server is deleted or changed unless Johannes approves an explicit list. Other apps on the
  server are not touched. Inventories show names, sizes and counts, never document contents
  or secret values. The exception ends when the transition is done.

## Delegation

<!-- rule:delegation --> <!-- evidence:#delegation -->
Start helpers with your harness's orchestration tool, so that Johannes can see their
threads. Hand rules over by reference, not by copy: point to this file and the brief, and
put only the task in the brief.
A helper can't run slash skills: name the skill file to follow
(`.claude/skills/<name>/SKILL.md`) and `just verify` in the handoff.

<!-- rule:one-owner-per-file --> <!-- evidence:#one-owner-per-file -->
Give each concurrent agent its own files or folders. When two agents must touch the same
file, one owns it and the other proposes changes to the owner.
