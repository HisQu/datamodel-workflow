# Refactor status

[WorkOrder](WorkOrder.md) owns the phase order; [Contracts](Contracts.md) and the [plan](refactor_plan.md) define the target. Every criterion below is one of: **ready for independent re-check**, **waiting** for a named person or input, or **Later** ([WorkOrder §10](WorkOrder.md#10-later-ideas-kept-not-part-of-the-core)). "Johannes" here includes his real-model test in Phase 5.

## Where the core stands

- **One pipeline (M1–M3).** The implementation is ready for independent re-check against the recipe, run, batch, human-step and deletion criteria.
- **Size and boundaries.** Backend statements are 23,095 versus 29,271 before the core rewrite. Package cycles and upward layer imports are both zero, with empty baselines. Capabilities and steps use explicit ports; concrete implementations live in runtime. All retained routes now reach source, storage and provider I/O through composition services. The 12 permanent adapter bindings belong only to the six allowed entry points: app, worker, API client, authentication, CLI and request logging. Five unused ontology endpoints, the unused annotation-tags endpoint and their obsolete schemas/examples were deleted; active frontend and local-script callers were retained. The test-only corpus example-eligibility helper was deleted; the active shared example selector remains the authority.
- **Review corrections.** Stage call limits, complete recorded exchanges, recipe automation, generic saved-result selection, usable compaction and current annotation acceptance are ready for independent re-check. Local verification passes: 1,560 offline tests (three opt-in live skips), 150 disposable Mongo tests (four real-store skips), and strict types, lint, format, complexity and API checks. Frontend lint, types and 384 tests also pass; only its generated API contract changed.
- **Recorded comparison.** Owner-scoped recording reads and the offline paired comparison are ready for independent re-check. Resume, result reuse and comparison share one history verifier. Provider replay state is excluded from the public response and schema. Exact source revisions are paired; unknown usage and uncheckpointed outcomes remain unknown. WP11's held-out quality comparison still waits for Johannes.
- **Frozen lookup tools.** Ontology axioms and guideline lookup are ready for independent re-check on the existing tool path. Bounded canonical subsets preserve OWL blank-node structures; consumed guideline text and source receipts identify one revision. Missing released guideline text stays unavailable. Checkpoints retain tool exchanges and usage, and resume does not repeat calls.
- **Versioned prompt selections.** Named example slots reuse the accepted-result selector, with exact ontology and consumed-guideline revisions, similarity ranking and caller-defined counts. Equivalent selectors rank once; rules, source/result identities, scores and rendered bytes are frozen. Ontology template references reuse the same bounded module/term selector. Recipes without these optional selections retain their identity.
- **Neutral identity contracts.** The installed annotation, NER & OPA and released-extraction recipes retain exact references for RG and nonnumeric corpus IDs. Interrupted source capture retries without duplicates or changes to originals and accepted CQ bytes. Branch checks now belong to shared preparation; duplicated route/error remapping is deleted. One HTTP JSON boundary accepts advertised arrays without relaxing strict domain models, and generated request/response schemas are unchanged.
- **External owners.** Contracts §8a assigns provider transport to GTA and store execution to a capability-based external triplestore. The NRESE checkout was audited read-only, but its integration is not a prerequisite. The backend-agnostic API requirements and mock-reply testing direction are recorded in WorkOrder §9. No new DMW store/reasoner was added. Failed/unavailable CQ execution and comparison now block current and accepted-example reports consistently; deliberate skipped checks remain nonblocking. GTA `4236dbf` supplies API services and transport policy; DMW uses the factory without overrides, keeps per-attempt metering/access checks and its run-deadline backstop, and leaves local Connect unchanged. Actual sampling checkpoint capture remains a follow-up. The review agent’s annotation-ID feedback and opt-in live tests were integrated; a Windows socket-guard correction is covered offline. The single authorized KISSKI session passed annotation and a two-document batch; NER & OPA was rejected with `candidate.term_not_owned` after corrections, with no reported timeout or JSON failure.
- **Re-check evidence.** Criteria the re-check found without a direct test now have one: pilot registration and release approval, including replay, conflicts and a rejected pilot (WP20 AC5, WP21 AC6); revoked source access stops the next provider call before anything is metered (WP29 AC9); polling and the events feed report the same finished result without starting a run (WP9 AC5); and the example index loads once per path and revision (WP6 AC1).
- **Proof.** Scripted-provider tests run NER & OPA on one document and as a batch of three through the same code. The run pauses at review, resumes without repeating a model call, and ends in an accepted result with provenance. Integration tests against a disposable MongoDB cover acceptance, batch enqueue, claims, recovery, continuation and released extraction through to the export loader.
- **Not yet shown.** Real-model quality, the real frontend, real stores and accounts. These wait for the people named below.

## Deliveries

| Delivery | State |
|---|---|
| D1: generate, correct, review | Ready for independent re-check; waiting for Johannes's real-model and historian review |
| D2: compose, reuse | Ready for independent re-check: one registry, context providers, prepared run, loop and result reuse |
| D3: import, correct sources | Ready for independent re-check; full paged scan is covered by existing fixtures; input is a document corpus, as confirmed by Johannes |
| D4: release, batch, export | Ready for independent re-check; waiting for a reviewed Core release, real stores and the FCO mapping (Lotta) |
| D5: personal connections | Ready for independent re-check; signed installers and macOS are Later (WP19) |
| D6: generalise, remove replaced stacks | Single-pipeline deletion and neutral identity contracts are ready for independent re-check (WP23) |
| D7: pipeline notebook | The thread, pipeline and import screens are a test harness; waiting for Johannes and Patrick's design |

## Workpackages

| WP | Ready for independent re-check | Waiting (who) | Later |
|---|---|---|---|
| [1](Workpackage1.md) | AC1 | AC2 which harness aliases survive (Johannes, Patrick); AC3 gold expectations (Johannes) | |
| [2](Workpackage2.md) | AC1–AC6 | | |
| [3](Workpackage3.md) | AC1–AC3; AC4 with mocks | AC4 live-provider evidence (Johannes) | |
| [4](Workpackage4.md) | AC1–AC5 | | |
| [5](Workpackage5.md) | AC1–AC4 | | |
| [6](Workpackage6.md) | AC1–AC4 | | |
| [7](Workpackage7.md) | AC1–AC3 | AC4 cutoff approval after the benchmark (Johannes) | |
| [8](Workpackage8.md) | AC1–AC4 | | |
| [9](Workpackage9.md) | AC1–AC3, AC5 | AC4 frontend transitions (Johannes, Patrick) | |
| [9a](Workpackage9a.md) | | Inbox and history walkthrough (Johannes, Patrick) | |
| [10](Workpackage10.md) | AC1–AC5, AC7, AC8; AC6 without ROBOT | | AC6 ROBOT part (WP25) |
| [11](Workpackage11.md) | AC1–AC4, AC6–AC8 | AC5 held-out comparison (Johannes); AC9 in the real interface (Johannes, Patrick) | |
| [12](Workpackage12.md) | AC1–AC6 | A real reviewed publication (Johannes) | |
| [13](Workpackage13.md) | | AC1–AC6 delivered frontend (Johannes, Patrick) | |
| [14](Workpackage14.md) | AC1–AC3: continuation carries compacted latest human instructions and explicitly selected `ArtifactRef`s; approval is not carried automatically | AC4 measured session savings (Johannes) | |
| [15](Workpackage15.md) | AC1, AC2, AC4 | AC3 staging approval (Johannes, historians); AC5 rollback rehearsal (Johannes, Phase 5); AC6 interface scenario (Johannes, Patrick) | |
| [16](Workpackage16.md) | AC2–AC4; AC1 with a non-RG fixture project | AC1 a real second project (Johannes) | |
| [17](Workpackage17.md) | AC1–AC4 | AC5 key rotation and backup review (Johannes) | |
| [18](Workpackage18.md) | AC1–AC5 | Native profile and disconnect review (Johannes) | |
| [19](Workpackage19.md) | | | AC1–AC6 |
| [20](Workpackage20.md) | AC1–AC5 | Release policy (Johannes); FCO mapping before any public export (Lotta) | |
| [21](Workpackage21.md) | AC1, AC3–AC6, AC8; AC7 mechanics (send an exact result back to a design thread, source unchanged) | AC2 semantic threshold; AC7 historian revision under the rubric (Johannes) | |
| [22](Workpackage22.md) | AC1–AC4, AC6 | AC5, AC7 evidence on real Fuseki/QLever stores (Johannes) | |
| [23](Workpackage23.md) | AC1–AC4: neutral recipe parity, retry-safe source capture and shared preparation | | |
| [24](Workpackage24.md) | | | AC1–AC4 |
| [25](Workpackage25.md) | | Reviewed pilot expectations (Johannes) | AC1–AC6 capability API/mock-reply checks and pilot; real-store integration later |
| [26](Workpackage26.md) | AC1–AC4, AC7; AC5 Unicode/segments/offsets | AC6 browser correction flow (Johannes, Patrick) | AC5 source-pinned search-index re-check |
| [27](Workpackage27.md) | AC1–AC4, AC6; AC5 encoding, duplicates, limits and unavailable-source fixtures; full paged scan/replay/activation uses existing code | AC7 a real read-only connector (Johannes) | AC5 expired-credential/rate-limit evidence |
| [28](Workpackage28.md) | AC1–AC5 (cleaning runs as `map` steps) | AC6 comparison in the real interface (Johannes, Patrick) | |
| [29](Workpackage29.md) | AC3, AC6, AC8–AC12 | AC1, AC5, AC7 interface (Johannes, Patrick); AC4 real NER/OPA run (Johannes); AC13 historian walkthrough (Johannes) | AC2 graph authoring (WP30) |
| [30](Workpackage30.md) | AC3 backend freezing of example rules, revisions and ontology references | Interface design (Johannes, Patrick) | Remaining graph/editor criteria |
| [31](Workpackage31.md) | AC3 | AC1, AC2 HYP-001 review with the `decide` step (Johannes) | AC4 CQ-Manager capture, cross-owner sharing |

## What others supply

- **Johannes:** domain expectations and strictness, the real-model test, read-only corpus access, signing identity and licence, deployment decisions, and review of the WP26–31 criteria.
- **Johannes and Patrick:** the frontend design.
- **Lotta:** the FCO mapping.

Production TLS and firewall, login throttling and the upstream branch review stay separate (Phase 5). The GTA continuation authorizes one KISSKI live-tier run; broader real-model evaluation remains Johannes's.

Designer demo: ready for independent re-check. `python scripts/local_demo.py start`
reuses the local launcher with fictional file-imported documents and scripted seeds.
UI: `http://127.0.0.1:3013`; fake login: `demo` / `fictional-demo-password`.
Whole-app HTTP tests cover annotation acceptance, recording/provenance and NER & OPA
pausing at review; all seven designer states are seeded through the normal API/worker.
