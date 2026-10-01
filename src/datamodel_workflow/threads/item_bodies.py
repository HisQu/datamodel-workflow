from typing import Literal
from pydantic import Field
from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.core.text_references import ReferenceId, TextSha256


class StageReviewRequest(FrozenModel):
    expected_revision: int = Field(ge=1)
    attempt_id: ReferenceId
    stage_id: ReferenceId
    checkpoint_item_id: ReferenceId
    checkpoint_sha256: TextSha256
    decision: Literal["continue", "changes_requested"]
    reason: str | None
