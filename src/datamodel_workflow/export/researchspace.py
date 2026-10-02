"""Project-scoped links to entities in completed, accepted exports."""

from __future__ import annotations
from typing import Literal, Protocol
from urllib.parse import urlencode, urlsplit
from pydantic import field_validator
from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.core.text_references import ReferenceId
from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    ResourceNotFound,
)
from .service import ExportService


class ResearchSpaceConfig(FrozenModel):
    destination_id: ReferenceId
    base_url: str

    @field_validator("base_url")
    @classmethod
    def public_base(cls, value: str) -> str:
        parsed = urlsplit(value)
        if (
            parsed.scheme not in {"http", "https"}
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
            or "?" in value
            or "#" in value
            or any(character.isspace() for character in value)
        ):
            raise ValueError(
                "ResearchSpace requires a configured HTTP base without credentials or query"
            )
        return value


class ConnectionCheck(FrozenModel):
    status: Literal[
        "ready", "configuration_missing", "permission_denied", "unavailable"
    ]


class EntityLink(FrozenModel):
    project_id: ReferenceId
    operation_id: ReferenceId
    graph_iri: str
    entity_iri: str
    url: str


class ResearchSpaceUnavailable(RuntimeError):
    """The read-side store is unavailable; exception details are private."""


class ResearchSpacePermissionDenied(RuntimeError):
    """The installed store did not grant accepted-graph read access."""


class ResearchSpaceReader(Protocol):
    """Read accepted export graphs only; no query engine or capability catalogue."""

    async def connection(
        self, scope: ThreadScope, destination_id: str
    ) -> ConnectionCheck: ...
    async def entity_exists(
        self, scope: ThreadScope, destination_id: str, graph_iri: str, entity_iri: str
    ) -> bool: ...


class ResearchSpaceError(InvalidRequest):
    def __init__(self, code: str, message: str, status: int) -> None:
        super().__init__(message, code=code)
        self.status = status


async def check_connection(
    scope: ThreadScope,
    config: ResearchSpaceConfig | None,
    reader: ResearchSpaceReader | None,
) -> ConnectionCheck:
    if config is None:
        return ConnectionCheck(status="configuration_missing")
    if reader is None:
        return ConnectionCheck(status="unavailable")
    try:
        return ConnectionCheck.model_validate(
            await reader.connection(scope, config.destination_id)
        )
    except ResearchSpaceUnavailable:
        return ConnectionCheck(status="unavailable")
    except ResearchSpacePermissionDenied:
        return ConnectionCheck(status="permission_denied")


async def resolve_entity_link(
    scope: ThreadScope,
    operation_id: str,
    entity_iri: str,
    config: ResearchSpaceConfig | None,
    reader: ResearchSpaceReader | None,
    exports: ExportService,
) -> EntityLink:
    if config is None or reader is None:
        raise ResearchSpaceError(
            "researchspace.unavailable",
            "ResearchSpace is not configured or available.",
            503,
        )
    command = await exports.repository.command(operation_id, scope)
    progress = await exports.repository.progress(operation_id, scope)
    if (
        command.destination_id != config.destination_id
        or progress.destination_id != config.destination_id
    ):
        raise ResourceNotFound(
            "ResearchSpace destination does not match the scoped export"
        )
    if progress.state != "complete":
        raise ResearchSpaceError(
            "researchspace.export_incomplete",
            "Wait for this export to finish and retry.",
            409,
        )
    package = await exports.download(scope, command.selection, subject_iri=entity_iri)
    if package.manifest_sha256 != progress.manifest_sha256:
        raise IntegrityViolation(
            "ResearchSpace export no longer matches its accepted package"
        )
    graph = next(
        (item for item in package.graphs if item.descriptor.role == "data"), None
    )
    if graph is None or graph.descriptor.graph_iri not in progress.completed_graphs:
        raise IntegrityViolation("ResearchSpace export lacks its completed data graph")
    try:
        exists = await reader.entity_exists(
            scope, config.destination_id, graph.descriptor.graph_iri, entity_iri
        )
    except ResearchSpaceUnavailable:
        raise ResearchSpaceError(
            "researchspace.store_unavailable",
            "The store is unavailable; retry this link.",
            503,
        ) from None
    except ResearchSpacePermissionDenied:
        raise ResearchSpaceError(
            "researchspace.store_read_denied",
            "Store read permission is missing; check the configured connection.",
            403,
        ) from None
    if not exists:
        raise ResearchSpaceError(
            "researchspace.link_missing",
            "This exported entity link is unavailable; retry or check the destination.",
            404,
        )
    return EntityLink(
        project_id=scope.project_id,
        operation_id=operation_id,
        graph_iri=graph.descriptor.graph_iri,
        entity_iri=entity_iri,
        url=config.base_url + "?" + urlencode({"uri": entity_iri}),
    )
