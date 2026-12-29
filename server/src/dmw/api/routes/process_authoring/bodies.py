"""Request and response bodies of process authoring: definition validation and the step
catalogue (authoring-ui AU-3, AU-9)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Self

from pydantic import BaseModel, ConfigDict, Field, JsonValue

from dmw.api.routes.content.project_content.declaration_bodies import StepPlanBody
from dmw.api.routes.content.reviews.merge_block_bodies import ShapeViolationsBody
from dmw.content.public.process import (
    SELECTOR_MODELS,
    InputFill,
    ModelUse,
    RuleCode,
    SelectorKind,
    ToolContent,
    ToolInput,
    ToolParameter,
    ToolResource,
    ValueKind,
    WorkflowInputDeclaration,
)

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.content.public.process import (
        CatalogueBuiltinTool,
        CatalogueCompactionMethod,
        CatalogueSelectorVersion,
        CatalogueTool,
        DefinitionProblem,
        StepCatalogueListing,
    )
    from dmw.content.public.reviews import ShapeViolations
    from dmw.content.public.services import DraftWorkflow


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class DefinitionValidationBody(_Body):
    content: JsonValue = Field(
        description="The item content as a change set takes it, with its `kind` (`prompt`, "
        "`label_list`, `step`, `workflow`, `tool`, `skill`, `artifact`, …)."
    )
    item_id: str | None = Field(
        default=None,
        min_length=36,
        max_length=36,
        description="The item the content would replace; null for a new item.",
    )
    check_shapes: bool = Field(
        default=False,
        description="Also run the review's process shapes on the draft, if it has no "
        "problems: the violations a merge would block, and those `main` already has.",
    )


class DefinitionProblemBody(_Body):
    path: str = Field(description="Where the problem is, such as `content.placeholders.text`.")
    message: str
    check: str | None = Field(
        default=None,
        description="The field check that failed, by its validator's name, such as `missing`, "
        "`too_short` or `string_pattern_mismatch`, for a form to say in the reader's language; "
        "null for a rule, which `message` says in a sentence.",
    )
    limit: int | None = Field(
        default=None, description="A length check's bound: the least or most characters or entries."
    )
    rule: RuleCode | None = Field(
        default=None,
        description="A rule a new author meets, by its code, for a form to say in the reader's "
        "language with `values`; null for a field check or any other rule, which `message` says.",
    )
    values: dict[str, str] = Field(
        default_factory=dict,
        description="What the coded rule's sentence names, such as the `input` or `step`.",
    )


class DefinitionValidationResultBody(_Body):
    valid: bool
    problems: list[DefinitionProblemBody]
    shapes: ShapeViolationsBody | None = Field(
        default=None,
        description="With `check_shapes`, for a process item without problems: what the "
        "review's shapes say about it saved on top of `main` (reviews.md R-3).",
    )
    plans: list[StepPlanBody] | None = Field(
        default=None,
        description="For a Workflow draft that parses and flattens: each flat step's plan "
        "before anything ran, as module B plans the saved version, problems or not (WD-1+3 "
        "D-6); null otherwise, when nothing is known about its steps.",
    )
    declared_inputs: list[WorkflowInputDeclaration] | None = Field(
        default=None,
        description="For a Workflow draft that parses and flattens: the inputs it stores once "
        "an editor gives one of them a default (WD-1+3 S4-G1). Each the draft stores whose step "
        "input it still has, as stored; then each input reading the draft would expose that "
        "none of them fills. An editor writes this list as it is and changes only an entry's "
        "`default`; null otherwise.",
    )
    input_fills: dict[str, dict[str, InputFill]] | None = Field(
        default=None,
        description="For a Workflow draft that parses and flattens: what fills each input slot "
        "of each step whose version reads, by step key, then slot: an earlier step's output, "
        "the fork point, a Workflow input, a default, or nothing (`missing`); null otherwise.",
    )

    @classmethod
    def of(
        cls,
        problems: list[DefinitionProblem],
        shapes: ShapeViolations | None = None,
        draft: DraftWorkflow | None = None,
        language: str | None = None,
    ) -> Self:
        """`draft`: a Workflow draft's plans and the inputs it would store; `language`: the
        plans' input labels in it, where the draft's steps have them (P-21)."""
        return cls(
            valid=not problems,
            problems=[
                DefinitionProblemBody(
                    path=problem.path,
                    message=problem.message,
                    check=problem.check,
                    limit=problem.limit,
                    rule=None if problem.rule is None else problem.rule.code,
                    values={} if problem.rule is None else dict(problem.rule.values),
                )
                for problem in problems
            ],
            shapes=ShapeViolationsBody.of_violations(shapes) if shapes is not None else None,
            plans=None
            if draft is None
            else [StepPlanBody.of(plan, language) for plan in draft.plans],
            declared_inputs=None if draft is None else list(draft.declared_inputs),
            input_fills=None
            if draft is None
            else {key: dict(fills) for key, fills in draft.input_fills.items()},
        )


class SelectorVersionBody(_Body):
    version: int
    renders_text: bool
    value_kind: ValueKind | None = Field(
        description="The value it gives a tool input; null if it renders only text."
    )


class SelectorKindBody(_Body):
    kind: SelectorKind
    versions: list[SelectorVersionBody]
    definition_schema: dict[str, JsonValue] = Field(
        description="JSON Schema of the selector as a step definition holds it."
    )


class CompactionMethodBody(_Body):
    method: str
    version: int
    description: str
    parameters_schema: dict[str, JsonValue] = Field(
        description="JSON Schema of the method's `parameters`."
    )

    @classmethod
    def of(cls, method: CatalogueCompactionMethod) -> Self:
        return cls(
            method=method.method,
            version=method.version,
            description=method.description,
            parameters_schema=dict(method.parameters_schema),
        )


@dataclass(frozen=True, slots=True)
class DmwToolWords:
    """A DMW tool's name in the person's language, and what it does."""

    title: str
    description: str


class DmwToolBody(_Body):
    name: str
    title: str = Field(description="Its name as people read it, in the person's language.")
    description: str
    submits: ValueKind | None = Field(
        description="The output part kind the tool submits; null if it only reads."
    )
    resource: ToolResource = Field(description="What the tool reads or writes.")
    writes: bool = Field(description="Whether the tool writes: proposes or submits.")


class ToolInterfaceBody(_Body):
    inputs: dict[str, ToolInput]
    parameters: dict[str, ToolParameter]
    outputs: dict[str, ValueKind]
    model_use: ModelUse


class BuiltinToolBody(_Body):
    reference: str = Field(description="As a tool step names it: `builtin:<name>@<version>`.")
    description: str
    interface: ToolInterfaceBody

    @classmethod
    def of(cls, tool: CatalogueBuiltinTool) -> Self:
        interface = tool.interface
        return cls(
            reference=str(tool.reference),
            description=tool.description,
            interface=ToolInterfaceBody(
                inputs=dict(interface.inputs),
                parameters=dict(interface.parameters),
                outputs=dict(interface.outputs),
                model_use=interface.model_use,
            ),
        )


class StepCatalogueBody(_Body):
    """What steps may name. Lists keep the catalogue's order."""

    selectors: list[SelectorKindBody]
    value_kinds: list[ValueKind]
    compaction_methods: list[CompactionMethodBody]
    dmw_tools: list[DmwToolBody]
    builtin_tools: list[BuiltinToolBody]

    @classmethod
    def of(cls, listing: StepCatalogueListing, tool_words: Mapping[str, DmwToolWords]) -> Self:
        """`tool_words`: each DMW tool's words by its name, from the MCP endpoint."""
        return cls(
            selectors=[
                _selector_kind_body(kind, listing.selector_versions) for kind in SelectorKind
            ],
            value_kinds=list(ValueKind),
            compaction_methods=[
                CompactionMethodBody.of(method) for method in listing.compaction_methods
            ],
            dmw_tools=[_dmw_tool_body(tool, tool_words[tool.name]) for tool in listing.dmw_tools],
            builtin_tools=[BuiltinToolBody.of(tool) for tool in listing.builtin_tools],
        )


