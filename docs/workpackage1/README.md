# Workpackage1 execution record

Updated 2026-09-22; core selection and dual-role reviewer assignment incorporated. **Baseline tooling and bounded cleanup are implemented. Domain
evaluation is pending.** This is the implementation record for
[Workpackage1](../Workpackage1.md), mapped to original
[WP0 and evaluation](../refactor_plan.md#76-evaluation). No later package, production
deployment or frontend implementation is included.

## Intent and ownership

Establish what the current system does, remove proven redundant code, and make the
next rewrite measurable. Johannes needs to direct/configure work and understand its
outcome. Historians need to inspect source evidence, correct results and make informed
acceptance decisions. Both approve quality in modelling and extraction workflows.

Patrick independently owns the interface. Backend work supplies capabilities and
explicit contracts. Inbox improvements may deliberately change user interactions and
API shapes; active consumers and unfinished work need a migration path. Current bugs
and incidental screen behavior are not permanent requirements. This is reflected in
[Workpackage9](../Workpackage9.md), [Workpackage13](../Workpackage13.md) and
[Workpackage15](../Workpackage15.md).

## Workspace and reproducibility

- Original checkout: `C:\Users\Johannes\Documents\MEPHISTO\datamodel-workflow`.
- Implementation checkout: `C:\Users\Johannes\Documents\MEPHISTO\datamodel-workflow-refactor`.
- Branch: `refactor/datamodel-workflow`; original code base:
  `847dbd441a6069c07f92094bbb9c0ef95d6d9f77`.
- Planning documents preserved in commit `252799d`. Implementation is local; no push
  or deployment has been performed.
- Independent `.venv_test`, `frontend/node_modules`, temporary cache and scratch
  directory. No private runtime configuration or original virtual environment was
  copied into the new checkout. Tracked configuration remains part of the source.

A Git worktree does **not** isolate databases, caches or ports by itself. No application
server was started. Before a later runtime integration run, supply disposable database
names, distinct cache paths/ports and test credentials explicitly; do not launch both
checkouts against the same write targets using inherited settings.

Verified locally on Windows with Python **3.12.10**, uv **0.9.17**, Node **23.11.0**,
npm **10.9.2**. Tests use pytest **9.1.1**, pytest-asyncio **1.4.0**, pytest-socket
**0.8.1**, Ruff **0.15.21**, mypy **2.3.0**, FastAPI **0.139.0**, HTTPX **0.28.1**.

The committed [offline dependency lock](../../tests/requirements.txt) installs 98
packages in the tested Windows environment. [test_dependencies.py](../../scripts/test_dependencies.py) derives its roots
from [pyproject.toml](../../pyproject.toml), omitting OPA, NER and the uv runtime tool.
`just test-lock` constrains resolution to [uv.lock](../../uv.lock); existing runtime
package versions were preserved. Only pytest-socket was added to that full lock.
The normal production environment still includes its generation dependencies.

These are the relevant immutable upstream revisions in the runtime lock, **not sibling
repository HEADs and not an approved evaluation ontology**:

| Dependency | Runtime revision | Installed in offline tier |
|---|---|---|
| GTA | `9c37a35531df3339e32492ff8b0593613f982376` | Yes |
| MongoDBAPI | `9e5321a97360da0d0dc0888c88df1aadcbc8f863` | Yes |
| Ontology processor | `87c48afdbaff2ccdb2b22da36e1807d06dd694b1` | Yes |
| ontology-merging | `d9893887a11f269b5c4b7e323c2e5fad98ba5661` | Yes |
| OPA | `aa10d91768fa6f837604c22d8c0e195e3532ba59` | No |
| NER | `56bebf272214c172821a5bcf5ba5cfa996e923dd` | No |
| Embedding | `2630c275bd80fac2c62d8b7488597a02efcd7ebb` | No |
| haiu | `f87e564e873674ddbf9e43dc846a867af84a2f03` | No |

From the implementation checkout, install frontend dependencies once and run:

```powershell
Push-Location frontend
npm ci --ignore-scripts --no-audit --no-fund
Pop-Location
just test
```

`just test` prepares the independent environment, runs the entire offline backend
suite, then runs all eight existing frontend test suites through
[dev_server.py](../../scripts/dev_server.py). It no longer selects only two frontend
test files. To run just the backend after `just test-env`:

```powershell
.venv_test/Scripts/python.exe scripts/run_tests.py -q
```

On POSIX systems the interpreter is `.venv_test/bin/python`. After intentional
dependency edits, update `uv.lock`, run `just test-lock`, review both lock changes,
then rerun tests. Normal tests install the committed lock without resolving new
versions. Dependency installation needs package/Git access; test execution is offline.

[conftest.py](../../tests/conftest.py) removes inherited application settings before
collection, disables dotenv loading, supplies dummy settings and a temporary cache,
blocks requests/Mongo boundaries and restricts sockets. Violations use a pytest failure
that application `except Exception` fallbacks cannot swallow. Windows allows loopback
for asyncio's socketpair; this is not a claim that every possible local service is
sandboxed. Direct pytest runs receive the same guards. Integration fixtures belong in
a separately provisioned tier; this suite mounts routers and injects external I/O.

## What changed and what was verified

| Deliverable | Evidence / result |
|---|---|
| Route and consumer map | [InterfaceInventory](InterfaceInventory.md): all 62 registered routes; frontend, HTTP batch CLI and in-process CLI distinguished; method/path completeness checked against source. |
| Bounded cleanup | [DeletionInventory](DeletionInventory.md): nine unused API model declarations (79 lines), duplicate tag assertion and unnecessary worker-result wrappers removed; OPA imports deferred to actual generation/patch use. Net production-source reduction: 86 lines across five existing modules. |
| Workflow regressions | [HTTP tests](../../tests/application/test_workflow_http_contract.py) and [generation boundary tests](../../tests/generation/test_generation_boundary.py): terminal results, owner forwarding, missing authentication, ACK, conflicting identities, worker success/failure and rollback. |
| Offline backend suite | **253 passed**, one upstream Starlette/HTTPX deprecation warning. Includes **38 evaluation-validator tests** and **9 generation-boundary regressions**. |
| Existing frontend suite | **20 passed across 8 suites**; no frontend source or lock changes. |
| Static checks | F821 across `src`, `tests`, `scripts`; configured Ruff on new baseline Python files; strict mypy on the three new scripts and test harness; syntax compilation; `uv lock --check`: passed. Legacy modules are not represented as fully strictly typed. |
| Documentation links | 848 local file/line links across the implementation review, 24 packages and four WP1 records resolved. |
| Evaluation candidate gate | Structurally valid; zero documents, missing references/rubric/approvals, `reviewed_ready=false`. |
| Evaluation reviewed gate | Expected exit code **1** until real inputs and both reviewers' approvals are supplied. |
| CI | [Workflow](../../.github/workflows/python-ci.yml) runs backend/static checks on Windows and Linux, frontend tests on Linux with Node 22. Configured and locally exercised commands; remote runners have not run in this worktree. |

The previous 52-test source-review result remains historical evidence in
[ImplementationReview](../archive/ImplementationReview-2026-09-22.md#verification-performed-for-this-review).
Test-count growth is not evidence of improved model quality. No live generation,
production Mongo/GitHub writes, full application startup, browser workflow or
deployment was validated here. No frontend behavior changed, so frontend build and
visual acceptance were not rerun for this backend baseline.

## Findings that matter for the next packages

1. The visible CQ panel calls a backend save endpoint that does not exist and bypasses
   shared API/auth/branch handling. Supply a proper intent/CQ contract and coordinate
   its independent UI implementation; do not freeze this defect.
2. Synchronous e2e generation has an active HTTP batch CLI consumer. The in-process
   `dmw` CLI is a different path. Neither can be deleted based only on browser use.
3. Draft identity, accepted results and durable workflow state remain intertwined.
   Specify the replacement boundaries before deleting active engines/storage routines.
4. Route coverage is uneven. WP1 explicitly refines its original all-route test goal
   into a complete inventory plus tests of changed boundaries and critical outcomes.
   Remaining HTTP authorization/lifecycle gaps are listed as gates before each related
   replacement/cutover; they are not counted as passing coverage.
5. Historical debug files expose ontology-context estimates but no measured usage,
   cost or latency fields. Historical measured cost is **unknown**. The intended
   candidate core revision is now pinned; its import closure still needs resolution (see [CoreOntologyBaseline](CoreOntologyBaseline.md)).

## Domain handoff and package status

**W1-AC1:** local isolated test profile passes. Remote Linux/Windows CI evidence remains
to be collected after normal repository integration.

**W1-AC2 (explicitly refined):** route inventory and changed-boundary regressions are
delivered; coverage gaps and migration dispositions remain visible in the inventory.

**W1-AC3:** pending. Follow [EvaluationBaseline](EvaluationBaseline.md) to select real
documents, confirm the proposed 10-development/10-held-out split, pin ontology/prompt/CQ
revisions, record source/segment hashes, agree the rubric and expected outcomes, and
record genuine approval for both perspectives. Johannes has confirmed he can represent both; separate people are not required. The validator cannot
supply historical judgment. Checked-in source bytes under the fixture `sources/`
directory are preserved by its local `.gitattributes` for portable exact hashes.

The candidate manifest's current content fingerprint is
`c66edbc7f323799993e8baa9659566d3d64b1ed46dc6b99347e0df0b8d9d720b`.
The ontology is pinned to the six-file core set in [CoreOntologyBaseline](CoreOntologyBaseline.md). The fingerprint still identifies a candidate without source documents, not a reviewed benchmark. No fixture source hashes
exist yet because no source corpus was chosen or copied.

Workpackage1 is **not fully signed off**. Foundation work can be reviewed independently,
but vocabulary-dependent evaluation and quality claims must wait for the domain gate.
Workpackage2 has not been started.
