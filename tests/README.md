# Test ownership and execution

Tests are grouped by the capability they exercise, matching the source modules.
Run one directory to work on that contract; run the whole suite before integration.

| Directory | Responsibility |
| --- | --- |
| `application` | Configuration, authentication, shared runtime lifecycle, application boundaries and logging |
| `corpus` | Source revisions, import, connector access and visibility |
| `datamodel_snapshots` | Exact ontology sources, import resolution and snapshot cache |
| `generation` | Prompt recipes, annotation, model proposals and the shared executor |
| `extraction` | Frozen extraction inputs, evidence and draft worker results |
| `export` | RDF-store protocol and versioned SHACL integration |
| `knowledge` | Source-aware indexing, context selection and examples |
| `validation` | RDF, SHACL, competency questions and combined dataset checks |
| `publishing` | Reviewed publication, exact commits and recovery |
| `threads` | Conversation history, scoped commands, scheduling and review |
| `providers` | Model catalogue, selection and provider failure handling |
| `github` | GitHub transport and source endpoint contracts |
| `ontology` | Existing ontology viewer and merge behavior |
| `tooling` | Developer commands and evaluation tooling |
| `live` | Opt-in runs of the bundled recipes against a real KISSKI model |
| `support` | Reusable builders and adapter fakes, never collected test cases |
| `fixtures` | Versioned example bytes and expected results |

An **offline** test can exercise pure functions or a router with injected adapters;
it cannot use live services. A test marked **`integration`** uses the explicitly
provisioned disposable local service. Mongo tests use the existing local replica
set; Fuseki tests require an explicit dataset URL and skip when it is absent.
Resource tiers remain pytest markers so a
module's behavior and persistence contracts can be found in the same directory.
Frontend interaction tests stay alongside their React components.

```powershell
# Complete offline suite, also used by CI
.venv_test/Scripts/python.exe scripts/run_tests.py -q

# Work on one ownership boundary
.venv_test/Scripts/python.exe scripts/run_tests.py -q tests/validation

# Disposable local MongoDB must be running on port 27027
.venv_test/Scripts/python.exe -m pytest -q -m integration --allow-hosts=127.0.0.1,::1

# Explicit disposable Fuseki dataset with config/fuseki.ttl loaded
.venv_test/Scripts/python.exe -m pytest -q tests/export --fuseki-endpoint=http://127.0.0.1:3032/dmw
```

A test marked **`live`** calls KISSKI, GWDG's free academic model service, and runs
only with `--live-kisski`; CI never runs it. The key comes from the ignored file
`.local/kisski.env` (`KISSKI_API_KEY=...`) and is never printed. One session makes
at most `--live-max-calls` calls (default 30), spaced one second apart. Each run is
saved under `.local/live-runs/<model>/<time>/` for `scripts/compare_recorded_runs.py`.
A model answer the checks still reject after its correction rounds, a provider
timeout or an outage is reported as xfail with its reason.

```powershell
# About 10 to 25 calls; use --kisski-model to try another KISSKI model
.venv_test/Scripts/python.exe -m pytest tests/live --live-kisski -rxs --tb=short
```

Put a reusable builder in its domain's `support` module. Keep single-use setup
beside its test. Never import another collected test module, and do not build a
general fake database to avoid testing the actual persistence adapter. Shared
network/credential isolation belongs in `conftest.py`; database lifecycle belongs
in `support/mongo.py`. The module-boundary tests enforce independent imports and
the ban on test-to-test dependencies.

When retiring a contract, remove its obsolete tests, fixtures and helpers in the
same change. Move assertions for retained user behavior to the replacement API.
Do not preserve a deprecated interface or add a compatibility wrapper solely to
keep an old test passing. Test totals are evidence, not a growth target.
