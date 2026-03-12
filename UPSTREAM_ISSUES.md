# Upstream Issues To Remove Local Shims

This repository currently contains temporary runtime shims in [`src/datamodel_workflow/app.py`](c:/Users/Johannes/Documents/MEPHISTO/datamodel-workflow/src/datamodel_workflow/app.py).  
Use the issue texts below to open upstream tickets.

## 1) GTA `wait_for_run_completion` return type is inconsistent

- Repository: `HisQu/GTA` (Assistant API module)
- Title: `AssistantAPIClient.wait_for_run_completion returns dict for Gemini but object for other providers`
- Problem:
  - `wait_for_run_completion()` does not have a stable return type.
  - In our runtime, some Gemini paths return a `dict`, while caller code expects an object with attributes like `.status`.
  - This forces downstream projects to monkey-patch GTA and normalize to `SimpleNamespace`.
- Reproduction:
  1. Call `AssistantAPIClient.wait_for_run_completion()` on a Gemini-backed run.
  2. Observe return type differs from non-Gemini paths.
- Expected behavior:
  - Stable, documented return contract across providers.
  - Prefer a typed model/class (`RunResult`) with consistent fields.
- Impact:
  - Downstream monkey patches in production runtime.
  - Risk of subtle breakage whenever GTA internals change.
- Acceptance criteria:
  - GTA guarantees one return type for all providers.
  - Changelog entry documents the contract.
  - Downstream can delete local compatibility shim.

## 2) OPA thread logging failure should not hard-fail ontology generation

- Repository: `HisQu/OPA`
- Title: `Non-critical thread persistence failures abort successful ontology generation`
- Problem:
  - `add_message_to_thread` failures are treated as fatal in generation flow.
  - In transient Mongo outages (`AutoReconnect`, `connection pool paused`), ontology stages can succeed but final result is still marked failed.
  - Downstream must monkey-patch OPA to degrade only these transient write failures.
- Reproduction:
  1. Trigger transient Mongo write error during thread logging.
  2. Run ontology generation where core modeling stages succeed.
  3. Observe final pipeline is reported as failed due to thread write.
- Expected behavior:
  - Distinguish critical generation failure from non-critical telemetry/logging failure.
  - Retry transient DB writes with bounded backoff.
  - Return partial-success status when only thread-log persistence failed.
- Impact:
  - False-negative failures, avoidable user-facing errors.
  - Local resilience shim required in downstream service.
- Acceptance criteria:
  - OPA handles transient thread logging failures internally.
  - Core generation success is not overwritten by telemetry failure.
  - Downstream can delete local resilience shim.

## 3) OPA generation error contract should expose machine-readable retry semantics

- Repository: `HisQu/OPA`
- Title: `Ontology generation errors need structured retry metadata instead of free-text parsing`
- Problem:
  - Downstream retry logic must inspect free-text messages (`503`, `high demand`, etc.) to decide whether to retry.
  - This is brittle and provider-message dependent.
- Reproduction:
  1. Force provider overload / temporary unavailability.
  2. Observe only unstructured message text is returned.
  3. Downstream uses string heuristics to classify transient errors.
- Expected behavior:
  - Return structured error payload with fields like:
    - `error_code`
    - `retryable: bool`
    - `provider_status_code`
    - optional `retry_after_seconds`
- Impact:
  - Heuristic retry behavior, possible under/over-retry.
  - Harder observability and incident triage.
- Acceptance criteria:
  - Stable structured error schema for failed generation runs.
  - Downstream retries driven by `retryable` flag, not string matching.

## Local Shim Revocation Checklist

Remove local shims only after all are true:

1. GTA release with stable `wait_for_run_completion` contract is deployed.
2. OPA release handles non-critical thread logging failures internally.
3. OPA release returns structured retryability metadata for generation failures.
4. Integration tests pass with local shims disabled.
