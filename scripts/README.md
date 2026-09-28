# Developer commands

These are command-line entry points for setup, verification and evaluation.
Application behavior belongs in `src/datamodel_workflow`; commands call those
modules rather than maintaining separate implementations of their rules.

| Purpose | Commands |
| --- | --- |
| Start or inspect local development | `dev_server.py`, `local_wp2.py` |
| Run the isolated unpaid research trial | `python -m scripts.research_trial` (`setup`, `start`, `accounts`, `status`, `stop`, `reset-replies`) |
| Seed an isolated local corpus | `seed_wp2_local.py` |
| Verify retained local diagnostics | `verify_wp2_local.py`, `verify_wp3_local.py`, `verify_workflow_local.py`, `verify_corpus_local.py` |
| Explicit live provider smoke checks | `verify_wp3_providers.py` |
| Check model inputs or replay supplied extraction output | `check_datamodel.py`, `preview_extraction.py` |
| Evaluate context and reference examples | `benchmark_context.py`, `inspect_core_context.py`, `evaluation_baseline.py`, `evaluate_generation.py` |
| Reproduce CI setup and offline tests | `test_dependencies.py`, `run_tests.py` |
| Maintain existing data or run existing batches | `backfill_annotation_spans.py`, `run_e2e_batch.py`, the two sample shell commands |

The local setup commands retain their existing names and private state locations
so existing installations and credentials keep working. The suffix is not an
application architecture boundary. They use `docker-compose.local-mongo.yml` for
the local database; `docker-compose.yml` describes the deployed services.

`testdata/` contains deliberate, versioned command examples. Generated reports,
credentials, caches and copied corpus data belong under ignored `.local/`, not
beside the commands. Synthetic evaluation checks establish reproducibility and
mechanics; approved historical examples are maintained separately.

The [research trial walkthrough](../docs/RefactorLocalAcceptance.md#repeatable-research-loop-without-api-charges)
is the single setup and acceptance guide. The `research_trial` package groups
its launcher, local Git adapter and scripted provider; application rules stay
in their existing modules. Trial state and credentials remain in ignored
`.local/research-trial`, with a separate local database.

`verify_wp3_local.py` retains fixed-local setup, catalogue/Core/frontend probes
and the synchronous legacy E2E diagnostic. It does not check the current
annotation-thread generation, review or acceptance flow; use the research
trial for that acceptance.
