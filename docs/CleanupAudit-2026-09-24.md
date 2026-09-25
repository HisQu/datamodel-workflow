# Refactor reuse and ownership audit

Requested after the unnecessary `DEPENDENCY_READ_TOKEN` requirement was identified.
Review baseline: `2b08bac`; comparison: retained code, `origin/dev`, and the
[architecture ownership map](ArchitectureAlignment.md). Three independent reviews
covered backend execution/validation/publication, corpus/snapshot storage, and
frontend consumers; the orchestrator reviewed their fixes and CI authentication.
This is a focused corrective audit, not a claim that all historical code is clean.

## Findings and corrections

| Finding | Correct owner and change | Regression evidence |
|---|---|---|
| CI introduced a separate permanent-token requirement despite existing GitHub App authentication. Its dependency-install commands were duplicated across jobs. | Both jobs use one [install action](../.github/actions/install-test-dependencies/action.yml) and the existing App credentials. The action derives repository scope from the actual test lock via [test_dependencies.py](../scripts/test_dependencies.py), requests Contents read only, and revokes its temporary token at job end. | [Dependency scope tests](../tests/application/test_dependency_scope.py): deduplication, comments/index packages excluded, wrong owner and empty scope fail closed. Live App access inspection described below. |
| Worker repeated the catalogue's provider-key aliases and endpoint resolution. | [WorkflowExecutor](../src/datamodel_workflow/runtime/generation.py) consumes [installation_credentials](../src/datamodel_workflow/model_catalog.py); GTA retains transport, retries and SDK ownership. | [Worker connection tests](../tests/providers/test_worker_provider_credentials.py): Gemini alias, KISSKI alias/endpoint and missing selected connection. Existing provider/engine tests retained. |
| Publisher repeated candidate-shape union checking already present in the validator, but uniquely supplied a process deadline. Simply deleting it would weaken checking. | The bounded, network-disabled proof moves to [validation/rdf.py](../src/datamodel_workflow/validation/rdf.py), invoked by the [shared checker](../src/datamodel_workflow/validation/checker.py) before candidate graph loading. [Publishing](../src/datamodel_workflow/publishing/core.py) consumes its fresh report. | [Checker tests](../tests/validation/test_validation_checker.py) and [publication tests](../tests/publishing/test_publish_atomicity.py): mismatches and failed/timed-out proofs block; exact candidate bytes and publication acknowledgement remain required. |
| Reviewing an import identical to an existing original left its upstream relationship unrecorded. Future changed pages then conflicted unnecessarily. | [ImportService](../src/datamodel_workflow/corpus/imports/service.py) adopts an unclaimed, unmodified original only during explicit atomic activation. Its current/original evidence references do not change. | [Real Mongo regressions](../tests/corpus/test_corpus_import_service.py): adoption, unchanged repeat, changed follow-up, historical reference preservation, local-correction protection and no source takeover. |
| Partial provider outages were presented as catalogue failures across several screens. Some source/import reads silently hid failures. | [useModelCatalog](../frontend/src/hooks/useModelCatalog.ts) separates failed providers from fatal errors; one [notice](../frontend/src/components/ui/ModelProviderNotice.tsx) serves existing forms. Source panels use existing status/button primitives for retry without discarding edits. | Hook/form tests preserve exact provider/model identity and prevent paid-model fallback. Source-panel tests cover failed reads and successful retry. |

## Existing paths intentionally retained

- The existing [GitHubAppAuth](../src/datamodel_workflow/github_io.py) remains runtime
  authentication authority. CI uses GitHub's maintained App-token action because
  dependencies must be fetched before application imports are possible; it does
  not implement a second JWT/token client.
- The isolated [local launcher](../scripts/local_wp2.py) deliberately exposes an
  existing CLI credential only to read helpers. It does not forward the App's
  write-capable configuration to the local test instance. Replacing this with
  unrestricted App configuration would change the established local test boundary.
