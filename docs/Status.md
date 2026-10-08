# Refactor status

[WorkOrder](WorkOrder.md) owns the phase order; [Contracts](Contracts.md) and the [plan](refactor_plan.md) define the target. Every criterion below is one of: **ready for independent re-check**, **waiting** for a named person or input, or **Later** ([WorkOrder §10](WorkOrder.md#10-later-ideas-kept-not-part-of-the-core)). "Johannes" here includes his real-model test in Phase 5.

## Where the core stands

- **One pipeline: ready for independent re-check.** One registry, preparation,
  runner and batch service handle annotation, modelling, extraction and mapping.
  Human review/edit/decision/acceptance are recorded steps. Completed calls are
  retained on resume; the old workflow-family middle is deleted.
- **Evidence and reuse: ready for independent re-check.** Exact document revisions,
  ontology/import closures, recipes, prompts and project settings are frozen.
  Any compatible saved result can seed the same Pipeline surface. Producing context
  stays recorded; current grants, source access and stricter policy are rechecked.
  Shared ancestry is resolved once per check, not cached across revocation checks.
  Reuse is never approval, and granted results do not reveal private producer threads.
- **Corpus: ready for independent re-check.** File import, reviewed missing-record
  decisions, corrections, derivations and paged source scans retain original evidence.
  Decision identities/counters and stale-evidence comparisons have one pure corpus
  owner; runtime supplies fenced observations/timestamps and transactional writes.
  Real read-only source-account evidence remains Johannes's.
- **Acceptance, release and provenance: ready for independent re-check.** Checked
  human edits, publication, owner-reviewed pilots, release approval and accepted-data
  export remain distinct. Symbolic PROV-O records producing and accepting activities,
  DMW/model/Connect identities and assertions. Software fixtures cover single/mixed
  batches and Send to design. They do not supply historical or scientific approval.
- **Configuration and boundaries: ready for independent re-check.** Project saves
  validate installed ceilings and record atomic settings/membership revisions.
  Current task permissions are enforced separately from frozen run settings.
  Personal encrypted connections, usage reservations, pairing confirmation and
  revocable result grants retain their existing owner boundaries. GTA owns transport;
  store declarations and identity-bound checks are tested with mocks. Real expiry,
  real stores/promotion, signing and Lotta's FCO mapping remain external evidence.
- **Workspace: Patrick baseline integration ready for independent re-check; browser MVP open.**
  Johannes's 2026-10-08 decision replaces the separate shell: one application in
  `frontend/`, with Patrick's top bar, Regest/Split/Ontology views, branch/profile
  controls and ontology/annotation/merge components. Thread history and the right
  inbox, schema-3 Pipeline design/run/batch controls, exact result reuse, symbolic
  provenance download and publication/pilot/release controls use the existing backend.
  The separate UI, duplicate generated client and obsolete family controllers are
  removed. Exact document/result links retain producing revisions; granted payload
  reads do not require private producer-thread access. A separate two-sided shell
  and its link rules are no longer implemented; the current baseline decision wins.
  Project settings/membership editing, project-branch registration management and
  a recorded guideline version/changelog surface remain frontend coverage gaps.
  The current source list pages through neutral documents; its random/previous/next
  controls operate on loaded rows. Bulk raw-document export is not yet exposed.
  Old stored annotation/ontology versions are not projected into the new accepted-
  result view; the agreed new baseline does not silently treat them as accepted.
- **Browser blocker.** T3 reports enabled access, but snapshots fail and its actual
  document is an empty internal error page despite navigation returning the demo URL.
  Complete J1/J2 journeys remain unproven. HTTP/worker and component tests do not
  replace browser or usability evidence.
- **Verification.** The current local gate results and phase-end cloud result are
  recorded in [PR #183](https://github.com/HisQu/datamodel-workflow/pull/183).
  Types, lint/format, complexity, eight import contracts, the single API client and builds
  pass without new exceptions. Evaluation structure is valid but human-reviewed
  expectations and real-model quality remain pending.
- **Maintainability remains open.** Domain ownership is improving, but the runtime
  size/root-module targets and zero technical debt are not achieved. Source measures,
  per-commit additions/deletions and remaining boundaries are reported in the PR.
  Coverage has not been cut to manufacture savings.

## Deliveries

| Delivery | State |
|---|---|
| D1: generate, correct, review | Ready for independent re-check; waiting for Johannes's real-model and historian review |
| D2: compose, reuse | Ready for independent re-check: one registry, context providers, prepared run, loop and result reuse |
| D3: import, correct sources | Ready for independent re-check; full paged scan is covered by existing fixtures; input is a document corpus, as confirmed by Johannes |
| D4: release, batch, export | Ready for independent re-check; waiting for a reviewed Core release, real stores and the FCO mapping (Lotta) |
| D5: personal connections | Ready for independent re-check; signed installers and macOS are Later (WP19) |
| D6: generalise, remove replaced stacks | Single-pipeline deletion and neutral identity contracts are ready for independent re-check (WP23) |
| D7: pipeline notebook | Schema-3 design/run/batch surface is ready for independent re-check in Patrick's frontend; waiting for Johannes and Patrick's browser/design walkthrough |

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

Isolated test-data profile: `python scripts/local_demo.py start` starts the same
`frontend/` application with fictional file-imported documents and scripted seeds.
It is not a second UI. UI: `http://127.0.0.1:3013/app`; fake login: `demo` /
`fictional-demo-password`. No server database or personal records are used.
Whole-app HTTP tests cover annotation acceptance, recording/provenance and NER & OPA
pausing at review; all seven designer states are seeded through the normal API/worker.
