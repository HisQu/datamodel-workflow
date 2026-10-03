"""Resolve saved typed results through authorized persistence and source ports."""

from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass

from datamodel_workflow.core.artifacts import ArtifactRef
from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.core.text_references import DocumentRef

from datamodel_workflow.steps.models import StepResult
from datamodel_workflow.steps.registry import StepRegistry


def external_input_aliases[T](values: Mapping[str, T]) -> dict[str, T]:
    """Canonicalize one source before applying precedence across sources."""
    normalized = {}
    for alias, value in values.items():
        canonical = "external." + alias.removeprefix("external.")
        if canonical in normalized:
            raise InvalidRequest(
                "Input source repeats an external alias",
                code="pipeline.external_input_alias_duplicate",
            )
        normalized[canonical] = value
    return normalized


@dataclass(frozen=True)
class StoredResult:
    result: StepResult
    scope: ThreadScope
    snapshot_sha256: str
    documents: tuple[DocumentRef, ...]
    authorized_consumer_scope: ThreadScope | None = None


@dataclass(frozen=True)
class ResultPorts:
    read: Callable[[ArtifactRef, ThreadScope], Awaitable[StoredResult]]
    check_sources: Callable[[ThreadScope, tuple[DocumentRef, ...]], Awaitable[None]]


@dataclass(frozen=True)
class ResultResolver:
    registry: StepRegistry
    ports: ResultPorts

    async def resolve(
        self,
        reference: ArtifactRef,
        scope: ThreadScope,
        snapshot_sha256: str,
        documents: tuple[DocumentRef, ...] | None = None,
    ) -> StepResult:
        loaded = await self.ports.read(reference, scope)
        if loaded.scope.project_id != scope.project_id or (
            loaded.scope != scope and loaded.authorized_consumer_scope != scope
        ):
            raise InvalidRequest(
                "Saved result is outside the consumer scope",
                code="pipeline.result_scope",
            )
        if (
            loaded.result.reference != reference
            or json_sha256(loaded.result.payload) != reference.sha256
        ):
            raise InvalidRequest(
                "Saved result differs from its reference", code="pipeline.result_hash"
            )
        if loaded.snapshot_sha256 != snapshot_sha256:
            raise InvalidRequest(
                "Saved result uses another snapshot", code="pipeline.result_snapshot"
            )
        if documents is not None and loaded.documents != documents:
            raise InvalidRequest(
                "Saved result uses different source revisions",
                code="pipeline.result_sources",
            )
        self.registry.codec(reference.kind).decode(loaded.result)
        await self.ports.check_sources(scope, loaded.documents)
        return loaded.result
