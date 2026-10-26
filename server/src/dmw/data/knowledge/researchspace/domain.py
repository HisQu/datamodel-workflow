"""A project's ResearchSpace setting and the record of one publication (K-13)."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum, unique
from typing import Annotated, Final

from pydantic import Field

from dmw.data.knowledge.domain.exports import ExportProblem
from dmw.data.knowledge.domain.values import (
    DatasetIdText,
    Digest,
    ExportIdText,
    KnowledgeModel,
    PublicationIdText,
)
from dmw.kernel.reference_texts import ProjectIdText, UserIdText
from dmw.kernel.state_machine import StateMachine, Transition


class ProjectPublishing(KnowledgeModel):
    """Whether a project publishes its releases to the installation's ResearchSpace."""

    project_id: ProjectIdText
    publishes: bool
    changed_by: UserIdText
    changed_at: datetime


@unique
class PublicationState(StrEnum):
    REQUESTED = "requested"
    EXPORTING = "exporting"
    CONFIGURING = "configuring"
    APPLYING = "applying"
    PUBLISHED = "published"
    FAILED = "failed"


@unique
class PublicationEvent(StrEnum):
    EXPORT = "export"
    CONFIGURE = "configure"
    APPLY = "apply"
    PUBLISH = "publish"
    FAIL = "fail"


OPEN_PUBLICATION_STATES: Final = (
    PublicationState.REQUESTED,
    PublicationState.EXPORTING,
    PublicationState.CONFIGURING,
    PublicationState.APPLYING,
)
"""Any of them may fail; a server that stops in one fails it at startup."""

PUBLICATION_STATE_MACHINE: Final = StateMachine(
    name="researchspace_publication",
    transitions=[
        Transition(PublicationState.REQUESTED, PublicationEvent.EXPORT, PublicationState.EXPORTING),
        Transition(
            PublicationState.EXPORTING, PublicationEvent.CONFIGURE, PublicationState.CONFIGURING
        ),
        Transition(PublicationState.CONFIGURING, PublicationEvent.APPLY, PublicationState.APPLYING),
        Transition(PublicationState.APPLYING, PublicationEvent.PUBLISH, PublicationState.PUBLISHED),
        *(
            Transition(state, PublicationEvent.FAIL, PublicationState.FAILED)
            for state in OPEN_PUBLICATION_STATES
        ),
    ],
)


class Publication(KnowledgeModel):
    """One release put into ResearchSpace: exported, configured, applied."""

    publication_id: PublicationIdText
    project_id: ProjectIdText
    dataset_id: DatasetIdText
    version: Annotated[int, Field(ge=1)]
    state: PublicationState
    requested_by: UserIdText
    requested_at: datetime
    finished_at: datetime | None
    export_id: ExportIdText | None
    """The export record of step one, once it ran."""
    configuration_digest: Digest | None
    """Of the composed app ResearchSpace was given."""
    problem: ExportProblem | None
