# Workpackage9: Durable worker and the first inbox annotation capability

## Purpose

Execute durable queued work with one scheduling/concurrency owner. Preserve interactive responsiveness, batch progress, cancellation, restart semantics and review history.

## Dependencies

[WP5](Workpackage5.md), [WP8](Workpackage8.md)

[9.2 Data model in MongoDB (D8)](refactor_plan.md#92-data-model-in-mongodb-d8); [9.3 Lanes and worker (D9)](refactor_plan.md#93-lanes-and-worker-d9); [9.4 API and frontend contract](refactor_plan.md#94-api-and-frontend-contract); [12. Cut candidates: do we need it?](refactor_plan.md#12-cut-candidates-do-we-need-it).

Code owners and verification: [threads/worker.py](../src/datamodel_workflow/threads/worker.py), [runtime/pipeline_storage.py](../src/datamodel_workflow/runtime/pipeline_storage.py), [pipeline/batch.py](../src/datamodel_workflow/pipeline/batch.py).

## Acceptance criteria

- **W9-AC1:** Twenty queued mock runs execute with at most four concurrent calls; interactive work gets the next available priority slot and batch work eventually progresses.
- **W9-AC2:** Restarting the API does not lose queued/running worker work. Restarting the sole worker marks interrupted generation attempts failed and does not rerun them automatically; persisted acceptance writes recover without a new model call.
- **W9-AC3:** Cancel followed by a late provider success produces no accepted data and cannot overwrite a retry's draft.
- **W9-AC4:** Backend contracts let one owner generate, edit, accept, reject and copy a draft with branch/draft isolation and defined terminal outcomes. Every retained current-frontend transition adapter passes its selected contracts; deliberate changes have a documented replacement or retirement disposition.
- **W9-AC5:** Polling and event delivery report the same terminal result after reconnect; neither transport creates a second run.

One scheduler owns interactive priority, batch fairness and the global capacity ceiling. On worker loss, uncertain paid work is failed rather than automatically replayed; idempotent acceptance writes may recover. Fence late cancellation/results by exact attempt identity. Polling and events report one durable outcome.

The shared [Contracts](Contracts.md) and [WorkOrder](WorkOrder.md) apply: one implementation per concept, typed immutable revisions, explicit bounded I/O, thin transports and reused validation/execution/storage owners. Software evidence does not replace human research or release approval.
