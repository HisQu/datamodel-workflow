# Refactor execution review: WP12-15 and architecture alignment

2026-09-24, branch `refactor/datamodel-workflow`, coherent draft PR183.
This records engineering evidence, not historical acceptance or production cutover.

## Delivered slice

- **WP12:** reviewed draft preparation, shared CQ/SHACL checking, exact-source review
  acknowledgement and recoverable Git commit/ref/tag publication. Imported bytes stay
  protected. The existing checker CLI handles candidate and final-release bundles.
- **WP13:** durable annotation batches on the existing queue; compact status,
  publication review and continuation controls in the maintained inbox.
- **WP14:** one bounded carry-forward projection for preparation, preview, context
  snapshots and new-thread continuation. The full original conversation stays available.
- **WP15:** duplicate HTTP cache/dependency removal; alternate legacy publishing
  disabled when the new snapshot/publication contract is configured. Active legacy
  engines remain until their named callers are migrated.
- **Planning:** retrospective refactoring assigned in
  [ArchitectureAlignment](../ArchitectureAlignment.md), existing WPs corrected,
  and WP26-29 specify corpus revisions, imports, mapping and user-composed pipelines.
  A bounded WP26 correction slice is now implemented; imports, mapping and
  user-composed pipelines remain open.
- **WP16 source-read slice:** selected records, linked sources and accepted
  examples now use one batched corpus boundary. The duplicate RG reader is
  removed. WP26 adds a managed RG baseline, persistent correction history and a
  configured versioned non-RG store. Full import/onboarding and second-domain
  acceptance remain open; see [WP26](../Workpackage26.md#current-implementation-boundary).

## Oversight and regressions caught

Three GPT-6 Sol agents owned publication, batch/UI, and continuation respectively.
The orchestrator integrated shared settings/app/worker boundaries and reviewed
recovery, payload size, import ownership and delayed responses. Review led to:

- deterministic RDF/Git inputs and retryable publication without copying imported
  modules into the target repository;
- removal of a circular requirement for a CQ file to contain its own release commit
  hash; pinned manifests prove the released bytes, optional CQ origins remain history;
- a strict candidate-to-final-release round trip, including combined shape identity
  and CLI parity;
- acceptance retry handling when an identical concurrent call finishes first;
- bounded continuation data that excludes large historical prepared payloads;
- projected batch polling instead of loading full frozen inputs on every refresh,
  visible-tab polling only, and rejection of stale branch/revision responses;
- explicit expected-answer and shape review, without asking users to type technical
  review revision IDs or adopting a generator's answer as its own oracle.

The follow-up contract audit assigned separate Sol agents to SHACL, source reads
and batch recovery, with cross-review before integration. It caught:

- pySHACL importing ontology-side individual facts even with inference disabled,
  allowing missing data to pass. The checker now admits only instance data plus
  named-class hierarchy links, keeps subclass constraints active and explicitly
  rejects unsupported required entailment/advanced features. Checker version 4
  changes report identity so older results cannot authorize the changed check;
- source-free intent and selected-source ordering regressions in an early adapter
  patch; these were rejected and corrected before acceptance;
- partial batch retries losing their request identity, links to unscheduled jobs,
  competing reconcilers recording stale errors, and a stale finalizer overwriting
  recovery. Tests reproduce the races with real disposable Mongo; retries reuse
  frozen inputs and existing identity checks. Independent tests share one fixture;
- an old "no ingestion" plan statement and ambiguous acceptance order. The revised
  packages distinguish raw source activation from semantic integration: candidate
  data passes prospective-dataset SHACL checks before acceptance, and a changed
  destination forces rechecking before writes. That full dataset/write gate remains
  future WP20-22/28 work; the existing record/example checker is not its completion.

## Verification

| Check | Result |
|---|---|
| Full offline backend suite | 726 passed |
| Disposable Mongo integration suite | 73 passed |
| Full frontend suite | 114 passed across 34 suites |
| Configured Python CI Ruff, strict mypy and compile checks | Passed |
| TypeScript 5.9.3 and frontend production build (`CI=true`) | Passed |
| Actual local HTTP CQ/SHACL checks after API/worker restart | Seven cases passed |
| Actual local HTTP source-free intent, link/reload/unlink/relink | Passed |
| Actual browser against local persistence | Passed at 1440, 986 and 375 px |

The combined suites include the WP16/26 correction slice. Its local browser
correction, original comparison, reload and explicit thread refresh passed at
all three widths without overflow or JavaScript errors. Initial source-read
failure is visible even with the panel closed. The repeatable
[corpus API check](../../scripts/verify_corpus_local.py) passed with exact
CRLF/original text, idempotent save, pinned thread evidence, refresh and history.
No model call was made. Independent review also caught broad edits normalizing
mixed line endings, late responses crossing document switches, and thread audit
reads bypassing the new corpus policy. The editor fails closed on ambiguous
mixed-line-ending replacements; one shared guard now protects thread/batch HTTP
routes. See [WP26's policy limits](../Workpackage26.md#current-implementation-boundary)
for queued work and retained legacy routes. These checks do not establish historian
approval or production cutover.

Browser checks cover saved replies, context preview, compaction, new-thread
continuation, reload, previous-conversation navigation and layout without overflow
or page errors. The demonstration is explicitly synthetic. No paid generation,
remote ontology mutation or production cutover was performed.

The frontend maintainability scripts completed but report existing oversized
legacy components and six repeated UI patterns; that is not a clean bill of
health for the whole old UI. New corpus and editor production modules remain below 500 lines each.
The existing repository module reaches 507 lines and remains cohesive. The known
Starlette/httpx test-client deprecation warning remains. Remote Python CI still
needs access to private dependency repositories; these results are local evidence.

## Before/after footprint

Baseline: `ddfd37c657984ac625ed54d28e5f995d69ca5bc6`.
Count tracked `.py`, `.ts`, `.tsx`, `.css` files under each named directory at that
commit; compare the same extensions in tracked plus new non-ignored working files.
Lines include comments/blanks; frontend counts include colocated tests. Lockfile
packages count distinct names, not platform wheel entries.

| Area | Files before / after | Lines before / after |
|---|---|---|
| `src` | 126 / 142 | 25,396 / 28,254 |
| `frontend/src` | 186 / 204 | 25,622 / 27,464 |
| `tests` | 86 / 95 | 16,198 / 18,690 |

Direct runtime dependencies: **24 to 23**. Locked package names: **239 to 236**;
`requests-cache`, `cattrs` and `url-normalize` are removed. This slice adds behavior
and tests, so total source size grows. Full old-engine removal remains a separate,
caller-verified operation; line reduction is not substituted for correctness.

## Remaining gates

1. Activate Daniel's selected Core using verified module/import/artifact inputs.
2. Review real CQ answers, shape requirements and interpretations with the ontology
   owner and Johannes; synthetic examples do not establish domain quality.
3. Rehearse GitHub publication/recovery in a disposable staging repository, deploy
   the same checker CLI in ontology PR checks, and prove release consumers.
4. Migrate remaining legacy UI/CLI callers and rehearse work-preserving rollback
   before deleting their engines or switching production.
5. Provider-native session reuse awaits functioning GTA adapter support. Personal
   keys/local subscription runners remain WP17-19. Extraction release is WP20/21.

The WP16/26 source identity/access contract and bounded correction flow now exist.
Next finish the remaining representation/import work and agree WP29 pipeline
contracts. WP27 upload and
the first read-only API/database connector are equally urgent consumers of one
import/revision service. WP28 mapping uses the same pipeline and review machinery.

[Local review steps](../archive/RefactorLocalAcceptance-2026-09-30.md) /
[Cleanup inventory](Implementation.md) /
[Architecture ownership](../ArchitectureAlignment.md)
