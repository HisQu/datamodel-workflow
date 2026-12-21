"""The response bodies of declared inputs and outputs, of why Run is disabled, and of a
step's plan (ADR-0032 D2, D7; Johannes, 27 Oct, point 8).
`prepare` and a Thread's step plans answer with the same bodies; the web app
words their codes in each language and decides none of them.

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, JsonValue

from dmw.content.public.form_schema import parameter_constraints
from dmw.content.public.presentations import (
    EditView,
    InspectView,
    ItemViewer,
    PickView,
    PresentationVia,
    ResolvedPresentation,
    TypePresentation,
    route_pick,
)
from dmw.content.public.process import (
    ROUTE_TYPE,
    AskedInput,
    CapabilityRequirement,
    DisabledCode,
    DisabledReason,
    InputDeclaration,
    LlmRequirements,
    OutputDeclaration,
    PlannedInput,
    StepKind,
    StepPlan,
    TypeRef,
    ValueSource,
    WorkflowInputDeclaration,
    translated_label,
)
from dmw.content.public.project import ProjectItemKind


class Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class DeclaredInputBody(Body):
    name: str
    accepts: list[TypeRef] = Field(
        description="One or more data types: it takes a value of any of them."
    )
    required: bool
    default: JsonValue = Field(description="The step's default; `null` if it has none.")
    label: str
    description: str
    constraints: dict[str, JsonValue] = Field(
        default_factory=dict,
        description="What a tool parameter declares of its value, as JSON Schema keywords: "
        "`minimum` and `maximum`, `pattern`, or `enum`, the values to pick from; empty for "
        "an input that is no tool parameter.",
    )

    @classmethod
    def of(cls, declaration: InputDeclaration) -> Self:
        return cls(
            name=declaration.name,
            accepts=list(declaration.accepts),
            required=declaration.required,
            default=declaration.default,
            label=declaration.label,
            description=declaration.description,
            constraints=parameter_constraints(declaration.parameter),
        )


class DeclaredWorkflowInputBody(DeclaredInputBody):
    destination: str = Field(
        description="`<flat step key>.<step input>`: the step input it fills; the input "
        "name is after the last dot."
    )
    binding: Literal["subject", "corpus", "source_version"] | None = Field(
        default=None,
        description="A context input's Thread binding: what the start binds to fill it, "
        "such as `subject`, the document or entries the Run works on (F99); `null` for an "
        "input a value fills.",
    )

    @classmethod
    def of_workflow(
        cls,
        declaration: WorkflowInputDeclaration,
        binding: Literal["subject", "corpus", "source_version"] | None = None,
    ) -> Self:
        return cls(
            **DeclaredInputBody.of(declaration).model_dump(),
            destination=declaration.destination,
            binding=binding,
        )


class DeclaredOutputBody(Body):
    name: str
    produces: list[TypeRef] = Field(description="One or more data types: it gives one of them.")

    @classmethod
    def of(cls, declaration: OutputDeclaration) -> Self:
        return cls(name=declaration.name, produces=list(declaration.produces))


class DisabledReasonBody(Body):
    code: DisabledCode
    input: str | None
    accepts: list[TypeRef]
    source: ValueSource | None = Field(
        default=None, description="For `invalid_value`: where the value came from."
    )

    @classmethod
    def of(cls, reason: DisabledReason) -> Self:
        return cls(
            code=reason.code, input=reason.input, accepts=list(reason.accepts), source=reason.source
        )


class ResolvedViewBody(Body):
    target: str = Field(description="The class the view was built for.")
    via: PresentationVia = Field(
        description="`own`: built for the type; `ancestor`: a nearer class's; `base`: its base "
        "type's. A view of an ancestor never widens what the input accepts."
    )
    tied: list[str] = Field(
        description="The ancestors with a view that tied, when the base's view or a "
        "preference settled it."
    )

    @classmethod
    def of(cls, resolved: ResolvedPresentation | None) -> Self | None:
        """`None` where no view applies; `view` is the subclass's, by operation."""
        return None if resolved is None else cls.resolved(resolved)

    @classmethod
    def resolved(cls, resolved: ResolvedPresentation) -> Self:
        return cls.model_validate(
            {
                "view": resolved.presentation.view,
                "target": resolved.presentation.target,
                "via": resolved.via,
                "tied": list(resolved.tied),
            }
        )


class EditViewBody(ResolvedViewBody):
    view: EditView = Field(description="The field a value is entered in.")


class PickViewBody(ResolvedViewBody):
    view: PickView = Field(description="The control a value is chosen with.")


class InspectViewBody(ResolvedViewBody):
    view: InspectView = Field(description="How a card shows what fills the input.")


class ShowViewBody(ResolvedViewBody):
    view: ItemViewer = Field(description="The viewer an item version's page shows it in.")


class TypePresentationBody(Body):
    """How a value of one accepted type is entered, chosen and shown (ADR-0032 D8): module B
    decides by the type's lineage in the pinned closure; `null` where no view applies."""

    type: str
    edit: EditViewBody | None
    pick: PickViewBody | None
    inspect: InspectViewBody | None

    @classmethod
    def of(cls, presentation: TypePresentation) -> Self:
        return cls(
            type=presentation.type,
            edit=EditViewBody.of(presentation.edit),
            pick=PickViewBody.of(presentation.pick),
            inspect=InspectViewBody.of(presentation.inspect),
        )


