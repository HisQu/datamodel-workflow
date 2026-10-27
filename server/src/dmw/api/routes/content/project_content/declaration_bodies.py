"""The response bodies of declared inputs and outputs, of why Run is disabled, and of a
step's plan (ADR-0032 D2, D7; Johannes, 27 Oct, point 8; built provisionally, awaiting
acceptance). `prepare` and a Thread's step plans answer with the same bodies; the web app
words their codes in each language and decides none of them.

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, JsonValue

from dmw.content.public.process import (
    AskedInput,
    DataKind,
    DisabledCode,
    DisabledReason,
    InputDeclaration,
    OutputDeclaration,
    PlannedInput,
    StepPlan,
    ValueSource,
    WorkflowInputDeclaration,
)


class Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class DeclaredInputBody(Body):
    name: str
    kinds: list[DataKind] = Field(description="One or more: it takes a value of any of them.")
    required: bool
    default: JsonValue = Field(description="The step's default; `null` if it has none.")
    label: str
    description: str
    segment_type: str | None = Field(
        default=None, description="With `segment`: the segment type it takes; `null`: any."
    )
    item_kind: str | None = Field(
        default=None, description="With `item`: the item kind it takes; `null`: any."
    )

    @classmethod
    def of(cls, declaration: InputDeclaration) -> Self:
        return cls(
            name=declaration.name,
            kinds=list(declaration.kinds),
            required=declaration.required,
            default=declaration.default,
            label=declaration.label,
            description=declaration.description,
            segment_type=declaration.segment_type,
            item_kind=None if declaration.item_kind is None else declaration.item_kind.value,
        )


class DeclaredWorkflowInputBody(DeclaredInputBody):
    destination: str = Field(
        description="`<flat step key>.<step input>`: the step input it fills; the input "
        "name is after the last dot."
    )

    @classmethod
    def of_workflow(cls, declaration: WorkflowInputDeclaration) -> Self:
        return cls(
            **DeclaredInputBody.of(declaration).model_dump(), destination=declaration.destination
        )


class DeclaredOutputBody(Body):
    name: str
    kind: DataKind
    item_kinds: list[str] = Field(
        default_factory=list,
        description="With `item` or `change_set`: the item kinds it may hold; empty: any.",
    )

    @classmethod
    def of(cls, declaration: OutputDeclaration) -> Self:
        return cls(
            name=declaration.name,
            kind=declaration.kind,
            item_kinds=[kind.value for kind in declaration.item_kinds],
        )


class DisabledReasonBody(Body):
    code: DisabledCode
    input: str | None
    kinds: list[DataKind]
    source: ValueSource | None = Field(
        default=None, description="For `invalid_value`: where the value came from."
    )

    @classmethod
    def of(cls, reason: DisabledReason) -> Self:
        return cls(
            code=reason.code, input=reason.input, kinds=list(reason.kinds), source=reason.source
        )


class WireBody(Body):
    step_key: str = Field(description="The flat key of the earlier step.")
    part: str = Field(description="Its output part.")


class PlannedInputBody(DeclaredInputBody):
    value_source: ValueSource = Field(
        description="`wired_output`: the wired step's output fills it; `wired_pending`: the "
        "wired step fills it when it runs; a default when it ran and gave nothing."
    )
    value: JsonValue = Field(
        description="The value from its source; `null` from the context, a wire, or missing."
    )
    wired_from: WireBody | None = Field(
        description="The earlier step and part it is wired to; `null` if it is not."
    )
    takes_value: bool = Field(
        description="A run's value can fill it: a tool parameter or a slot a placeholder or "
        "tool input reads. A binding takes the Thread's."
    )

    @classmethod
    def of_planned(cls, planned: PlannedInput) -> Self:
        fields = DeclaredInputBody.of(planned.declaration).model_dump()
        wire = planned.wired_from
        return cls(
            **{**fields, "default": planned.default},
            value_source=planned.source,
            value=planned.value,
            wired_from=None if wire is None else WireBody(step_key=wire[0], part=wire[1]),
            takes_value=planned.takes_value,
        )


class AskedInputBody(PlannedInputBody):
    step_key: str = Field(description="The step the value goes to.")
    destination: str = Field(description="`<flat step key>.<input>`: where a value for it goes.")

    @classmethod
    def of_asked(cls, asked: AskedInput) -> Self:
        return cls(
            **PlannedInputBody.of_planned(asked.input).model_dump(),
            step_key=asked.step_key,
            destination=asked.destination,
        )


class StepPlanBody(Body):
    step_key: str
    name: str
    step_kind: Literal["agent", "human", "tool"]
    ready: bool = Field(description="It can run now: it waits for no step and lacks nothing.")
    waits_for: list[str] = Field(
        description="The earlier steps that fill its pending inputs when they run, in order."
    )
    reasons: list[DisabledReasonBody] = Field(description="Why it cannot run, apart from waiting.")
    inputs: list[PlannedInputBody]
    asked: list[AskedInputBody] = Field(
        description="The required inputs nothing fills of the steps it waits for, "
        "recursively: asked here, each passed to the step that takes it."
    )
    prompt: str | None = Field(
        default=None,
        description="An agent step's prewritten prompt, where it was read: a step's plan "
        "in a Thread, or `prepare` for the Workflow it names.",
    )

    @classmethod
    def of(cls, plan: StepPlan) -> Self:
        return cls(
            step_key=plan.key,
            name=plan.name,
            step_kind=plan.step_kind,
            ready=plan.ready,
            waits_for=list(plan.waits_for),
            reasons=[DisabledReasonBody.of(reason) for reason in plan.reasons],
            inputs=[PlannedInputBody.of_planned(item) for item in plan.inputs],
            asked=[AskedInputBody.of_asked(item) for item in plan.asked],
            prompt=plan.prompt,
        )
