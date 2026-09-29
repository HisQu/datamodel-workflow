# Workpackage2 execution record

Implemented and verified locally on 2026-09-22 on `refactor/datamodel-workflow`, in the
separate `datamodel-workflow-refactor` worktree. [Workpackage2](../Workpackage2.md) is the
agreed scope. The original checkout, production data and Patrick's interface are preserved.

For the independently runnable local instance and exact manual checks, see
[LocalTesting.md](LocalTesting.md). That follow-up records live setup separately
from the original offline implementation evidence below.
The [2026-09-23 review](BaselineReview-2026-09-23.md) records the newer dev/Patrick
baseline, read-only Core preview, copied local corpus and Lotta provenance findings.
The configuration/compatibility description below records that dated implementation;
later NER/OPA cutover removed the HAIU and model-default fallback path. Follow
the repository [README](../../README.md) for current runtime setup.

## Delivered slices and ownership

| Slice | Delivered code | Evidence |
|---|---|---|
| W2.1 identities | [context.py](../../src/datamodel_workflow/projects/context.py), [ontology_versions.py](../../src/datamodel_workflow/ontology_versions.py), [ontology_refs.py](../../src/datamodel_workflow/ontology_refs.py) | [project contexts](../../tests/application/test_project_context.py), [normalization and import tests](../../tests/ontology/test_ontology_versions.py), retained [generation aliases](../../tests/generation/test_generation_request_contract.py) |
| W2.2 configuration | [application_settings.py](../../src/datamodel_workflow/application_settings.py), [project config](../../src/datamodel_workflow/projects/config.py), [runtime composition](../../src/datamodel_workflow/env.py) | [settings tests](../../tests/application/test_application_settings.py), [startup ordering](../../tests/application/test_runtime_env.py) |
| W2.3 scoped source read | [ontology_files.py](../../src/datamodel_workflow/services/ontology_files.py), [HTTP adapter](../../src/datamodel_workflow/routes/ontology.py), [startup injection](../../src/datamodel_workflow/app.py) | [direct service checks](../../tests/application/test_project_context.py), [HTTP regressions](../../tests/github/test_github_ontology_ref_endpoint.py) |
| W2.4 exact text | [text_references.py](../../src/datamodel_workflow/text_references.py), [shared hashing](../../src/datamodel_workflow/content_hash.py), [annotation span reuse](../../src/datamodel_workflow/annotation_spans.py) | [text/reference tests](../../tests/application/test_text_references.py), retained [annotation span tests](../../tests/generation/test_annotation_spans.py) |

Each operation carries immutable project, authenticated actor, resolved-configuration
identity and datamodel references. Document references add corpus/document/revision and
exact text hash; segment references add stable segment IDs and nonempty spans. The scoped
key includes the project even when other IDs match. It is input for a future computation's
key, not a complete cache key: that computation must also include its own inputs/version.

A branch/tag/commit selector is explicitly different from a snapshot reference. A file's
returned commit/hash cannot stand in for a verified import closure. WP4 still owns source
resolution and the six-module core manifest; WP2's source defaults retain the current raw
and processed RG files. Owned namespaces default to none, granting no new edit authority.

The one source-response builder serves the new scoped read and retained tag/viewer paths.
Existing per-file fields and partial responses remain: an unavailable file is `null`, and
the legacy top-level `success` does not establish that every file exists. No closure or
validation success is inferred from it. The async scoped route offloads synchronous I/O.

## Configuration and compatibility

New source-read configuration is loaded once, before legacy bootstrap, then injected into
`GET /api/github_ontology/files/by-ref`. Precedence is:

1. Explicit nonsecret overrides supplied to `load_application_settings`.
2. Captured process `DMW_` variables.
3. Explicitly selected UTF-8 YAML files, last file taking precedence.
4. Typed defaults.

For the application entry point, `DMW_PROJECT_CONFIG` selects a YAML file. Programmatic
callers can supply `config_files`, including an empty sequence to disable that selection.
Nested variables use names such as `DMW_PROJECT__DATAMODEL_SOURCE__REPOSITORY`.
Existing `DMW_DEV_LOG_DIR` remains owned by the development launcher.

Example configuration, using existing source paths:

```yaml
project:
  project_id: rg
  corpus_id: rg
  corpus_adapter: rg
  datamodel_source:
    repository: Ontology-Development
    raw_path: files/raw/rg_ontology.ttl
    processed_path: files/processed/rg_ontology.ttl
    guidelines_path: files/guidelines/rg_annotation_guidelines.md
    default_ref: main
    owned_namespaces: []
```

The retained source adapter supports bare repository names under `HisQu`; another owner
is rejected in configuration. Invalid YAML, unknown fields/adapters and invalid source
paths fail with field-oriented errors. The foundation has no provider-credential fields.
Future task/prompt registries are not invented ahead of WP8/16.

