# DMW's requirements on the shared agent backbone

Status: proposal to the Harness and OWL-RS team, 25 Oct 2026. Johannes decides the ownership splits. Like
[requirements-source-control.md](requirements-source-control.md), this file states what DMW needs from a component
it does not own.

## Why

Johannes, 25 Oct 2026: "build on the backbone of what the team there builds for the agent orchestration and process
layers. That will help them make the correct splits for ownership, if you state your requirements clearly, and it will
help us going forward and delivering maintainable future scalable code."

That team builds the pieces below. DMW consumes them and does not rebuild them:

| Piece | What it holds | Owner |
|---|---|---|
| **Lords Command** | rules, intent, skills, memory and status for every agent, in layers from global to path, with provenance and history | Harness |
| **Architecture manifest and check** | layers, owners, allowed dependencies and declared fast paths, kept in each repo | Harness defines the schema; each repo fills in its own |
| **Bench catalogue and fleet** | runnable suites with provenance; job placement across hosts | Harness / fleet |
| **NRESE** | the check engine and store DMW will use | OWL-RS |
| **Attribution guard and ID map** | no AI attribution in commits; old → new commit IDs after rewrites | Harness |

The rule behind every split is AGENTS.md's "Owner and level first": each thing has one home at the level where it
belongs.

## What stays DMW's

- **Product intent and design.** Johannes's statements on DMW (`docs/sources/johannes-intent-*.md`), requirements,
  ADRs and open questions stay in this repo. DMW's top-down order governs them.
- **DMW's product library.** The skills, Workflows, memories and tool approvals that DMW's *users* work with are
  project data. DMW's own review process governs them, not Lords Command.
- **DMW's code, its manifest entries and its gate.**

## BB-1 to BB-9: Lords Command

- **BB-1. One shared checkout.** Several DMW agents work in one checkout at once, without worktrees (AGENTS.md).
  The repo layer must reach every agent in that checkout. Lane assignments must not need a worktree per agent.
- **BB-2. The tracked AGENTS.md comes from the same entries.** HisQu collaborators read `v2/AGENTS.md` without
  Lords Command. Its text must come from the public repo layer: the maintainer commits what `sync` reports. A
  `CLAUDE.local.md` that hides the tracked file must not drop any line of it.
- **BB-3. Briefs point to rules instead of restating them.** DMW's orchestrator hands rules to every helper today
  as a copied rules file (`.local/relay2/rules-2026-10-21.md`). DMW needs one composed output per repo and role that
  a brief can reference. Then a brief carries only the task.
- **BB-4. Roles.** DMW runs four kinds of agent:
  - the orchestrator;
  - lanes (Opus);
  - helpers (Sol);
  - **product agents**: Claude Code and Codex turns that DMW's connector starts for DMW users.

  Composition must be able to tell them apart.
- **BB-5. User-level text must be safe for product turns.** DMW's "extend" agent profile (accepted 21 Oct) runs
  product turns with the user's own harness home. So the user-level files reach DMW product turns on this PC.
  - User-level files may hold only what suits any agent run.
  - Development-process rules (commits, gates, lanes, fleet) go to repo layers, which product workspaces never load.
- **BB-6. Memory from DMW sessions.** The DMW orchestrator's Claude memory store becomes a `project:dmw` store, and
  Sol helpers in DMW read it through the index. Several of its notes are general working rules: token budget, no
  forward references, rules leave room for judgment, owner and level first, follow industry practice, research
  tasks for uncertainty, CI on demand, commit policy. They need a promotion route to global entries, and checks
  for duplicates of OWL-RS's equivalents.
- **BB-7. Evidence beside the rule.** AGENTS.md keeps the incident behind a rule as an HTML comment next to it
  (`<!-- DMW: … -->`). An entry needs a field for incidents and evidence links, separate from `basis` (the owner's
  quote). Johannes wants rules stated as short principles, with the concrete cases kept as evidence.
- **BB-8. Repo-tracked skills stay in the repo.** `v2/.claude/skills/` is tracked because collaborators use it. Lords
  Command indexes those skills in place (origin: this repo, this path) and doesn't move or copy them.
- **BB-9. The privacy check knows DMW's rules.** The deny-list covers DMW's standing rules:
  - no personal data;
  - secrets are never read;
  - the GraphDB licence is mounted by path only;
  - free-edition benchmark results stay internal.

  The DMW-specific parts live in the private repo layer.

## BB-10 to BB-15: Architecture manifest

- **BB-10. Language-neutral, with a backend per language.** DMW is Python (server), TypeScript (connector,
  frontend) and generated code from JSON schemas. The manifest declares layers once. The checks run through each
  language's own tool: import-linter already enforces DMW's Python contracts (`server/pyproject.toml`), and
  TypeScript needs an equivalent. The manifest must not add a second rule set beside them.
