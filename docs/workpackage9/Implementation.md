# WP9: durable annotation capability

The backend now supplies one-owner annotation threads. The API prepares exact
inputs, stores an attempt and returns; a separate worker performs generation.
The result is a draft until its owner accepts it. See [WP9](../Workpackage9.md)
and the original plan's [worker contract](../refactor_plan.md#93-lanes-and-worker-d9).

## Ownership and data flow

`routes/threads.py → ThreadService → ThreadQueue → ThreadWorker → WP8 engine`
is the execution path. WP5 remains the single repository and acceptance authority.
The queue uses the thread document's atomic revision/outbox mechanism; there is
no second jobs table, progress database or scheduler framework. GTA owns provider
transport retries, credentials and completion limits. DMW owns durable state and
the bounded delay after an exhausted rate limit.

The worker has four slots by default. Interactive work has priority, with a
configurable burst limit so batch work gets a turn. Timeouts, retry deadlines,
delay and deferral limits are explicit settings in `workflow.worker`. A restart
marks interrupted generations failed and requires an explicit retry; it never
automatically repeats a paid call. Recovery of an interrupted acceptance completes
the saved database operation without generating again. Cancellation and stale
attempt tokens cannot overwrite a newer draft.

Deploy exactly one worker for this database, with a shared lock path. The local
launcher manages it separately from the API. Docker Compose starts the worker in
the default deployment with a shared lock volume. Multiple hosts or replicas
require a distributed ownership design before they are enabled; the current
configuration deliberately runs one container. Restarting only the API leaves the
worker independent.

Annotation batch start prepares each requested source, then publishes one compact
batch manifest, its child threads, and their initial-message and frozen-attempt
audit items in a single MongoDB transaction with majority write concern. Each
child thread owns its prepared work; the manifest stores request identity and
source IDs, not copies of those payloads. Children are ready for the ordinary
thread worker at commit. A failed transaction leaves no visible batch or child;
repeating the same batch ID and frozen request after a lost response returns the
committed batch without preparing again. A different request with that ID
conflicts. There is no partial-scheduling or repair state.

Batch creation and corpus publication require MongoDB 5+ configured as a replica
set; a standalone MongoDB server cannot run these paths. The API and worker check
this requirement at startup and stop with an explanatory error if it is not met.
Before deploying over an installation that used an earlier partial-batch build,
check `thread_batches` for old incomplete manifests and resolve them with their
child threads before cutover. The local development database checked for this
change had no batch manifests or batch child threads. No compatibility repair
path is retained in the worker or API.

Production deployments must throttle `/login`, `/register` and `/refresh` at the
reverse proxy or in the application.

## Frontend handoff

Authenticated routes are visible in `/docs` under **reviewed annotation workflow**.
Project and owner come from server settings and authentication, never client input.

| Capability | Route | Contract |
|---|---|---|
| Preview | `POST /api/threads/preview` | Same prepared messages as execution; no provider call or thread write. |
| Start | `POST /api/threads` | Explicit client thread ID makes an identical start idempotent; stores frozen inputs. |
| List/status | `GET /api/threads`, `GET /api/threads/{id}` | Owner-scoped, bounded pagination; expose status, retry time and error category. |
| Replay | `GET /api/threads/{id}/events` | Current durable status plus audit items and `next_sequence`; reconnect with `after_sequence`. |
| Inspect | `GET /api/threads/{id}/items` | Immutable intent, attempts, drafts and audit history. |
| Edit | `PUT /api/threads/{id}/draft` | Expected revision; server checks spans/labels against frozen source. |
| Accept | `POST /api/threads/{id}/accept` | Exact draft and accepted revision plus idempotent operation ID. |
| Retry | `POST /api/threads/{id}/retry` | New attempt using the pinned preparation; explicit owner action. |
| Copy | `POST /api/threads/{id}/copy` | Separate draft in an authorized workspace branch, preserving source identity. It does not rebase to a newer ontology. |
| Cancel/reject | `POST /api/threads/{id}/cancel`, `/reject` | Expected revision; a late completion cannot undo the action. |

Clients own their event cursor. Reading or acknowledging delivery cannot change
the workflow's result. A conflict is HTTP 409 with the current public thread state;
the UI should refresh and preserve the user's unsaved edit for comparison. Invalid
drafts remain in `needs_input`; valid drafts use `needs_review`. Accepted, rejected,
cancelled and failed are explicit outcomes, not inferred from progress text.

Johannes authorized the [WP9a inbox prototype](../Workpackage9a.md) in the
maintained frontend. Patrick can evolve it and coordinate WP13 consumer
migration. Existing `ner.py`, progress sessions and legacy
workflow events still serve the existing UI. Retire those annotation adapters
and their process-pool dispatch only after their consumers move to these routes
and the two-branch browser acceptance passes. Other legacy generation tasks are
outside this annotation replacement; deleting their shared worker now would break
them. No action dual-writes legacy and thread domain collections.

## Verification and remaining rollout conditions

[Worker tests](../../tests/threads/test_thread_worker.py) use disposable local Mongo for
20 jobs, concurrency/fairness, claims, late results, timeout, bounded rate-limit
deferral, restart and acceptance recovery.
[HTTP tests](../../tests/threads/test_thread_routes.py) exercise preview through the real
service/worker/acceptance boundary, edit, copy, rejection and scope isolation.
They use the deterministic GTA mock and no paid provider calls.

Real Core generation is intentionally unavailable until the selected baseline has
a verified import closure and explicit guideline, prompt and knowledge settings;
the API returns a named 409 precondition instead of silently using the old model.
See [Core activation evidence](../workpackage4/CoreActivationDraft.md). This is not
a request to choose the baseline again. The WP9a prototype can save intent,
links and user notes while that gate remains; datamodel generation and
intent-to-CQ execution remain WP11 work. Domain answer review, browser
acceptance and coordinated UI integration are still required before rollout.
