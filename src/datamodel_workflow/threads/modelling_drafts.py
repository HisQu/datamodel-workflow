"""Owner-scoped lookup of one exact saved modelling draft and frozen attempt."""

from __future__ import annotations

import json

from ..corpus.models import CorpusReadAccessDenied
from ..generation.modelling import PreparedModellingRun
from ..generation.modelling_inputs import require_prepared_identity
from ..generation.modelling_output import ModellingOutput, discovered_documents
from ..text_references import DocumentRef
from .models import ModellingDraftRef, ThreadScope
from .prepared import CheckFrozenSources, prepared_evidence_documents, prepared_run
from .repository import ThreadConflict
from .service import ThreadService


async def load_saved_modelling_draft(
    service: ThreadService, scope: ThreadScope, draft: ModellingDraftRef, branch: str,
    *, check_frozen_sources: CheckFrozenSources | None = None,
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
    require_prepared_identity(prepared)
    output = ModellingOutput.model_validate_json(json.dumps(item["body"]["content"]))
    if output.input_sha256 != prepared.input_sha256 or output.prompt_sha256 != prepared.prompt_sha256:
        raise ValueError("selected modelling draft differs from its frozen attempt")
    await require_draft_sources(service, scope, prepared, output, check_frozen_sources)
    return prepared, output


async def require_draft_sources(
    service: ThreadService, scope: ThreadScope, prepared: PreparedModellingRun,
    output: ModellingOutput, check_frozen_sources: CheckFrozenSources | None,
) -> None:
    """Recheck all exact evidence before promoting a saved modelling proposal."""
    references = draft_evidence_documents(prepared, output)
    if check_frozen_sources is None:
        if prepared.inputs.corpus_search_policy is not None:
            raise CorpusReadAccessDenied("current corpus check is unavailable")
        return
    await check_frozen_sources(service, scope, references)


def draft_evidence_documents(
    prepared: PreparedModellingRun, output: ModellingOutput,
) -> tuple[DocumentRef, ...]:
    """All frozen exact revisions a saved proposal can carry into new work."""
    references = tuple(dict.fromkeys((
        *prepared_evidence_documents(prepared), *discovered_documents(prepared, output.stages),
    )))
    corpus_id = prepared.inputs.sources[0].document.corpus_id
    if any((reference.project_id, reference.corpus_id) !=
           (prepared.inputs.project_id, corpus_id) for reference in references):
        raise ValueError("saved modelling evidence is outside the prepared corpus")
    return references