- **BB-11. Generated code is declared.** Paths such as `*/generated/*` belong to their generator and schema. The
  check flags hand edits to them.
- **BB-12. Cross-repo contracts and pins.** DMW depends on:
  - NRESE through HTTP;
  - GTA through a stdio sidecar pinned to a commit;
  - the ResearchSpace fork through an image digest;
  - the Embedding service.

  The manifest records each contract, its version and its pin, so a change on either side shows who is affected.
- **BB-13. Owners are people, lanes and generators.** Ownership per path is also the source for "give each
  concurrent agent its own files". With the manifest, that rule becomes checkable when a lane is assigned.
- **BB-14. Size and shape limits.** These are manifest checks, not prose:
  - DMW's "files under about 500 lines";
  - "a folder of around twenty files is a sign to split".

  Each repo sets its own thresholds.
- **BB-15. Declared fast paths**, as the OWL-RS design has them. DMW lists the direct paths it has today when it
  fills in its manifest, each with a reason.

## BB-16 to BB-19: Bench catalogue and fleet

- **BB-16. DMW's check-engine suite is a catalogue entry.**
  - The suite: `tools/nrese-check-ab`, with its 16 small cases, 2 chains and the 132k-triple corpus.
  - Its datasets: `docs/research/2026-10-21-nrese-check-ab-test-ontologies/`.
  - Its vendors: DMW embedded (pyoxigraph, reasonable, pySHACL), NRESE draft, NRESE repository, GraphDB Free.

  DMW owns the suite's definition. The catalogue owns running it and its provenance.
- **BB-17. Results that must stay internal.** GraphDB Free results may never be published. The catalogue needs a
  per-vendor flag that keeps such results out of every export.
- **BB-18. Containers with limits.** Each step starts its containers with `--memory`/`--cpus` that match the job
  request (fleet rule since 21 Oct). DMW's suites already follow it.
- **BB-19. Repo gates as a fleet job (wish).** DMW's full gate runs for 20 to 50 minutes on the shared PC, with a
  disposable MongoDB and QLever. A job kind "gate repo R at commit C" would move that load off the PC that runs T3.

## BB-20 to BB-23: NRESE contract

- **BB-20. DMW binds to contract IDs, not crate names.** These are:
  - `draft-check/2`;
  - the repository API with its commit gate;
  - SC-1..40 from requirements-source-control.md.

  The planned rename then changes nothing in DMW beyond configuration.
- **BB-21. A compatibility window for the rename.** Old environment variables and endpoints keep working until DMW
  has moved over. The rename note names the DMW pin that must move.
- **BB-22. Performance budgets come from DMW's use.** Interactive checks run in a curator's review step. DMW states
  those budgets in its contract tests, and NRESE's catalogue runs them as a DMW suite (BB-16).
- **BB-23. Results are comparable.** For the same input, DMW embedded and NRESE give the same consistency answer. The
  A/B suite is the shared proof.

## What DMW moves or changes on its side

| Today | Problem | Move to |
|---|---|---|
| `.local/relay2/safe-commit.sh` | the generic lock-commit tool for multi-agent checkouts sits in one project's scratch folder | the Harness agent tooling, as one tool every repo can use (proposal to its owner) |
| `.local/relay2/gate4.sh` | DMW's gate lives outside the repo | `just gate` in v2, tracked |
| `.local/relay2/rules-2026-10-21.md` | a copy of AGENTS.md rules, plus a few of its own | entries in the DMW repo layer (BB-3); the file is retired |
| `.local/lr/STATE.md`, `.local/lx/STATE.md` | lane status in scratch files | Lords Command `status` entries at the repo layer |
| `memory/shared-checkout-commits.md` and similar | memory repeats AGENTS.md | retired once BB-6 promotion runs |
| `server/src/dmw/kernel/config.py` (995 lines), `content/__init__.py` (906) and 15 more files over 500 lines; `server/tests/content` (65 files), `content/services` (39) | over DMW's own size limits | the restructuring step below |

**Order on DMW's side:**
1. **Finish the MVP 3 work in flight.** The in-flight changes are lane R's write-back and lane X's committed
   results.
2. **Write a read-only DMW code-structure report.** It applies the same method as OWL-RS's code-structure report,
   so both repos are judged by one standard.
3. **Fill in DMW's manifest** once the schema exists (BB-10..15). Then restructure step by step, each move gated. No
   moves happen while lanes hold files in the shared checkout.
4. **Move DMW's rules, memory and status into Lords Command** once its sync is live for repos (BB-1..9).
