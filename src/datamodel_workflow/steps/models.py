"""Results, human inputs and data passed to a pure step."""

from __future__ import annotations
import json
from dataclasses import dataclass
from collections.abc import Awaitable, Callable, Mapping
from pydantic import BaseModel, Field, JsonValue, TypeAdapter
from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.core.artifacts import ArtifactRef
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.core.execution import BoundedExecutor
from datamodel_workflow.datamodel.validation.store_execution import StoreSelection
from datamodel_workflow.datamodel.validation.check_outcome import CheckEvidence


class StepResult(FrozenModel):
    reference: ArtifactRef
    payload: dict[str, JsonValue]
    report: StageReport
    check_evidence: CheckEvidence | None = Field(
        default=None, exclude_if=lambda value: value is None
    )


class HumanInput(FrozenModel):
    step_id: str
    actor_id: str
    reason: str = Field(min_length=1)
    payload: dict[str, JsonValue]


@dataclass(frozen=True)
class StepServices:
    bounded_executor: BoundedExecutor
    accept: Callable[[StepResult, str, str], Awaitable[BaseModel]] | None = None
    result_check: Callable[[StepResult, StepFrame], Awaitable[StageReport]] | None = (
        None
    )

    store_selection: StoreSelection | None = None
    result_encode: Callable[[StepResult, dict[str, JsonValue]], StepResult] | None = (
        None
    )


@dataclass(frozen=True)
class StepFrame:
    inputs: Mapping[str, StepResult]
    context: Mapping[str, JsonValue]
    services: StepServices

    def value[Value: BaseModel](self, port: str, schema: type[Value]) -> Value:
        return schema.model_validate_json(json.dumps(self.inputs[port].payload))

    def frozen[Value](self, name: str, schema: type[Value]) -> Value:
        return TypeAdapter(schema).validate_json(json.dumps(self.context[name]))
