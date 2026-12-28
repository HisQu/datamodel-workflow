"""`read_data_type` (mcp-endpoint.md, DMW vocabularies; ADR-0032 D9): one data type as the
Thread's pinned closure has it, so an agent reuses or extends it from the exact versions a
run reads. Module B builds the contract (`type_contracts`); this adapter only carries it."""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, ClassVar, Final, Literal, Self, override

from pydantic import Field, JsonValue

from dmw.accounts import Action
from dmw.api.mcp.tool_framework import (
    CallLine,
    McpToolSchema,
    ToolResult,
    ToolTitle,
    TypedTool,
    found_call_line,
)
from dmw.api.mcp.tools.model import OntologyModuleVersion
from dmw.content.public.process import TypeRef
from dmw.kernel.refs import CollectionVersionRef

if TYPE_CHECKING:
    from dmw.api.mcp.tool_framework import ToolContext
    from dmw.content.public.services import TypeContract, TypeUse
    from dmw.threads import ToolCallLine

DEFAULT_LIMIT: Final = 20
MAXIMUM_LIMIT: Final = 50
_PROPOSING_TOOLS: Final = (
    "Search first: search_dmw_vocabulary, search_ontology_terms, find_process_items.",
    "Check a draft with validate_definition, then propose it with propose_change_set.",
)


class ReadDataTypeInput(McpToolSchema):
    iri: Annotated[str, Field(min_length=1, max_length=2000)]
    limit: Annotated[int, Field(ge=1, le=MAXIMUM_LIMIT)] = DEFAULT_LIMIT
    """At most this many inputs it fills, and this many outputs that give it."""


class LineageClassCard(McpToolSchema):
    iri: str
    label: str | None
    extends: list[str]
    """Every class it extends."""


class TypeUseCard(McpToolSchema):
    kind: Literal["step", "workflow"]
    reference: str
    name: str
    library: str | None
    port: str
    alternatives: list[TypeRef]
    """The port's whole list of types, each with its cardinality and facets."""
    required: bool | None
    has_default: bool | None
    tool: str | None

    @classmethod
    def of(cls, use: TypeUse) -> Self:
        return cls(
            kind=use.kind,
            reference=str(use.reference),
            name=use.name,
            library=None if use.library is None else str(use.library),
            port=use.port,
            alternatives=list(use.alternatives),
            required=use.required,
            has_default=use.has_default,
            tool=use.tool,
        )


class RepresentationCard(McpToolSchema):
    value_kind: str | None
    listed: bool
    parameter_type: str | None
    binding: bool
    """A Thread binding: filled from the Thread, never typed in."""
    segment_type: bool
    holds: bool


class ReadDataTypeOutput(McpToolSchema):
    content_version: str
    """The pinned closure read: this content version and the library versions it pins."""
    core_vocabularies: list[str]
    ontology_modules: list[OntologyModuleVersion]
    iri: str
    status: Literal["usable", "no_single_base", "not_a_data_type", "unknown"]
    defined_in: str | OntologyModuleVersion | None
    term: JsonValue | None
    """Labels, definitions and neighbourhood, or null. Never invent a type that is null."""
    base: str | None
    lineage: list[LineageClassCard]
    """The type and every data type it extends, more specific first: also the order the
    web app tries for a view, the base's last."""
    representation: RepresentationCard | None
    filled_inputs: list[TypeUseCard]
    total_filled_inputs: int
    giving_outputs: list[TypeUseCard]
    total_giving_outputs: int
    extension: list[str]
    """How to propose an extension, after reuse."""


def _output(contract: TypeContract) -> ReadDataTypeOutput:
    held = contract.representation
    declaring_module = next(
        (module for module in contract.modules if str(module) == contract.defined_in), None
    )
    return ReadDataTypeOutput(
        content_version=str(contract.version),
        core_vocabularies=list(contract.core),
        ontology_modules=[OntologyModuleVersion.of(module) for module in contract.modules],
        iri=contract.iri,
        status=contract.status.value,
        defined_in=contract.defined_in
        if declaring_module is None
        else OntologyModuleVersion.of(declaring_module),
        term=contract.term,
        base=None if contract.lineage.base is None else contract.lineage.base.value,
        lineage=[
            LineageClassCard(
                iri=found.iri, label=contract.labels.get(found.iri), extends=sorted(found.extends)
            )
            for found in contract.lineage.classes
        ],
        representation=None
        if held is None
        else RepresentationCard(
            value_kind=None if held.value_kind is None else held.value_kind.value,
            listed=held.listed,
            parameter_type=held.parameter_type,
            binding=held.binding,
            segment_type=held.segment_type,
            holds=held.holds,
        ),
        filled_inputs=[TypeUseCard.of(use) for use in contract.filled_inputs],
        total_filled_inputs=contract.total_filled_inputs,
        giving_outputs=[TypeUseCard.of(use) for use in contract.giving_outputs],
        total_giving_outputs=contract.total_giving_outputs,
        extension=[*contract.extension, *_PROPOSING_TOOLS],
    )


class ReadDataType(TypedTool[ReadDataTypeInput]):
    name: ClassVar[str] = "read_data_type"
    title: ClassVar[ToolTitle] = ToolTitle("Read a data type", "Datentyp lesen")
    description: ClassVar[str] = (
        "Read one data type as this Thread's pinned closure has it (core vocabulary and the "
        "project's and its libraries' ontology modules, exact versions): labels, ancestors, "
        "its base and how values are held, the step and Workflow ports it fills or that give "
        "it (complete alternatives, versions), and how to propose an extension. Use before "
        "reusing or extending a type; read_dmw_term reads the core vocabularies alone."
    )
    action: ClassVar[Action | None] = Action.READ_PROJECT
    call_line: ClassVar[CallLine | None] = CallLine(
        en="Read data type {iri} → {outcome}",
        de="Datentyp {iri} gelesen → {outcome}",
    )

    @override
    def summarize(
        self, arguments: dict[str, JsonValue], result_summary: dict[str, JsonValue]
    ) -> ToolCallLine | None:
        if self.call_line is None:
            return None
        return found_call_line(self.call_line, arguments, result_summary)

    @property
    @override
    def input_model(self) -> type[ReadDataTypeInput]:
        return ReadDataTypeInput

    @property
    @override
    def output_model(self) -> type[McpToolSchema]:
        return ReadDataTypeOutput

    @override
    async def run(self, context: ToolContext, arguments: ReadDataTypeInput) -> ToolResult:
        version = CollectionVersionRef.parse(context.loaded.view.bindings.content_version)
        contract = await context.content.type_contracts.contract(
            version, arguments.iri, limit=arguments.limit
        )
        output = _output(contract)
        return ToolResult(
            output=output,
            recorded_arguments=arguments.model_dump(mode="json"),
            result_summary={
                "found": contract.term is not None,
                "status": contract.status.value,
                "filled_inputs": contract.total_filled_inputs,
                "giving_outputs": contract.total_giving_outputs,
            },
            references_read=(
                str(version),
                *contract.core,
                *(module.reference for module in output.ontology_modules),
                *(use.reference for use in output.filled_inputs),
                *(use.reference for use in output.giving_outputs),
            ),
        )
