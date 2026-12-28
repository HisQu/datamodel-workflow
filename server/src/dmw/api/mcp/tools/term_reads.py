"""`read_term_cards`, `find_term_usage` and `list_ontology_modules` (processes.md P-11): what
the `ontology-lookup` skill asks the ontology for, step by step, at the Thread's model version.
The modules' versions come from the modules and their pins, never from a guideline's text
(Daniel's D-4, issue #247)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, ClassVar, Final, override

from pydantic import Field, JsonValue

from dmw.accounts import Action
from dmw.api.mcp.tool_framework import CallLine, McpToolSchema, ToolResult, ToolTitle, TypedTool
from dmw.api.mcp.tools.model import OntologyModuleVersion
from dmw.kernel.refs import CollectionVersionRef
from dmw.kernel.remote_addresses import public_remote

if TYPE_CHECKING:
    from dmw.api.mcp.tool_framework import ToolContext

MAXIMUM_CARD_IRIS: Final = 50
MAXIMUM_ANNOTATION_PROPERTIES: Final = 20

IriText = Annotated[str, Field(min_length=1, max_length=2000)]


def _content_version(context: ToolContext) -> CollectionVersionRef:
    return CollectionVersionRef.parse(context.loaded.view.bindings.content_version)


class TermCardsInput(McpToolSchema):
    iris: Annotated[list[IriText], Field(min_length=1, max_length=MAXIMUM_CARD_IRIS)]
    annotation_properties: Annotated[
        list[IriText], Field(default_factory=list, max_length=MAXIMUM_ANNOTATION_PROPERTIES)
    ]
    """Annotation properties each card carries, such as skos:altLabel or an example IRI."""


class TermCardsOutput(McpToolSchema):
    content_version: str
    modules: list[OntologyModuleVersion]
    cards: list[JsonValue]
    """Per term: iri, kind, labels, definition, parents, domain, range, module and the
    values of the requested annotation properties."""
    unknown_iris: list[str]
    """Requested IRIs or CURIEs the version declares no term for: never invent one."""


class ReadTermCards(TypedTool[TermCardsInput]):
    name: ClassVar[str] = "read_term_cards"
    title: ClassVar[ToolTitle] = ToolTitle("Read term cards", "Begriffskarten lesen")
    description: ClassVar[str] = (
        "Read the cards of up to 50 ontology terms by IRI or CURIE at the Thread's model "
        "version; a retired term's card names what replaces it."
    )
    action: ClassVar[Action | None] = Action.READ_PROJECT
    call_line: ClassVar[CallLine | None] = CallLine(
        en="Read term cards → {cards:card|cards}, {unknown:unknown term|unknown terms}",
        de=(
            "Begriffskarten gelesen → {cards:Karte|Karten}, "
            "{unknown:unbekannter Begriff|unbekannte Begriffe}"
        ),
    )

    @property
    @override
    def input_model(self) -> type[TermCardsInput]:
        return TermCardsInput

    @property
    @override
    def output_model(self) -> type[McpToolSchema]:
        return TermCardsOutput

    @override
    async def run(self, context: ToolContext, arguments: TermCardsInput) -> ToolResult:
        version = _content_version(context)
        cards = await context.content.ontology.term_cards(
            version, arguments.iris, annotation_properties=arguments.annotation_properties
        )
        modules = [str(module) for module in cards.modules_read]
        return ToolResult(
            output=TermCardsOutput(
                content_version=str(version),
                modules=[OntologyModuleVersion.of(module) for module in cards.modules_read],
                cards=[OntologyModuleVersion.in_card(card) for card in cards.cards],
                unknown_iris=list(cards.unknown_iris),
            ),
            recorded_arguments={
                "iris": list(arguments.iris),
                "annotation_properties": list(arguments.annotation_properties),
            },
            result_summary={"cards": len(cards.cards), "unknown": len(cards.unknown_iris)},
            references_read=(str(version), *modules),
        )


class TermUsageInput(McpToolSchema):
    iri: IriText


class UsingItem(McpToolSchema):
    kind: str
    item_id: str
    name: str
    reference: str
    via: dict[str, OntologyModuleVersion]
    """For steps and Workflows: the pinned version that names the term."""


class TermUsageOutput(McpToolSchema):
    content_version: str
    iri: str
    domain_of: list[str]
    """Properties whose domain is the term."""
    range_of: list[str]
    """Properties whose range is the term."""
    subclasses: list[str]
    items: list[UsingItem]
    """Shapes, competency questions, examples, label lists and process items naming it."""


class FindTermUsage(TypedTool[TermUsageInput]):
    name: ClassVar[str] = "find_term_usage"
    title: ClassVar[ToolTitle] = ToolTitle(
        "Find where a term is used", "Verwendung eines Begriffs finden"
    )
    description: ClassVar[str] = (
        "Find where an ontology term is used: properties, subclasses, shapes, questions, "
        "examples and label lists."
    )
    action: ClassVar[Action | None] = Action.READ_PROJECT
    call_line: ClassVar[CallLine | None] = CallLine(
        en=(
            "Looked for uses of {iri} → {properties:property|properties}, "
            "{subclasses:subclass|subclasses}, {items:item|items}"
        ),
        de=(
            "Verwendungen von {iri} gesucht → {properties:Eigenschaft|Eigenschaften}, "
            "{subclasses:Unterklasse|Unterklassen}, {items:Element|Elemente}"
        ),
    )

    @property
    @override
    def input_model(self) -> type[TermUsageInput]:
        return TermUsageInput

    @property
    @override
    def output_model(self) -> type[McpToolSchema]:
        return TermUsageOutput

    @override
    async def run(self, context: ToolContext, arguments: TermUsageInput) -> ToolResult:
        version = _content_version(context)
        usage = await context.content.ontology.term_usage(version, arguments.iri)
        items = [
            UsingItem(
                kind=item_usage.item.kind.value,
                item_id=str(item_usage.item.item_id),
                name=item_usage.item.name,
                reference=str(item_usage.item.reference),
                via={
                    term: OntologyModuleVersion.of(reference)
                    for term, reference in item_usage.via.items()
                },
            )
            for item_usage in usage.usage
        ]
        relations = usage.relations
        return ToolResult(
            output=TermUsageOutput(
                content_version=str(version),
                iri=arguments.iri,
                domain_of=list(relations.domain_of),
                range_of=list(relations.range_of),
                subclasses=list(relations.subclasses),
                items=items,
            ),
            recorded_arguments={"iri": arguments.iri},
            result_summary={
                "properties": len(relations.domain_of) + len(relations.range_of),
                "subclasses": len(relations.subclasses),
                "items": len(items),
            },
            references_read=(str(version), *(item.reference for item in items)),
        )


class ListOntologyModulesInput(McpToolSchema):
    pass


class UpstreamPin(McpToolSchema):
    repository: str
    commit: str
    path: str


class ListedModule(McpToolSchema):
    name: str
    module: OntologyModuleVersion
    release: str | None
    """The release the module's own file names (owl:versionInfo): the version to quote."""
    upstream: UpstreamPin | None
    """The upstream file the project pins it to; `None` for a module the project writes."""


