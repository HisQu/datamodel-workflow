# Upstream Issues To Remove Local Shims

This repository currently contains temporary compatibility/resilience code in:

- [`src/datamodel_workflow/upstream_compat.py`](src/datamodel_workflow/upstream_compat.py)
- [`src/datamodel_workflow/thread_logging_resilience.py`](src/datamodel_workflow/thread_logging_resilience.py)
- [`src/datamodel_workflow/generation_retry.py`](src/datamodel_workflow/generation_retry.py)

## Resolved Upstream Issue

1. GTA `wait_for_run_completion` return contract:
- Status: resolved in GTA (`RunResult` contract with `.status`/`.id`).
- Local impact: no GTA return-type monkey patch remains in this repository.

## Open Upstream Issues

## 1) OPA thread logging failure should not hard-fail ontology generation

- Repository: `HisQu/OPA`
- Title: `Non-critical thread persistence failures abort successful ontology generation`
- Problem:
  - `add_message_to_thread` failures can still surface as hard errors in otherwise successful ontology generation runs.
  - Downstream currently wraps this with bounded retries and non-fatal degradation for transient Mongo write failures.
- Reproduction:
  1. Trigger transient Mongo write error during thread logging (`AutoReconnect`, paused pool, timeout).
  2. Run ontology generation where modeling stages succeed.
  3. Observe pipeline may still fail due to thread persistence.
- Expected behavior:
  - Treat thread logging as non-critical telemetry.
  - Retry transient DB writes in OPA internally with bounded backoff.
  - Preserve successful generation result when only telemetry write fails.
- Acceptance criteria:
  - OPA handles transient thread logging failures internally.
  - Downstream can delete `upstream_compat.py` patching for `add_message_to_thread`.

## 2) OPA generation errors need structured retry semantics

- Repository: `HisQu/OPA`
- Title: `Ontology generation errors should expose machine-readable retry metadata`
- Problem:
  - Downstream currently classifies retryability from message text (`503`, `high demand`, `temporarily unavailable`, etc.).
  - This is brittle and provider-message dependent.
- Reproduction:
  1. Trigger temporary provider unavailability.
  2. Inspect returned error payload; retryability is not represented as explicit contract metadata.
- Expected behavior:
  - Return structured error fields such as:
    - `error_code`
    - `retryable: bool`
    - `provider_status_code`
    - optional `retry_after_seconds`
- Acceptance criteria:
  - Stable error schema with retry metadata.
  - Downstream can remove message-parsing heuristics from `generation_retry.py`.

## Local Shim Revocation Checklist

Remove local shims only after all are true:

1. OPA release handles non-critical thread logging failures internally.
2. OPA release returns structured retryability metadata for generation failures.
3. Integration tests pass with local shims disabled.