class WireBody(Body):
    step_key: str = Field(description="The flat key of the earlier step.")
    part: str = Field(description="Its output part.")


class PlannedInputBody(DeclaredInputBody):
    value_source: ValueSource = Field(
        description="`wired_output`: the wired step's output fills it; `handed_on`: the wired "
        "review was passed over and hands on, unreviewed, the output it reviewed; "
        "`wired_pending`: the wired step fills it when it runs; a default when it ran and gave "
        "nothing."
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
    takes_item: bool = Field(
        description="It takes a value and one item version: a version reference picked from "
        "the library fills it, and the server reads the item it names (F38)."
    )
    takes_annotation_set: bool = Field(
        default=False,
        description="It takes a value and annotations: a picked annotation set's version "
        "reference fills it, and the server reads its annotations if the set fits (#230).",
    )
    presentations: list[TypePresentationBody] = Field(
        default_factory=list,
        description="How each accepted type's value is entered, chosen and shown, in the "
        "order of `accepts`.",
    )
    item_kinds: list[ProjectItemKind] = Field(
        default_factory=list,
        description="With `takes_item`: the item kinds whose versions may fill it. A "
        "version of a project subtype is checked on the version when the step runs.",
    )
    asks_person: bool = Field(
        description="With what has run and this run's values, a person gives it: it is "
        "required, a value fills it, and nothing else does."
    )
    asks_entry: bool = Field(
        description="With what has run, a person picks the entry it reads: it takes a corpus "
        "entry, not a value, and nothing fills it, as the Thread works on none."
    )

    @classmethod
    def of_planned(cls, planned: PlannedInput, language: str | None) -> Self:
        """`language`: the label in it, where the input's step has one."""
        declaration = planned.declaration
        fields = DeclaredInputBody.of(declaration).model_dump()
        label = translated_label(
            declaration.name, declaration.label, planned.translations, language
        )
        wire = planned.wired_from
        return cls(
            **{**fields, "default": planned.default, "label": label},
            value_source=planned.source,
            value=planned.value,
            wired_from=None if wire is None else WireBody(step_key=wire[0], part=wire[1]),
            takes_value=planned.takes_value,
            takes_item=planned.takes_item,
            takes_annotation_set=planned.takes_annotation_set,
            presentations=[TypePresentationBody.of(shown) for shown in planned.presentations],
            item_kinds=list(planned.item_kinds),
            asks_person=planned.asks_person,
            asks_entry=planned.asks_entry,
        )


class AskedInputBody(PlannedInputBody):
    step_key: str = Field(description="The step the value goes to.")
    destination: str = Field(description="`<flat step key>.<input>`: where a value for it goes.")

    @classmethod
    def of_asked(cls, asked: AskedInput, language: str | None) -> Self:
        return cls(
            **PlannedInputBody.of_planned(asked.input, language).model_dump(),
            step_key=asked.step_key,
            destination=asked.destination,
        )


class LlmRequirementsBody(Body):
    """What an agent step needs of the LLM it runs with (F106): who carries it out, not an
    input. The Thread's settings choose the route (`dmwp:runsWith`); the step only says what
    it needs."""

    route_type: str = Field(description="What it runs with: the range of `dmwp:runsWith`.")
    requirements: list[CapabilityRequirement] = Field(
        description="What the route's LLM must offer (`dmwp:requiresCapability`, CAP-5)."
    )
    route_pick: PickViewBody | None = Field(
        description="How the route is chosen (ADR-0032 D8); `null` where no picker shows it."
    )

    @classmethod
    def of(cls, llm_requirements: LlmRequirements) -> Self:
        return cls(
            route_type=ROUTE_TYPE,
            requirements=list(llm_requirements.requirements),
            route_pick=PickViewBody.of(route_pick()),
        )


class StepPlanBody(Body):
    step_key: str
    name: str
    step_kind: StepKind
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
    llm_requirements: LlmRequirementsBody | None = Field(
        default=None,
        description="What an agent step needs of its LLM; `null` for other steps.",
    )
    needs_person: bool = Field(
        description="By its placement alone, before anything ran: a person gives one of its "
        "inputs, or answers it (a person step's response, a talk step's request). Whatever "
        "has run, so a step keeps it while a run fills its inputs."
    )
    uses_llm: bool | None = Field(
        description="An LLM carries out part of it: an agent or talk step, or a tool step "
        "whose tool's contract says so; an embedding model is no LLM. `null` while its tool "
        "doesn't resolve."
    )

    @classmethod
    def of(cls, plan: StepPlan, language: str | None) -> Self:
        """`language`: the inputs' labels in it, where their step has them."""
        return cls(
            step_key=plan.key,
            name=plan.name,
            step_kind=plan.step_kind,
            ready=plan.ready,
            waits_for=list(plan.waits_for),
            reasons=[DisabledReasonBody.of(reason) for reason in plan.reasons],
            inputs=[PlannedInputBody.of_planned(item, language) for item in plan.inputs],
            asked=[AskedInputBody.of_asked(item, language) for item in plan.asked],
            prompt=plan.prompt,
            llm_requirements=None
            if plan.llm_requirements is None
            else LlmRequirementsBody.of(plan.llm_requirements),
            needs_person=plan.needs_person,
            uses_llm=plan.uses_llm,
        )