- [CorpusRepository](../src/datamodel_workflow/corpus/repository.py) owns source
  revisions; import manifests reference it. RG fallback captures original source
  material through that same service. There is no second imported-text store to remove.
- Snapshot caches own immutable ontology bytes; corpus storage owns document
  revisions. Their sync/async clients and lifecycles serve different consumers.
- Retained NER/OPA routes still serve the original frontend and batch CLI. Their
  removal requires migrating those callers; deleting them now would be a regression.
- Source imports, paginated thread lists, and event streams have different replay
  and cursor contracts. Shared API/auth primitives are reused; a generic fetch or
  job framework would add indirection without removing those differences.

## Verified GitHub App setup gap

The existing local PEM authenticated successfully on 2026-09-24. The installation
belongs to HisQu and selects two repositories. Of the five locked test dependency
repositories, only Ontology-Development is accessible. Missing:

- Embedding
- GTA
- MongoDBAPI
- ontology-merging

An App installation administrator must add these repositories. For Actions, expose
the existing `GITHUB_APP_ID` value as the `APP_ID` repository/organization variable
and its PEM contents as the `APP_PRIVATE_KEY` secret available to this repository.
These are names for the existing credentials, not new credentials: Actions reserves
the `GITHUB_` prefix for both variables and secrets.
The action resolves the installation under the repository owner; it does not need
another installation ID or a PAT. The private key must never be committed.

The inspection requested only Contents read, made no repository or source-data
writes, and revoked the temporary token. No local credential has been uploaded to
Actions. Remote Python CI remains unverified until setup is completed. Fork and
Dependabot PRs do not receive these secrets; do not run untrusted PR code with
`pull_request_target` to bypass that boundary.

## Review rule for subsequent packages

Before adding a service, credential name, store, validator, retry loop or UI
primitive, identify the current owner and its callers. Reuse it, or document the
specific contract that requires a separate implementation. Put shared invariants
at that owner and test through the callers. A shorter downstream patch is not an
acceptable substitute for correcting an upstream rule. Delete replaced logic in
the same change, while preserving intentional migration and authorization boundaries.

## Validation

- 755 offline backend tests and 94 disposable Mongo integration tests passed.
- 128 frontend tests (37 suites), TypeScript 5.9.3 and CI-mode production build passed.
- F821 across source/tests/scripts; targeted Ruff, strict mypy and compile checks passed.
- Actionlint 1.7.12 validated the workflow; the existing App authenticated in a
  read-only access check. Remote Python CI is still blocked on the setup above.
- Restarted local API/worker; actual HTTP source correction, exact original,
  idempotent save, pinned thread and explicit refresh passed. Seven existing
  CQ/SHACL API cases passed. No model generation or publication was performed.
- Real browser: existing Sources text remained readable; an injected failed
  recent-import read showed Retry and recovered. A controlled read-only catalogue
  response displayed the partial-provider warning without disabling its usable
  test model. No browser page errors or generation requests occurred. Browser
  scripts and screenshots are ignored under `.local/cleanup-audit/`.

The known Starlette/httpx deprecation warning and existing frontend maintainability
notices (10 size warnings, six repeated patterns) remain; they are not new passing
claims or automatically safe deletion targets. Passing mechanics do not approve
the Core closure, historian examples, remote publication or production corpus credentials.

## Second pass: readiness and module ownership

Rechecked after `7f4aa8f`, before starting further work packages.

- Both annotation and modelling preparation already used one input-loading rule,
  but it lived in `generation_runtime` and forced a circular runtime dependency.
  [workflow_inputs.py](../src/datamodel_workflow/runtime/inputs.py) now owns the
  unchanged authorized source/reference/example loading. App and runtime callers
  import it directly; no compatibility wrapper preserves the old ownership.
