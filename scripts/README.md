# Developer commands

These are command-line entry points for setup, verification and evaluation.
Application behavior belongs in `src/datamodel_workflow`; commands call those
modules rather than maintaining separate implementations of their rules.

| Purpose | Commands |
| --- | --- |
| Start or inspect local development | `dev_server.py`, `local_wp2.py`, `local_demo.py` |
| Seed an isolated local corpus | `seed_wp2_local.py` |
| Verify retained local diagnostics | `verify_wp2_local.py`, `verify_wp3_local.py`, `verify_workflow_local.py`, `verify_corpus_local.py` |
| Explicit live provider smoke checks | `verify_wp3_providers.py` |
| Check model inputs | `check_datamodel.py` |
| Evaluate context and reference examples | `benchmark_context.py`, `inspect_core_context.py`, `evaluation_baseline.py` |
| Build a revision-pinned example index from exact source JSONL and an existing local model | `build_example_index.py` ([contract and command](../docs/Workpackage6.md#acceptance-criteria)) |
| Reproduce CI setup and offline tests | `test_dependencies.py`, `run_tests.py` |
| Generate or check concrete frontend thread contracts | `generate_thread_api.py` (`--check` fails on drift) |
| Maintain existing data or run existing batches | `backfill_annotation_spans.py`, `run_e2e_batch.py` |

The local setup commands retain their existing names and private state locations
so existing installations and credentials keep working. The suffix is not an
application architecture boundary. They use `docker-compose.local-mongo.yml` for
the local database; `docker-compose.yml` describes the deployed services.

`local_demo.py start` uses the single `frontend` application on port 3013, proxying its API and auth
requests to the isolated demo backend on port 8013. Install its dependencies with
`npm ci` in `frontend`. Node 22 or Node 24 is required. To select an existing
portable Node installation in PowerShell, set `$env:DMW_NODE = 'C:\tools\node24\node.exe'`
before running `.venv_test\Scripts\python.exe scripts/local_demo.py start`.
`stop` and `status` manage the same recorded processes. The launcher refuses CRA
dotenv loading and supplies the project and proxy settings explicitly. This is an
isolated fixture-data profile of Patrick's frontend, not a separate demonstration UI.

`testdata/` contains deliberate, versioned command examples. Generated reports,
credentials, caches and copied corpus data belong under ignored `.local/`, not
beside the commands. Synthetic evaluation checks establish reproducibility and
mechanics; approved historical examples are maintained separately.

`verify_wp3_local.py` performs read-only model and stage catalogue, Core, and
frontend checks on the fixed local instance. It does not run generation; the
generation journey is covered by the manual test guide.

`generate_thread_api.py` mounts the existing thread, batch, and publishing route
factories with dependencies that fail if invoked. It does not start the app or
read application credentials. Run it with the backend Python environment and
Node.js 22; npm executes pinned `openapi-typescript@7.13.0` and
`typescript@5.9.3` in its isolated tool cache, preserving the CRA dependency
contract. CI checks the committed `frontend/src/threads/api.generated.ts` against
the mounted FastAPI schema. Public audit bodies use the generated typed response contracts.
