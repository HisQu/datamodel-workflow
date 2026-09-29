# DMW backend API and CLI

The `dmw` CLI uses the same authenticated thread, preview, worker and batch
contracts as the app. It does not start OPA/NER or inspect haiu workspaces.
Request files are JSON bodies for the existing API models, not a separate CLI
recipe format. Run these commands from a synced checkout (`uv run dmw ...`) or
an environment where `dmw` is installed.

The CLI requires `--login`. It reads the password from `DMW_PASSWORD` or
`DATAMODEL_PASSWORD`, or prompts without echoing it. Keep passwords, API keys
and provider login files out of request JSON, shell history and chat. Create
an owned connection in the app and copy its connection ID and an exact model ID
from `uv run dmw --login YOUR_LOGIN models --use-case ontology --connection-id YOUR_OWNED_CONNECTION_ID --connection-mode api`.

## One datamodel thread

Save `intent.json` with the source's real document ID:

```json
{
  "thread_id": "research-hyp-001",
  "task": "datamodel",
  "branch": "main",
  "document_ids": ["HYP-001"],
  "intent": "Model the selected source and explain the proposed claims."
}
```

```text
uv run dmw --login YOUR_LOGIN thread create --request intent.json
```

Save `run-model.json` using the `revision` and initial intent item ID returned
by thread creation. Replace the illustrative connection, model, owner and
40-character commit with values from **your** account and saved recipe. The
`personal_prompt` commit pins the exact recipe; it must not be silently replaced
by the current branch head.

```json
{
  "expected_revision": 1,
  "selection": {
    "provider": "openai",
    "model": "YOUR_CATALOG_MODEL_ID",
    "connection_id": "YOUR_OWNED_CONNECTION_ID",
    "connection_mode": "api"
  },
  "document_ids": ["HYP-001"],
  "intent_item_id": "research-hyp-001:initial",
  "personal_prompt": {
    "owner_id": "YOUR_OWNER_ID",
    "set_id": "rg_ner_opa_v2",
    "commit_sha": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  },
  "context_choice": {
    "knowledge_mode": "full",
    "example_count": 0,
    "schema_term_mode": "existing_only"
  }
}
```

```text
uv run dmw --login YOUR_LOGIN thread preview --thread-id research-hyp-001 --request run-model.json
uv run dmw --login YOUR_LOGIN thread start --thread-id research-hyp-001 --request run-model.json
uv run dmw --login YOUR_LOGIN thread status --thread-id research-hyp-001
```

For exact preview-to-start matching, add the preview's
`prepared_input_sha256` as `expected_prepared_sha256` in `run-model.json`
before `thread start`. The preview shows resolved prompt bindings, source and
recipe revisions, tool scope and token estimates. Starting queues an attempt;
it does not accept the draft or publish a datamodel. Review or stage decisions
remain in the app's thread work area. A status command exits `2` when review
is needed, `1` on a failed/unknown terminal state, and `0` for other valid
states; the JSON output contains the authoritative status.

## One exact datamodel cohort

`batch-request.json` uses the same owned `selection`, exact `personal_prompt`
and context choice as the thread request. For example:

```json
{
  "task": "datamodel",
  "branch": "main",
  "document_ids": ["HYP-001", "HYP-002"],
  "intent": "Apply this saved research recipe to each selected source.",
  "selection": {
    "provider": "openai",
    "model": "YOUR_CATALOG_MODEL_ID",
    "connection_id": "YOUR_OWNED_CONNECTION_ID",
    "connection_mode": "api"
  },
  "personal_prompt": {
    "owner_id": "YOUR_OWNER_ID",
    "set_id": "rg_ner_opa_v2",
    "commit_sha": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  },
  "context_choice": { "knowledge_mode": "full", "example_count": 0 }
}
```

```text
uv run dmw --login YOUR_LOGIN batch preview --request batch-request.json
```

To start with `dmw batch start`, save the same JSON with a new `batch_id` and
the preview's `prepared_input_sha256` as `expected_prepared_sha256`, then run:

```text
uv run dmw --login YOUR_LOGIN batch start --request batch-start.json
uv run dmw --login YOUR_LOGIN batch status --batch-id YOUR_BATCH_ID
```

The existing `scripts/run_e2e_batch.py` is also a datamodel cohort helper, not
the old synchronous OPA/NER executor. It reads one document ID per line from
`ids.txt` (including nonnumeric IDs); use an explicit `range:123-125` line
only for a numeric range. It checks the server batch limit, previews, starts
with the exact returned hash, polls and writes a report:

```text
uv run python scripts/run_e2e_batch.py --login YOUR_LOGIN --ids-file ids.txt --request batch-request.json --batch-id YOUR_BATCH_ID --output-file batch-result.json
```

Each child is an ordinary private thread with its own review. The helper exits
`2` when review is needed, `1` for failed, timed-out or other nonaccepted
terminal outcomes, and `0` only when all children are accepted. Neither CLI
path autoaccepts a model or grants publication or extraction authority.