def _selector_kind_body(
    kind: SelectorKind, selector_versions: tuple[CatalogueSelectorVersion, ...]
) -> SelectorKindBody:
    return SelectorKindBody(
        kind=kind,
        versions=[
            SelectorVersionBody(
                version=entry.version, value_kind=entry.value_kind, renders_text=entry.renders_text
            )
            for entry in selector_versions
            if entry.kind is kind
        ],
        definition_schema=SELECTOR_MODELS[kind].model_json_schema(),
    )


def _dmw_tool_body(tool: CatalogueTool, words: DmwToolWords) -> DmwToolBody:
    return DmwToolBody(
        name=tool.name,
        title=words.title,
        description=words.description,
        submits=tool.submits,
        resource=tool.resource,
        writes=tool.writes,
    )


MAXIMUM_TOOL_FILE_CHARACTERS = 1_000_000


class ToolFileTextBody(_Body):
    text: str = Field(
        max_length=MAXIMUM_TOOL_FILE_CHARACTERS,
        description="A tool file as it is stored: the `/// dmw-tool` header, then the code.",
    )


class ToolFileReadingBody(_Body):
    content: ToolContent | None = Field(
        description="The tool the file holds, as a change set takes it; null with problems."
    )
    problems: list[str] = Field(
        description="Why the text is no tool file yet, in the file format's own words."
    )


class StarterToolFileBody(_Body):
    text: str = Field(description="The file a new tool starts from, under the item ID asked.")
