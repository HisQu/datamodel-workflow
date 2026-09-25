"""Owner-scoped lookup of one exact saved modelling draft and frozen attempt."""

from __future__ import annotations

import json

from ..generation.modelling import PreparedModellingRun
from ..generation.modelling_output import ModellingOutput
from .models import ModellingDraftRef, ThreadScope
from .prepared import prepared_run
from .repository import ThreadConflict
from .service import ThreadService


async def load_saved_modelling_draft(
    service: ThreadService, scope: ThreadScope, draft: ModellingDraftRef, branch: str,
) -> tuple[PreparedModellingRun, ModellingOutput]:
    """Verify persisted source, owner, project, branch and draft/attempt identity."""
    repository = service.repository
    thread = await repository.get(draft.model_thread_id, scope)
    if thread["task"] != "datamodel" or thread["branch"] != branch:
        raise ThreadConflict("selected modelling draft belongs to another task or branch", thread)
    await repository.recover_item(draft.model_thread_id, scope)
    item = await repository.items.find_one({
        "thread_id": draft.model_thread_id, "item_id": draft.draft_item_id,
        "type": "draft", "body.revision": draft.draft_revision,
    })
    if item is None:
        raise LookupError("selected modelling draft not found")
    attempt = await repository.items.find_one({
        "thread_id": draft.model_thread_id, "item_id": item["body"]["attempt_id"],
        "type": "attempt", "body.prepared.kind": "datamodel",
    })
    if attempt is None:
        raise ValueError("selected modelling draft has no frozen attempt")
    prepared = prepared_run(attempt["body"]["prepared"])
    if not isinstance(prepared, PreparedModellingRun) or (
        prepared.inputs.project_id != scope.project_id or prepared.inputs.branch != branch
    ):
        raise ValueError("selected modelling attempt belongs to another project or branch")
    output = ModellingOutput.model_validate_json(json.dumps(item["body"]["content"]))
    if output.input_sha256 != prepared.input_sha256 or output.prompt_sha256 != prepared.prompt_sha256:
        raise ValueError("selected modelling draft differs from its frozen attempt")
    return prepared, output
