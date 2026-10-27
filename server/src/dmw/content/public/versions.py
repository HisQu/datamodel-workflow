"""Version labels: semantic versions, the bumps DMW proposes, and update or derive (public,
Q-132; ADR-0033, built provisionally, awaiting acceptance)."""

from dmw.content.services.versions.version_labels import (
    SubjectPlan,
    VersionLabelService,
    VersionPlan,
)
from dmw.content.versions.item_changes import BumpProposal
from dmw.content.versions.label_history import VersionLabel
from dmw.content.versions.reasons import ChangeReason
from dmw.content.versions.semantic_versions import SemanticVersion, VersionBump
from dmw.content.versions.update_or_derive import (
    UpdateUnavailable,
    WorkflowEdit,
    WorkflowEditChoice,
    workflow_edit_choice,
)

__all__ = [
    "BumpProposal",
    "ChangeReason",
    "SemanticVersion",
    "SubjectPlan",
    "UpdateUnavailable",
    "VersionBump",
    "VersionLabel",
    "VersionLabelService",
    "VersionPlan",
    "WorkflowEdit",
    "WorkflowEditChoice",
    "workflow_edit_choice",
]