- Hierarchy and relation trees repeated expansion storage, toggling and button
  markup. [treeExpansion.tsx](../frontend/src/components/ontology/viewer/treeExpansion.tsx)
  owns those interactions; hierarchy ancestry and relation path/cycle semantics
  remain in their respective trees. This is a focused viewer concern, not another
  general-purpose state or fetch framework.
- Current Core and runtime verification is recorded in
  [CoreReleaseInputs](workpackage4/CoreReleaseInputs.md). Initial Mode A needs the
  resolved ontology closure and runtime wiring, **not preapproved CQs, shapes or
  expected answers**. Those are later semantic acceptance requirements. The first
  proposals still originate in the researcher's intent.
- GitHub run [36007266444](https://github.com/HisQu/datamodel-workflow/actions/runs/36007266444)
  passed frontend checks but all three backend jobs stopped before dependency
  installation because the App ID was absent. Repository Actions secrets and
  variables were empty on inspection. The App repository-access gap above remains
  relevant once these settings are supplied; no personal token is required.

CI authentication is the verified administrator blocker for remote backend checks.
Core-backed modelling is not configured locally yet, but preparing its pinned
closure and runtime settings is implementation work under the already approved
six-file baseline. The resolver supports explicit roots without ontology
declarations and an explicit FCO import alias. We can record configured file
identities, exact external pins and conversion evidence without claiming that
these are official ontology identities. Every import must still resolve to pinned
bytes; an exploratory configuration does not bypass verification. Ontology-owner
review of official identities and external semantics belongs before authoritative
release, not before preparing that configuration.

Neither issue stops WP27 import completion or WP29 pipeline engineering. The
dedicated read-only Mongo account is required before release; the explicitly
authorized read-only local tests may continue. No additional approval of the
already selected six-module baseline or prewritten CQ catalogue is needed.

Second-pass validation:

- 756 offline backend tests passed; all 15 affected thread-route tests, including
  Mongo integration cases, passed. The prior full 94-test Mongo run remains the
  broader persistence evidence; this pass did not change persistence behavior.
- 132 frontend tests (38 suites), TypeScript 5.9.3 and CI-mode production build
  passed. Existing maintainability notices now show five repeated patterns and
  ten size warnings; they remain review targets, not permission for blind deletion.
- F821, targeted Ruff, strict runtime typing, compile checks and actionlint passed.
- Orchestrator review caught a missed route-test import and a highlighted-tree
  scope-change bug. Both were corrected; the latter has a regression test that
  also preserves manual collapse within the same scope.
- Restarted the local API and worker. The HTTP source-correction check passed for
  exact originals, idempotent saves, history, pinned thread evidence and explicit
  refresh, using the existing dedicated fictional record.
- Chromium verified ontology expand/collapse/reload with a read-only historical
  ontology fixture and mocked authentication, with no page errors. This checks
  the rendered interaction, not live Core activation or real ontology semantics.
  No paid generation, remote source writes or ontology publication occurred.

## CI setup resolved and next implementation slice

Johannes configured the existing App credentials and repository access. Authentication
and dependency installation succeeded. The first full remote run then found a real
Windows cross-drive path failure in merge-review artifacts; one shared path helper
now preserves relative paths on the same drive and usable absolute paths across
drives. [All four jobs passed at 48103e2](https://github.com/HisQu/datamodel-workflow/actions/runs/36013429362).
No workflow check was removed or weakened. Linux and Windows behavioral tests,
disposable Mongo transactions, and frontend checks retain distinct purposes.

The next slice preserves exact Core dependency bytes through the existing snapshot
resolver. An explicitly configured ontology-declaration set handles PROV-O's two
headers; unexpected declarations, ambiguous cross-module ownership and unresolved
imports still fail. The policy is preserved in historical manifests; omitted policy
keeps prior closure identities unchanged. HiCO's pinned Turtle conversion and build
provenance use the same Git source/cache. ROBOT is preparation tooling only.
The [Core evidence](workpackage4/CoreReleaseInputs.md) records actual local activation,
historical replay and preparation for source `10100081`, without provider execution.

WP29 now uses one installed-pipeline validation owner for existing annotation and
modelling consumers. Prompt YAML remains the sole stage order and both paths reuse
the executor. An editor, new compositions and corpus skill grants remain pending.
WP27 review found that looping the current bounded activation transaction would
expose partial whole-source imports; its visibility contract must be designed before
background paging, instead of adding downstream retries or fake modelling threads.

Validation for this slice: the complete 772-test offline backend suite and all 94
disposable Mongo tests passed, followed by the additional committed-asset integrity
test (773 offline tests in total). Pinned Ruff 0.15.21 and strict mypy passed for
touched snapshot/generation modules. The local development environment has a newer
Ruff; verification uses `.venv_test`, matching CI's locked tool versions.

## Recipe editing and whole-import ownership slice

WP29 reuses the existing Git prompt namespace, compare-and-swap writer, PromptSet,
stage validator and prepared-attempt storage. Annotation and modelling share one
exact-source selector; the prompt routes use their respective configured sources.
The UI edits stage message sections and supported model dependencies in one shared,
collapsed control. Preview returns one prompt representation. Missing configuration
stays explicit; no unpinned bundled default or new remote write destination was added.

Review rejected an automatic failed-read retry loop and overlapping editor operation
flags. The final control uses one operation phase and request generation guard;
late responses cannot restore a discarded selection. Unsaved/loading/saving choices
block generation, and a Git save cannot be locally discarded while in progress.
Repeated help text was removed after desktop/mobile browser review.

WP27 keeps one module-local head-expectation predicate for preview and transactional
activation. Its source-pointer and sequence checks remain in place. A new integration
case changes provenance without changing text after review and proves that the entire
activation aborts. No unused paging service or second source store was introduced.
The [whole-import design](workpackage27/WholeImportActivation.md) names all readers,
manual-edit races, publication receipts and upstream capture limits to address first.

Validation: **778 offline backend tests, 96 disposable Mongo tests and 137 frontend
tests passed**. Pinned Python lint/strict typing, CI's TypeScript 5.9.3 check and the
frontend production build passed. The ordinary local TypeScript 4 command cannot
parse the already-pinned react-i18next declarations; CI's existing isolated checker
is used, without changing package versions. The maintainability scan reports existing
large legacy dialogs and repeated CSS classes; this slice adds no component near the
500-line guideline and does not claim those legacy areas have been refactored.

Actual local browser checks passed default inspection, dirty-run blocking, valid and
invalid template checks, a three-stage recipe, reset to the installed selection and
mobile width. Evidence is ignored under `.local/wp29/`. No paid generation, remote
Git prompt write, original-source mutation or ontology publication was performed.

## Shared corpus visibility and stale-page recovery

The existing revision repository remains the only source-text authority. Its manual
saves, first-read capture and bounded import activation now advance one scoped
visibility counter atomically. Import review binds that counter; listing cursors
bind scope, version and the last ID. A changed corpus returns a review/list conflict
instead of mixing pages. The Sources workspace offers a refresh while preserving
the selected record. Whole-generation membership and worker paging remain pending.

Root review rejected three copied transaction/retry loops and parallel batch-read
implementations. The final code uses one short transaction helper with PyMongo's
retry/unknown-commit handling and one snapshot reader. Existing head/revision CAS,
activation receipts and pending-journal recovery retain their respective ownership.
Repeated pending repair returns a retryable unavailable response. Unicode cursor
bounds agree between repository and route; malformed/legacy cursors fail explicitly.
New publication and version-bound reads require MongoDB 5+ with a replica set,
already used locally and in CI. No alternative standalone write path was added.

Tests found and resolved real contention between edits of different records. They
also cover rollback of the head when the version write fails, actual unknown-commit
reply injection, replay without another version bump, scope isolation, stale review,
pending repair and long Unicode IDs. Offline preparation fixtures were updated for
the new collection; production source behavior was not weakened to satisfy mocks.

Verification: **778 offline backend tests, 112 disposable Mongo tests and 139
frontend tests passed**. Mongo evidence is the full 111-test suite plus the added
pending-repair case; the final malformed-cursor route check passed separately.
Pinned Ruff and strict mypy, TypeScript 5.9.3 and the production frontend build pass.
The existing CI job lints the added test file; no workflow or credential mechanism
was introduced. All four jobs for the preceding commit `35f6ad3` passed.

The restarted local app passed real API/browser checks for stale pagination,
preserved open source, fresh paging, stale import rejection, refreshed activation
and receipt replay, with no browser errors or mobile overflow. The browser requested
one-record pages to exercise pagination without a large fixture; all responses came
from the real local API. Only three explicitly fictional local records were used.
Ignored evidence: `.local/wp27/visibility-browser-result.json` and the desktop/mobile
screenshots. No paid generation, original Mongo writes or ontology publication.

## Personal connections and whole-import review (2026-09-25)

The current slice replaces per-record import publication with one reviewed
generation pointer, while keeping text in the existing revision store. Raw pages
cannot activate. All review rows are reachable through one ordered query; missing
upstream rows stay unresolved and cannot silently remove evidence. Corpus import
code is grouped under `corpus/imports`, and the old flat modules are removed.

Root and independent Sol reviews rejected eager model discovery for every saved
key, a separate fake Mongo collection, duplicate row classification, hidden rows
after the first hundred, and deeply nested parser/review recovery. The final code
discovers only the chosen personal connection, uses the existing Mongo fixture,
shares row classification and review refresh, and scopes CSV capacity to its parser
instead of changing process configuration on import. The installed Mongo capture
operation now owns replay/read/staging; the HTTP route delegates to it.

Verification: **912 offline tests, 134 Mongo integration tests, 174 frontend tests
and two explicit local Fuseki tests pass**. All configured Ruff/strict-mypy checks,
TypeScript 5.9.3 and the production frontend build pass. Live local HTTP checks
exercise secret projection/revocation and staged upload visibility/activation.
The current browser bridge is unavailable, so a new visual browser pass remains
manual; previous screenshots are not evidence for this new UI.

The batch input cleanup is now implemented at its storage boundary: one Mongo
transaction commits the compact manifest, prepared children and initial audit
items. It reuses the single-thread document and queue builders. Removing the
manifest's full input copies also removes its accidental combined payload limit;
per-document storage limits remain. The old reconciliation loop, repair endpoint,
UI controls and partial-scheduling tests are deleted. Rollback, concurrent replay,
lost responses and invisibility before commit have explicit integration coverage.

Import generations now journal ordered page references and stream their existing
members. Crash replay cannot substitute another scan or concatenate pages after a
terminal page. Existing sealed generations retain their original receipt identity;
new writes use the bounded journal. Draft pilots similarly store only frozen
membership and project existing attempts/reviews. The shared extraction input hash
is reused rather than reconstructing candidate validation on every readiness read.

The JSON parser now uses the standard decoder's nesting error instead of a second
handwritten depth scanner and an invented nesting limit. Byte/record limits and
duplicate-key/non-finite-value rejection remain at the import boundary.

After these changes, **911 offline tests, 143 Mongo integration tests and 177
frontend tests pass**, as do all 13 configured lint/type commands, TypeScript
5.9.3 and the production frontend build. Two Fuseki tests are skipped in the
generic Mongo invocation; their explicit local-store run passed in the preceding
slice. The restarted local API staged and replayed 101 fictional records using
the new page journal, without making them current corpus records. Live batch
and extraction starts correctly report missing pinned prompt/candidate settings;
their current proof uses integration fixtures, not a real Core extraction run.
