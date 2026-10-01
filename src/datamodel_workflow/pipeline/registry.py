"""One definition of each step's ports, context, result and behavior."""

from __future__ import annotations

import json
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, field
from typing import Literal

from pydantic import BaseModel, JsonValue, TypeAdapter

from datamodel_workflow.core.artifacts import artifact_ref
from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest
from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.core.execution import BoundedExecutor
from datamodel_workflow.core.reports import Issue, StageReport

from .models import StepResult


@dataclass(frozen=True)
class ResultCodec:
    name: str
    schema: type[BaseModel]
    provenance_type: str
    check: Callable[[BaseModel, StepFrame], Awaitable[StageReport]] | None = None
    verify: Callable[[BaseModel], None] | None = None

    def decode(self, result: StepResult) -> BaseModel:
        if result.reference.kind != self.name:
            raise InvalidRequest(
                "Result type does not match its input port", code="pipeline.input_type"
            )
        if result.reference.sha256 != json_sha256(result.payload):
            raise IntegrityViolation("Result content differs from its reference")
        value = self.schema.model_validate_json(json.dumps(result.payload))
        if self.verify is not None:
            self.verify(value)
        return value

    def encode(
        self, producer: str, value: BaseModel, report: StageReport
    ) -> StepResult:
        checked = self.schema.model_validate_json(value.model_dump_json())
        if self.verify is not None:
            self.verify(checked)
        payload = TypeAdapter(dict[str, JsonValue]).validate_python(
            checked.model_dump(mode="json")
        )
        return StepResult(
            reference=artifact_ref(producer, self.name, payload),
            payload=payload,
            report=report,
        )


@dataclass(frozen=True)
class InputPort:
    types: tuple[str, ...]
    required: bool = False

    def accepts(self, result_type: str) -> bool:
        return "*" in self.types or result_type in self.types


@dataclass(frozen=True)
class StepServices:
    bounded_executor: BoundedExecutor
    accept: Callable[[StepResult, str, str], Awaitable[BaseModel]] | None = None
    result_check: Callable[[StepResult, StepFrame], Awaitable[StageReport]] | None = (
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


Parse = Callable[[str, StepFrame], tuple[BaseModel | None, tuple[Issue, ...]]]
Check = Callable[[BaseModel, StepFrame], Awaitable[StageReport]]
Produce = Callable[[StepFrame], Awaitable[BaseModel]]
BindingCheck = Callable[[Mapping[str, str]], None]


@dataclass(frozen=True)
class StepSpec:
    kind: str
    mode: Literal["ai", "computed", "human"]
    inputs: Mapping[str, InputPort]
    needs: tuple[str, ...]
    output: ResultCodec
    check: Check
    parse: Parse | None = None
    produce: Produce | None = None
    binding_check: BindingCheck | None = None
    terminal: bool = False
    accepts_automatically: bool = False
    output_from: str | None = None
    project: Callable[[BaseModel, StepFrame], StepResult] | None = None


@dataclass(frozen=True)
class StepRegistry:
    specs: Mapping[str, StepSpec] = field(default_factory=dict)
    external_codecs: Mapping[str, ResultCodec] = field(default_factory=dict)

    def get(self, kind: str) -> StepSpec:
        try:
            return self.specs[kind]
        except KeyError as error:
            raise InvalidRequest(
                "Unknown step kind", code="pipeline.unknown_kind"
            ) from error

    def codec(self, name: str) -> ResultCodec:
        if name in self.external_codecs:
            return self.external_codecs[name]
        for spec in self.specs.values():
            if spec.output.name == name:
                return spec.output
        raise InvalidRequest("Unknown result type", code="pipeline.unknown_result")

    def catalogue(self) -> tuple[dict[str, object], ...]:
        return tuple(
            {
                "kind": spec.kind,
                "mode": spec.mode,
                "inputs": {
                    name: {"types": list(port.types), "required": port.required}
                    for name, port in spec.inputs.items()
                },
                "needs": list(spec.needs),
                "output": spec.output.name,
            }
            for spec in self.specs.values()
        )
