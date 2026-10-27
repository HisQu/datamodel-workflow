"""Exports of dataset versions to configured targets (K-7): the record of one push."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum, unique
from typing import TYPE_CHECKING, Annotated, Final, Literal, Self

from pydantic import Field, JsonValue

from dmw.data.knowledge.domain.values import (
    DatasetIdText,
    Digest,
    ExportIdText,
    KnowledgeModel,
    ShortText,
)
from dmw.kernel.reference_texts import ProjectIdText, UserIdText
from dmw.kernel.state_machine import StateMachine, Transition

if TYPE_CHECKING:
    from dmw.kernel.errors import DmwError


@unique
class ExportState(StrEnum):
    REQUESTED = "requested"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


@unique
class ExportEvent(StrEnum):
    START = "start"
    SUCCEED = "succeed"
    FAIL = "fail"


EXPORT_STATE_MACHINE: Final = StateMachine(
    name="dataset_export",
    transitions=[
        Transition(ExportState.REQUESTED, ExportEvent.START, ExportState.RUNNING),
        Transition(ExportState.REQUESTED, ExportEvent.FAIL, ExportState.FAILED),
        Transition(ExportState.RUNNING, ExportEvent.SUCCEED, ExportState.SUCCEEDED),
        Transition(ExportState.RUNNING, ExportEvent.FAIL, ExportState.FAILED),
    ],
)

type ExportTargetKind = Literal["graph_store", "directory"]


class GraphReceipt(KnowledgeModel):
    """What the target received of one graph, so the backward direction can tell later
    which graphs changed there (K-8)."""

    graph: str
    digest: Digest
    """Of the graph's canonical N-Triples, as sent."""
    triples: Annotated[int, Field(ge=0)]
    status: int | None
    """The target's HTTP status; `None` for a file hand-off."""
    read_back: Digest | None = None
    """Of what the target returned for the graph right after the write, compared by value
    (`graphs/comparison.py`): the export guard's reference. `None` if it could not be read."""


class ExportProblem(KnowledgeModel):
    code: str
    detail: str
    details: dict[str, JsonValue]

    @classmethod
    def of(cls, error: DmwError) -> Self:
        return cls(code=error.code.identifier, detail=error.message, details=dict(error.details))


class ExportRecord(KnowledgeModel):
    export_id: ExportIdText
    dataset_id: DatasetIdText
    version: Annotated[int, Field(ge=1)]
    project_id: ProjectIdText
    target_id: ShortText
    target_kind: ExportTargetKind
    state: ExportState
    requested_by: UserIdText
    requested_at: datetime
    finished_at: datetime | None
    package_digest: Digest
    graphs: tuple[GraphReceipt, ...]
    problem: ExportProblem | None