class ListOntologyModulesOutput(McpToolSchema):
    content_version: str
    modules: list[ListedModule]


class ListOntologyModules(TypedTool[ListOntologyModulesInput]):
    name: ClassVar[str] = "list_ontology_modules"
    title: ClassVar[ToolTitle] = ToolTitle(
        "List the data model's modules", "Module des Datenmodells auflisten"
    )
    description: ClassVar[str] = (
        "List the ontology modules at the Thread's model version: each one's release as its "
        "own file names it, and the upstream file it is pinned to. Quote these versions, "
        "not versions a guideline's text names."
    )
    action: ClassVar[Action | None] = Action.READ_PROJECT
    call_line: ClassVar[CallLine | None] = CallLine(
        en="Listed the ontology modules → {modules:module|modules}",
        de="Ontologiemodule aufgelistet → {modules:Modul|Module}",
    )

    @property
    @override
    def input_model(self) -> type[ListOntologyModulesInput]:
        return ListOntologyModulesInput

    @property
    @override
    def output_model(self) -> type[McpToolSchema]:
        return ListOntologyModulesOutput

    @override
    async def run(self, context: ToolContext, arguments: ListOntologyModulesInput) -> ToolResult:
        version = _content_version(context)
        listing = await context.content.ontology.terms(
            version, term_kinds=frozenset(), modules=None
        )
        pins = await context.content.term_alignments.upstream_pins(version)
        modules: list[ListedModule] = []
        for module in listing.modules:
            pin = None if pins is None else pins.pin_of(str(module.reference.item_id))
            modules.append(
                ListedModule(
                    name=module.name,
                    module=OntologyModuleVersion.of(module.reference),
                    release=module.release,
                    upstream=None
                    if pin is None
                    else UpstreamPin(
                        repository=public_remote(pin.repository), commit=pin.commit, path=pin.path
                    ),
                )
            )
        return ToolResult(
            output=ListOntologyModulesOutput(content_version=str(version), modules=modules),
            recorded_arguments={},
            result_summary={"modules": len(modules)},
            references_read=(str(version), *(str(module) for module in listing.modules_read)),
        )
