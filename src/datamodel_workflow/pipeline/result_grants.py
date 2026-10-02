"""Explicit exact-result sharing; a grant never grants access to a private thread."""

from pydantic import Field, model_validator

from datamodel_workflow.core.artifacts import ArtifactRef
from datamodel_workflow.core.errors import InvalidRequest, ResourceNotFound
from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.core.scopes import ThreadScope


class ResultGrantUnavailable(ResourceNotFound):
    code = "pipeline.grant_unavailable"


class ResultGrant(FrozenModel):
    grant_id: str = Field(min_length=1, max_length=120, pattern=r"^[a-zA-Z0-9_-]+$")
    reference: ArtifactRef
    producer: ThreadScope
    recipient: ThreadScope
    revoked: bool = False

    @model_validator(mode="after")
    def exact_same_project_result(self) -> "ResultGrant":
        if self.producer.project_id != self.recipient.project_id:
            raise InvalidRequest(
                "Result grants cannot cross projects", code="pipeline.grant_project"
            )
        if self.reference.origin is None:
            raise InvalidRequest(
                "Grant requires a recorded result", code="pipeline.grant_origin"
            )
        return self

    def require_recipient(self, reference: ArtifactRef, recipient: ThreadScope) -> None:
        if self.revoked or self.reference != reference or self.recipient != recipient:
            raise InvalidRequest(
                "Exact result grant is unavailable", code="pipeline.grant_unavailable"
            )
