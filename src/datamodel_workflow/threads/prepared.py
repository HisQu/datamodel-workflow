"""One persisted work envelope and audit projection for installed workflow kinds."""

from __future__ import annotations

import json
from typing import Any, cast
from uuid import uuid4

from ..generation.context import PreparedRun
from ..generation.modelling import PreparedModellingRun
from ..text_references import DocumentRef
from .models import ArtifactRevision, Attempt

PreparedWork = PreparedRun | PreparedModellingRun


def prepared_run(value: dict[str, Any]) -> PreparedWork:
    model = PreparedModellingRun if value.get("kind") == "datamodel" else PreparedRun
    return model.model_validate_json(json.dumps(value))


def prepared_documents(prepared: PreparedWork) -> tuple[DocumentRef, ...]:
    if isinstance(prepared, PreparedModellingRun):
        return tuple(source.document for source in prepared.inputs.sources)
    return (prepared.document,)


def prepared_payload(prepared: PreparedWork) -> dict[str, Any]:
    encoded = prepared.model_dump_json()
    # A thread temporarily holds both work and its pending audit reservation.
    # Leave room for metadata below MongoDB's 16 MiB document limit.
    if len(encoded.encode("utf-8")) > 7 * 1024 * 1024:
        raise ValueError("prepared workflow exceeds the 7 MiB storage budget")
    return cast(dict[str, Any], json.loads(encoded))


def make_attempt(prepared: PreparedWork, intent_ids: tuple[str, ...]) -> Attempt:
    if isinstance(prepared, PreparedModellingRun):
        inputs = prepared.inputs
        return Attempt(
            attempt_id=uuid4().hex, intent_item_ids=intent_ids,
            documents=prepared_documents(prepared), snapshot=inputs.snapshot,
            prompt=ArtifactRevision(artifact_id=prepared.prompt_source.path,
                                    revision=prepared.prompt_sha256),
            cqs=tuple(ArtifactRevision(artifact_id=value.path, revision=value.sha256)
                      for value in inputs.base.cq_catalogues.values()),
            shapes=tuple(ArtifactRevision(artifact_id=value.path, revision=value.sha256)
                         for value in inputs.shape_modules),
            connection_id=inputs.selection.provider, model_id=inputs.selection.model,
            context_identity_sha256=inputs.index_identity_sha256,
            example_documents=tuple(example.document for example in inputs.examples),
            example_selection_reason=inputs.example_selection_reason,
        )
    return Attempt(
        attempt_id=uuid4().hex, intent_item_ids=intent_ids,
        documents=(prepared.document,), snapshot=prepared.snapshot,
        prompt=ArtifactRevision(artifact_id=prepared.prompt_id, revision=prepared.prompt_sha256),
        connection_id=prepared.selection.provider, model_id=prepared.selection.model,
        context_identity_sha256=prepared.context_identity_sha256,
        example_documents=prepared.example_documents,
        example_selection_reason=prepared.example_selection_reason,
    )
