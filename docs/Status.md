# Refactor status

[WorkOrder](WorkOrder.md) owns the phase order; [Contracts](Contracts.md) and the [plan](refactor_plan.md) define the target. Every criterion below is one of: **ready for independent re-check**, **waiting** for a named person or input, or **Later** ([WorkOrder §10](WorkOrder.md#10-later-ideas-kept-not-part-of-the-core)). "Johannes" here includes his real-model test in Phase 5.

## Where the core stands

- **Frontend design foundation and backend MVP: ready for independent re-check.**
  The binding `docs/design/` brief is merged. Neutral document reads expose exact
  source versions and accepted results by type; node progress and graph input nodes
  share frozen run references. The inbox has scoped text/recipe/result filters,
  per-user ordering, unread revisions and revisioned workspace preferences. Project
  configuration supplies corpus display words. Human edits submit authored content
  through the registry's existing codecs and checker; the server records identity,
  validation and provenance. Configured/personal starter recipes retain their source.
  Canonical batch routes share existing handlers while old callers remain.
  Exact-link integration passes component tests; full designer journeys J1/J2 still
  need browser proof. This is not a completed frontend MVP or real-model approval.
  Current complete local verification: 2,402 offline tests, 202 disposable-Mongo tests,
  132 Connect tests, 385 existing-frontend tests and 252 new-frontend tests pass.
  Strict types, lint, formatting, architecture/complexity guards, generated API
  checks and builds pass. The sandbox lease test passes locally after replacing a
  scheduler-sensitive burst with paired contention waves. The phase-end cloud run
  on `991d898c` passes Windows, Linux, Mongo and both frontend jobs; the current
  phase-end cloud result is reported in PR #183.
- **Current workspace slice: ready for independent re-check.** Registered
  project branches use exact local Git heads, operation replay and current caller
  permissions. The browser created a fictional branch without switching away from
  main. Patrick's merge controls now preview the exact saved model and populate an
  ordinary checked human edit; duplicated panel/snippet implementations were removed.
  Preparation commands and batch rules have their pure pipeline owner. Exact saved
  results seed the same Pipeline surface, with producing context frozen and current
  grants/policy rechecked. Recorded computed/human results reuse earlier context
  without inventing missing facts. Pins preserve result grants without disclosing
  private producer threads. Plain internal links open the other side; Ctrl/middle
  opens the current side, following the specific thread-bar rule in UX Foundation
  §8.5. There is no second form, runner or artifact store. Complete J1/J2 browser
  journeys remain open: T3 snapshots fail even on a fresh blank tab despite access
  being enabled. Component and HTTP/worker tests do not replace browser evidence.
- **Workspace and ownership follow-up: ready for independent re-check.**
  The datamodel capability now groups snapshots, source reads, views, validation,
  design, merge and publication. Pure publication construction belongs to pipeline;
  merge debug writes and local validation file reads belong to runtime. Eight import
  contracts enforce this order without sibling cycles. Exact document/result/run
  links and pins retain their recorded identities; late preparation callbacks cannot
  replace a newly selected pane. One canonical pipeline surface prepares runs.
  The existing demo launcher serves the new workspace using Node 24.
  The canonical model review reads frozen files, patches and receipt-backed accepted
  comparisons. The fictional normal API/worker journey now passes model acceptance,
  real local Git publication, two recorded owner-reviewed pilots, release approval,
  released single and mixed-batch extraction, and Send to design. It verifies exact
  provenance and unchanged earlier records. Candidate and release bindings share
  one authority path; an unapproved candidate cannot authorize dataset acceptance.
  The new workspace exposes publication, pilot selection, explicit release approval
  and released batches. J1/J2 browser proof remains open, including exact class links,
  corrective reruns, retained review state and advancing through the complete queue.
  Legacy aliases remain while the existing harness still calls them.
- **Recorded workspace follow-up: ready for independent re-check.** Explicit
  guideline class bindings resolve only against the frozen declared classes; no
  label-based guessing supplies a link. Candidate panes and inline model review
  share one exact-reference query and Patrick's viewer. Private ontology pins
  retain their producer references. Tab changes, opening the other pane and pinning
  preserve unsubmitted forms; following views reset on a thread change. Publication
  labels use instance-local DOM identities while scientific question IDs stay exact.
  Needs-you paging filters before pagination and advances only during that session.
  Batch continuation retains its original recipe, intent and context through normal
  created/prepared events. Run preview preserves typed validation evidence, and
  unknown GTA tool capabilities remain unknown rather than causing a catalogue 500.
  The fictional HTTP journey also completes its Send-to-design child. A separate
  checked human repair records a new result and Person provenance without changing
  the original failed result or making another model call. These are software
  fixtures; arbitrary human edits do not acquire a fixture oracle or scientific approval.
- **Fictional source ports: ready for independent re-check.** Real local Git objects,
  atomic reference updates and the existing snapshot cache replace synthetic commit
  hashes and the fake snapshot reader. Personal recipe writes and publication use the
  production ports without contacting GitHub. Completed restarts preserve history;
  interrupted bootstrap resumes only when the existing head is the exact seed commit.
  Explicit primary/supporting source choices are authorized, frozen and carried through
  continuation. Zero requested examples do not touch the index or example database.
  These fixtures prove software wiring, not historian approval or real-model quality.
- **One pipeline (M1-M3).** Recipes share preparation, execution, checkpoints, human steps, acceptance and symbolic provenance. Scripted tests cover NER & OPA on one document and a batch of three, review/resume without repeating calls, and released extraction. The old workflow-family middle is deleted.
- **Designer baseline.** The isolated fictional demo, activated login and seven API/worker states are ready for independent re-check. GTA is pinned to `c7667e1`; its factory owns API transport and shared limiting, with DMW metering/access wrappers.
- **Maintainability remains open.** Johannes reauthorized Part C continuation. The broader size, root-module and under-9,000 runtime targets remain unmet; current measurements and per-commit deletions are in the PR. Shared strict JSON decoding and immutable-byte reads replace duplicate implementations; no coverage was cut to manufacture savings.
- **Provenance integration.** The review agent's branch is merged with `--no-ff`. Recorded DMW/model/Connect identities, activity-specific delegation and assertion evidence are ready for independent re-check. Replacement receipts name the exact earlier acceptance without changing it. Accepted exports preserve both the producing workflow and later acceptance when a result is reused across threads; evidence parsing uses the existing sandbox with frozen limits.
- **Contract re-check.** Opaque provider state is excluded from provenance; manual AI steps need no provider; shared-result reads recheck ancestor source permissions; capture retries return the original revision; interrupted stages retain received responses. Production accepted annotations retain the consumed guideline revision, and missing-vector example selection preserves document-specific warnings. These fixes await independent re-check. Actual-attempt call caps and a real expired-session signal remain upstream GTA work (WorkOrder §9).
- **Editor/store contracts.** Typed graph reads reuse the recipe resolver. Layout has independent owner/project CAS revisions. Exact result history/lineage use recorded authorities and current source access. Store declarations and complete, identity-bound mock replies use the shared checker/comparator; no store or reasoner was added.
- **Optional store-check wiring: ready for independent re-check.** `project.store_check` selects one runtime adapter per worker execution for model, extraction and both ABox verification paths, including ontology-design checks and edited results. No setting keeps the offline checker. NRESE implements `dmw-store-check/1` at `/api/v1/draft-check` on OWL-RS `feature/dmw-draft-check`; its compiled/well-formed flag is distinct from the bounded local SHACL-SHACL check. Tokens are resolved by environment name only. Shared results, checkpoints and recorded provenance retain rich `DatasetCheckReport` evidence, including store identity. Native conditional export promotion has an identity-bound, expected-revision/replay contract tested with mocks; the real-store adapter and execution evidence remain pending.
- **Collaboration/Connect contracts.** CQ capture is disabled by default and requires explicit project-shared visibility; captured ratings/examples confer no approval. Separate disabled-by-default grants share exact recorded results within a project, preserve producer identity and deny private history. Revocation rechecks before each call and retains completed checkpoints. Pairing-code exchange creates a pending device; owner confirmation is required before connection or dispatch. These backend contracts await independent re-check. Connect guidance reports observations and recovery actions; native UI, signing and actual download/restart evidence remain waiting.
- **Verification.** Full local gates pass for the current workspace slice; phase-end cloud results and measurements are in [PR #183](https://github.com/HisQu/datamodel-workflow/pull/183). Sandbox operation/error assertions use the existing warm-pool fixture; separate startup/recycling tests retain cold-start coverage and production deadlines are unchanged. Recorded comparison, frozen lookup tools, versioned examples/prompt selections, neutral document IDs and acceptance/release checks remain ready for independent re-check. Real-model/domain quality, real stores/accounts and delivered frontend are not shown by software fixtures.
- **October 3 criterion follow-up: ready for independent re-check.** CQ/plan revision
  diffs retain exact prior/current references, question changes and recorded reasons;
  draft/catalogue views expose identity and review status. Targeted software tests
  cover persistence interruptions,
  moved-tag cache identity, stale reviews, mapping reuse and CLI/worker agreement.
  Project settings now have a validated save API and administrator-managed task roles.
  One revisioned aggregate supplies current policy; every new preparation pins exact
  configuration bytes, including the installed revision-0 baseline, and sensitive
  work rechecks current permissions. Continuation carries selected results, reports
  and decisions after source access checks; batches bind selected inputs per document.
  The shared `decide` step records multi-source CQ consolidation and exact lineage.
  Retained direct saved-result mutation endpoints return HTTP 409 with
  `result.recorded_action_required`; recorded pipeline human actions replace them.
  Release preparation, pilot approval and acceptance check frozen recipes and policies.
  The existing API generator's `--inventory` prints mounted owners, concrete
  frontend/tool/Connect requests and named test/schema references, with explicit
  dynamic and coverage gaps; static references do not certify behavior or retire aliases.
  This backend slice is ready for independent re-check; external and evidence gaps
  remain. The settings/user-management panel remains frontend design work (Contracts §8).
  Expired-session replay works through the injected provider
  port; real-provider expiry detection waits for GTA's typed signal (WorkOrder §9).

## Deliveries

| Delivery | State |
|---|---|
| D1: generate, correct, review | Ready for independent re-check; waiting for Johannes's real-model and historian review |
| D2: compose, reuse | Ready for independent re-check: one registry, context providers, prepared run, loop and result reuse |
| D3: import, correct sources | Ready for independent re-check; full paged scan is covered by existing fixtures; input is a document corpus, as confirmed by Johannes |
| D4: release, batch, export | Ready for independent re-check; waiting for a reviewed Core release, real stores and the FCO mapping (Lotta) |
| D5: personal connections | Ready for independent re-check; signed installers and macOS are Later (WP19) |
| D6: generalise, remove replaced stacks | Single-pipeline deletion and neutral identity contracts are ready for independent re-check (WP23) |
| D7: pipeline notebook | Waiting for Johannes and Patrick's design; the retained recipe editor also needs schema-3 `steps` contracts instead of schema-2 `stages` (WorkOrder §9) |

## Workpackages

| WP | Ready for independent re-check | Waiting (who) | Later |
|---|---|---|---|
| [1](Workpackage1.md) | AC1; AC2 mounted-route inventory with named consumer/test scan gaps | AC2 gap review and which harness aliases survive (Johannes, Patrick); AC3 gold expectations (Johannes) | |
| [2](Workpackage2.md) | AC1–AC6 | | |
| [3](Workpackage3.md) | AC1–AC3; AC4 with mocks | AC4 live-provider evidence (Johannes) | |
| [4](Workpackage4.md) | AC1–AC5 | | |
| [5](Workpackage5.md) | AC1–AC4 | | |
| [6](Workpackage6.md) | AC1–AC4 | | |
| [7](Workpackage7.md) | AC1–AC3 | AC4 cutoff approval after the benchmark (Johannes) | |
| [8](Workpackage8.md) | AC1–AC4 | | |
| [9](Workpackage9.md) | AC1–AC3, AC5 | AC4 frontend transitions (Johannes, Patrick) | |
| [9a](Workpackage9a.md) | Backend event/status projections, scoped filters and history cursors, replay-safe notes/links and worker fairness | Inbox and history walkthrough (Johannes, Patrick) | |
| [10](Workpackage10.md) | AC1–AC5, AC7, AC8; AC6 without ROBOT | | AC6 ROBOT part (WP25) |
| [11](Workpackage11.md) | AC1–AC4, AC6–AC8 | AC5 held-out comparison (Johannes); AC9 in the real interface (Johannes, Patrick) | |
| [12](Workpackage12.md) | AC1–AC6 | A real reviewed publication (Johannes) | |
| [13](Workpackage13.md) | | AC1–AC6 delivered frontend (Johannes, Patrick) | |
| [14](Workpackage14.md) | AC1–AC2; AC3 bounded replay and provider/connection/stage isolation through the provider port; continuation retains selected exact results, reports and decisions after source access checks, without approval | AC3 real-provider expiry signal (GTA); AC4 measured session savings (Johannes) | |
| [15](Workpackage15.md) | AC1, AC2, AC4 | AC3 staging approval (Johannes, historians); AC5 rollback rehearsal (Johannes, Phase 5); AC6 interface scenario (Johannes, Patrick) | |
| [16](Workpackage16.md) | AC2 validated configuration saves and exact preparation pinning, including baseline revision 0; AC3–AC4; AC5 backend roles, permission enforcement and audit history; AC1 with a non-RG fixture project | AC1 a real second project (Johannes); settings/user-management panel (Johannes, Patrick) | |
| [17](Workpackage17.md) | AC1–AC4 | AC5 key rotation and backup review (Johannes) | |
| [18](Workpackage18.md) | AC1–AC5 | Native profile and disconnect review (Johannes) | |
| [19](Workpackage19.md) | AC4-AC6 backend guidance/reconnect parts; pending-device owner confirmation | AC3 native frontend; real setup/recovery and signing evidence (Johannes, Patrick) | Signed channel and actual download/restart verification |
| [20](Workpackage20.md) | AC1–AC5 | Release policy (Johannes); FCO mapping before any public export (Lotta) | |
| [21](Workpackage21.md) | AC1, AC3–AC6, AC8; AC7 mechanics (send an exact result back to a design thread, source unchanged) | AC2 semantic threshold; AC7 historian revision under the rubric (Johannes) | |
| [22](Workpackage22.md) | AC1–AC4, AC6; native conditional promotion contract with mocks | AC5, AC7 evidence on real Fuseki/QLever stores and a native promotion adapter (Johannes/store owner) | |
| [23](Workpackage23.md) | AC1–AC4: neutral recipe parity, retry-safe source capture and shared preparation | | |
| [24](Workpackage24.md) | AC2-AC3 with scoped fixture store | AC1 real second project/store; AC4 identity-provider deployment (Johannes) | |
| [25](Workpackage25.md) | Backend-agnostic capability/mock-reply contract and optional HTTP adapter at the shared checker | Reviewed pilot expectations and real-store execution (Johannes) | ROBOT/ODK pilot and remaining AC1-AC6 release evidence |
| [26](Workpackage26.md) | AC1–AC4, AC7; AC5 Unicode/segments/offsets | AC6 browser correction flow (Johannes, Patrick) | AC5 source-pinned search-index re-check |
| [27](Workpackage27.md) | AC1–AC4, AC6; AC5 encoding, duplicates, limits and unavailable-source fixtures; full paged scan/replay/activation uses existing code | AC7 a real read-only connector (Johannes) | AC5 expired-credential/rate-limit evidence |
| [28](Workpackage28.md) | AC1–AC5 (cleaning runs as `map` steps) | AC6 comparison in the real interface (Johannes, Patrick) | |
| [29](Workpackage29.md) | AC3, AC6, AC8–AC12 | AC1, AC5, AC7 interface (Johannes, Patrick); AC4 real NER/OPA run (Johannes); AC13 historian walkthrough (Johannes) | AC2 graph authoring (WP30) |
| [30](Workpackage30.md) | Typed graph/port reads, no-run recipe validation, separate layout CAS, exact result lineage/history; AC3 frozen example/ontology selections | Interface design and graph interaction criteria (Johannes, Patrick) | |
| [31](Workpackage31.md) | AC1-AC2 backend multi-input consolidation and lineage; AC3; AC4 switched project-shared capture and revocable same-project recorded-result grants | AC1-AC2 HYP-001 domain review; real CQ-Manager installation/project binding (Johannes) | |

## What others supply

- **Johannes:** domain expectations and strictness, the real-model test, read-only corpus access, signing identity and licence, deployment decisions, and review of the WP26–31 criteria.
- **Johannes and Patrick:** the frontend design.
- **Lotta:** the FCO mapping.

Production TLS and firewall, login throttling and the upstream branch review stay separate (Phase 5). The authorized GTA KISSKI run was used once (one pass, two xfails); no further model calls were made. Broader real-model evaluation remains Johannes's.

Designer demo: ready for independent re-check. `python scripts/local_demo.py start`
reuses the local launcher with fictional file-imported documents and scripted seeds.
UI: `http://127.0.0.1:3013`; fake login: `demo` / `fictional-demo-password`.
Whole-app HTTP tests cover annotation acceptance, recording/provenance and NER & OPA
pausing at review; all seven designer states are seeded through the normal API/worker.