The typed settings loader does not discover `.env`, `env.shared` or secret files.
The server's `load_legacy_runtime_env` loads `env.shared` without override,
then overriding `.env`; the later cutover removed HAIU loading and the unused
legacy model-default fallback. The authenticated HTTP CLI does not load local
environment files; it takes a process password or prompts and uses server settings.
New source-read overrides use the new configuration above; a legacy
`GITHUB_ONTOLOGY_REPO_NAME` override continues to affect only retained server consumers such as
tag/viewer/publish paths. Deployments with such an override must explicitly configure
the migrated read path to the same repository during transition. This package does not
silently reinterpret all existing environment settings.

## Scope and permission boundary

| Operation | Current behavior / implementation | Later decision |
|---|---|---|
| Scoped ontology source read | Existing authenticated user, including permission level 0; configured and requested project must both be `rg`; configuration identity and `ontology:read` operation must match before I/O | Additional live project adapters belong to WP16 |
| Legacy storage | Existing `BranchContext`, collections and global database retained; no project-aware storage claim | New thread scope in WP5, second-project persistence in WP16, neutral naming in WP23 |
| Own threads | Not introduced by WP2 | Owner checks and transitions in WP5 |
| Shared review / publishing | Existing global editor/admin checks remain on retained routes; the new read service cannot perform these operations | Explicit new operation policy before WP5/12 enable it |
| Personal connections | Not introduced by WP2 | Owner-scoped access in WP17 |

Actor references come from existing authentication at the HTTP edge. A supplied project
ID is a selector, not permission. Unsupported projects, operations and mismatched config
are rejected by direct service calls as well as HTTP. Fake second-project references
prove identity separation and rejection, not live multi-project database isolation.

## Acceptance evidence

- **W2-AC1:** equal local IDs in two fixture projects yield distinct document/context keys;
  the legacy RG source adapter rejects the other project without calling its fetcher.
- **W2-AC2:** existing nested/loose ontology identity tests pass, including conflicts;
  selectors cannot validate as resolved snapshots or carry a fabricated closure field.
- **W2-AC3:** YAML/environment/override precedence, unknown input, source path errors and
  independent instances are tested. Startup preserves captured settings across a simulated
  legacy environment mutation. No future capability credentials are required.
- **W2-AC4:** exact UTF-8 hashes, code-point spans, UTF-16 round trips, repeated text,
  combining marks, CRLF, empty documents, stale hashes and invalid/split spans are tested.
  Existing annotation HTTP payloads have not been converted; new consumers use the explicit
  conversion helpers when they adopt these references.
- **W2-AC5:** direct service and HTTP rejection occur before fetching; level 0 access and
  selected legacy payloads remain valid. Only the chosen read boundary has migrated.
- **W2-AC6:** fresh-interpreter import guards exclude database/provider/cache/bootstrap
  imports from the new foundation. Focused lint and strict typing cover the new modules.

Local verification: **332 backend tests passed; 20 frontend tests passed across 8 suites**.
The existing Starlette/httpx deprecation warning remains. New foundation Ruff and strict
mypy checks pass and are included in [CI](../../.github/workflows/python-ci.yml). CI runs
on Windows/Linux but has not been run remotely for this local commit. Strict checking
targets the explicit new module list; `--follow-imports=silent` does not claim the legacy
application is fully typed. The full-source undefined-name and compile guards also apply.

[pyproject.toml](../../pyproject.toml), [uv.lock](../../uv.lock) and the derived
[offline requirements](../../tests/requirements.txt) add `pydantic-settings` 2.15.0 and
`types-PyYAML` 6.0.12.20260906 without upgrading existing dependency pins. Settings source
composition follows [Pydantic's source customization contract](https://docs.pydantic.dev/latest/concepts/pydantic_settings/#customise-settings-sources).

## Cleanup and remaining work

Branch/version normalization, legacy source constants, exact UTF-8 hashing and source
response formatting each have one implementation reused by their consumers. Pure reference
imports no longer create the GitHub SQLite cache or import storage. Replaced implementations
were removed, with legacy exports retained at their existing module names. The installed
MongoDBAPI still independently enforces its public branch contract; parity is tested.
Production Python changes total 828 added and 157 removed lines (net +671); this package
adds reference/configuration capabilities, while deleting the replaced implementations.
Tests and documentation are separate from that count. The upload-file ignore rule now
explicitly excludes Python ontology tests so the new regression file is included in CI.

During the original offline implementation, no production server, model, live GitHub read,
database migration, ontology build or ODK integration was run. The subsequent
[local setup](LocalTesting.md#setup-verification) adds real application,
GitHub-read and isolated-database evidence. WP1's real corpus/rubric approval remains pending and gates later quality
claims. The next packages consume these foundations; their implementation is not part of WP2.
