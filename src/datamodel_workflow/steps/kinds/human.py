"""Typed human results bind the actor's decision to the exact input revision."""

from typing import Literal
import json
from collections.abc import Mapping
from pydantic import BaseModel, Field, JsonValue, ValidationError
from datamodel_workflow.core.artifacts import ArtifactRef
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.ontology_design.proposals import CQProposal
from datamodel_workflow.steps.models import HumanInput, StepResult
from datamodel_workflow.steps.models import StepFrame

RESULT_TYPES = ("*",)


class Decision(FrozenModel):
    target: ArtifactRef
    decision: Literal["accept", "change", "reject"]
    actor_id: str = Field(min_length=1)
    reason: str = Field(min_length=1)


class EditedResult(FrozenModel):
    target: ArtifactRef
    result: StepResult
    actor_id: str = Field(min_length=1)
    reason: str = Field(min_length=1)


class CQDecision(FrozenModel):
    target: ArtifactRef
    action: Literal["keep", "reword", "merge", "split", "defer"]
    selected_ids: tuple[str, ...]
    result: CQProposal
    actor_id: str = Field(min_length=1)
    reason: str = Field(min_length=1)


class SupersededAcceptance(FrozenModel):
    """Exact earlier acceptance replaced by this operation, frozen at its CAS."""

    target: ArtifactRef
    run_id: str = Field(min_length=1)
    operation_id: str = Field(min_length=1)


class AcceptedRecord(FrozenModel):
    target: ArtifactRef
    actor_id: str = Field(min_length=1)
    operation_id: str = Field(min_length=1)
    supersedes: SupersededAcceptance | None = Field(
        default=None, exclude_if=lambda value: value is None
    )


def human(frame: StepFrame) -> HumanInput:
    result = frame.frozen("human", HumanInput)
    if not result.actor_id.strip() or not result.reason.strip():
        raise InvalidRequest(
            "human action needs an actor and reason", code="pipeline.human_actor"
        )
    return result


def parse_human_payload[Value: BaseModel](
    frame: StepFrame,
    schema: type[Value],
    *,
    fields: Mapping[str, JsonValue] | None = None,
) -> Value:
    """Translate only malformed public action data to a stable rejection."""
    request = human(frame)
    payload = {**request.payload, **(fields or {})}
    try:
        return schema.model_validate_json(json.dumps(payload))
    except ValidationError:
        raise InvalidRequest(
            "Human action payload does not match its declared result",
            code="pipeline.human_payload",
        ) from None
