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
| CI introduced a separate permanent-token requirement despite existing GitHub App authentication. Its dependency-install commands were duplicated across jobs. | Both jobs use one [install action](../.github/actions/install-test-dependencies/action.yml) and the existing App credentials. The action derives repository scope from the actual test lock via [test_dependencies.py](../scripts/test_dependencies.py), requests Contents read only, and revokes its temporary token at job end. | [Dependency scope tests](../tests/test_dependency_scope.py): deduplication, comments/index packages excluded, wrong owner and empty scope fail closed. Live App access inspection described below. |
| Worker repeated the catalogue's provider-key aliases and endpoint resolution. | [WorkflowExecutor](../src/datamodel_workflow/generation_runtime.py) consumes [installation_credentials](../src/datamodel_workflow/model_catalog.py); GTA retains transport, retries and SDK ownership. | [Worker connection tests](../tests/test_worker_provider_credentials.py): Gemini alias, KISSKI alias/endpoint and missing selected connection. Existing provider/engine tests retained. |
| Publisher repeated candidate-shape union checking already present in the validator, but uniquely supplied a process deadline. Simply deleting it would weaken checking. | The bounded, network-disabled proof moves to [validation/rdf.py](../src/datamodel_workflow/validation/rdf.py), invoked by the [shared checker](../src/datamodel_workflow/validation/checker.py) before candidate graph loading. [Publishing](../src/datamodel_workflow/publishing.py) consumes its fresh report. | [Checker tests](../tests/test_validation_checker.py) and [publication tests](../tests/test_publish_atomicity.py): mismatches and failed/timed-out proofs block; exact candidate bytes and publication acknowledgement remain required. |
| Reviewing an import identical to an existing original left its upstream relationship unrecorded. Future changed pages then conflicted unnecessarily. | [ImportService](../src/datamodel_workflow/corpus/import_service.py) adopts an unclaimed, unmodified original only during explicit atomic activation. Its current/original evidence references do not change. | [Real Mongo regressions](../tests/test_corpus_import_service.py): adoption, unchanged repeat, changed follow-up, historical reference preservation, local-correction protection and no source takeover. |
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
