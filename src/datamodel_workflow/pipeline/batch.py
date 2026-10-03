"""Apply a recipe to documents through the ordinary prepare and start ports."""

from collections.abc import Awaitable, Callable, Collection, Sequence
from dataclasses import dataclass

from datamodel_workflow.core.source import SourceDocument
from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.core.errors import InvalidRequest

from .models import AutomationPolicy, PrepareCommand, PreparedRun, Recipe
from .results import external_input_aliases


def require_batch_limit(document_ids: Sequence[str], max_documents: int) -> None:
    if not 1 <= len(document_ids) <= max_documents:
        raise InvalidRequest(
            "Batch exceeds document limit", code="pipeline.batch_limit"
        )


def require_batch_members(
    document_ids: Sequence[str], member_ids: Collection[str]
) -> None:
    if len(set(document_ids)) != len(document_ids):
        raise InvalidRequest(
            "Select distinct batch documents", code="pipeline.batch_documents_duplicate"
        )
    if set(member_ids) - set(document_ids):
        raise InvalidRequest(
            "Member inputs name documents outside the batch",
            code="pipeline.batch_member_unknown",
        )


def batch_member_command(command: PrepareCommand, document_id: str) -> PrepareCommand:
    """Apply a member's exact selections over common inputs before preparing it."""
    selected = external_input_aliases(
        command.document_bound_inputs.get(document_id, {})
    )
    bound_inputs = external_input_aliases(command.bound_inputs)
    bound_inputs.update(selected)
    references = external_input_aliases(command.input_references)
    for alias in selected:
        references.pop(alias, None)
    return command.model_copy(
        update={
            "expected_prepared_sha256": None,
            "bound_inputs": bound_inputs,
            "input_references": references,
            "document_bound_inputs": {},
        }
    )


def batch_input_sha256(values: tuple[PreparedRun, ...]) -> str:
    return json_sha256([value.input_sha256 for value in values])


def require_batch_preview(
    values: tuple[PreparedRun, ...], expected_prepared_sha256: str | None
) -> None:
    if (
        expected_prepared_sha256 is not None
        and batch_input_sha256(values) != expected_prepared_sha256
    ):
        raise InvalidRequest(
            "Batch preparation changed since preview", code="pipeline.preview_changed"
        )


@dataclass(frozen=True)
class BatchPorts[Result]:
    prepare: Callable[
        [Recipe, tuple[SourceDocument, ...], AutomationPolicy], Awaitable[PreparedRun]
    ]
    start: Callable[[PreparedRun], Awaitable[Result]]
    validate_prepared: Callable[[tuple[PreparedRun, ...]], Awaitable[None]] | None = (
        None
    )


@dataclass(frozen=True)
class BatchService[Result]:
    ports: BatchPorts[Result]

    async def start_batch(
        self,
        recipe: Recipe,
        documents: tuple[SourceDocument, ...],
        automation: AutomationPolicy,
    ) -> tuple[Result, ...]:
        prepared = [
            await self.ports.prepare(recipe, (document,), automation)
            for document in documents
        ]
        if self.ports.validate_prepared is not None:
            await self.ports.validate_prepared(tuple(prepared))
        return tuple([await self.ports.start(run) for run in prepared])
