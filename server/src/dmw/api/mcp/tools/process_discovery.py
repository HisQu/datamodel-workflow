"""Reuse-first process discovery over the same projection used by authoring forms, and the
process graph (process-governance.md PG-2)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, ClassVar, Final, Self, override

from pydantic import Field, JsonValue

from dmw.accounts import Action
from dmw.api.mcp.tool_framework import CallLine, McpToolSchema, ToolResult, ToolTitle, TypedTool
from dmw.api.mcp.tools.item_names import item_name
from dmw.content.public.process import FloatingItemSelector, PinnedItemSelector
from dmw.content.public.project import ProjectItemKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import CollectionVersionRef

if TYPE_CHECKING:
    from dmw.api.mcp.tool_framework import ToolContext
    from dmw.content.public.process import ProcessUsage, RankedItem


class ProcessSearchHit(McpToolSchema):
    kind: ProjectItemKind
    item_id: str
    name: str
    description: str
    version: str
    """The blob ID alone, as an edit of this version names it in `based_on`."""
    reference: str
    details: dict[str, JsonValue]
    score: float

    @classmethod
    def of(cls, hit: RankedItem) -> Self:
        item = hit.item
        return cls(
            kind=item.kind,
            item_id=str(item.reference.item_id),
            name=item.name,
            description=item.description,
            version=str(item.reference.version),
            reference=str(item.reference),
            details=item.details,
            score=hit.score,
        )


class FindProcessItemsInput(McpToolSchema):
    query: Annotated[str, Field(min_length=1, max_length=2000)]
    kinds: list[ProjectItemKind] | None = None
    limit: Annotated[int, Field(ge=1, le=100)] = 10


class FindProcessItemsOutput(McpToolSchema):
    content_version: str
    items: list[ProcessSearchHit]


class FindProcessItems(TypedTool[FindProcessItemsInput]):
    name: ClassVar[str] = "find_process_items"
    title: ClassVar[ToolTitle] = ToolTitle("Search process items", "Prozesselemente suchen")
    description: ClassVar[str] = (
        "Before creating a process item, search for reusable steps, sub-Workflows, tools, "
        "skills, artifacts, prompts and label lists. Lexically ranked at the Thread's "
        "model version; returns pinned versions, descriptions and interfaces (step inputs, "
        "outputs, propose targets, tools and skills; Workflow steps and exports; tool runtime "
        "and declared inputs/outputs). Read promising hits and reuse or extend them first."
    )
    action: ClassVar[Action | None] = Action.READ_PROJECT
    call_line: ClassVar[CallLine | None] = CallLine(
        en='Searched process items for "{query}" → {items:item|items}',
        de="Prozesselemente nach „{query}“ durchsucht → {items:Element|Elemente}",
    )

    @property
    @override
    def input_model(self) -> type[FindProcessItemsInput]:
        return FindProcessItemsInput

    @property
    @override
    def output_model(self) -> type[McpToolSchema]:
        return FindProcessItemsOutput

    @override
    async def run(self, context: ToolContext, arguments: FindProcessItemsInput) -> ToolResult:
        version = CollectionVersionRef.parse(context.loaded.view.bindings.content_version)
        hits = await context.content.process_discovery.find(
            version,
            arguments.query,
            kinds=arguments.kinds,
            limit=arguments.limit,
        )
        return ToolResult(
            output=FindProcessItemsOutput(
                content_version=str(version),
                items=[ProcessSearchHit.of(hit) for hit in hits],
            ),
            recorded_arguments=arguments.model_dump(mode="json"),
            result_summary={"items": len(hits)},
            references_read=(str(version), *(str(hit.item.reference) for hit in hits)),
        )


class ItemUsagesInput(McpToolSchema):
    ref: Annotated[str, Field(min_length=36, max_length=200)]
    """Bare item ID (all pinned versions) or exact `<item id>@<blob id>`."""


class ProcessUsageBody(McpToolSchema):
    kind: ProjectItemKind
    name: str
    reference: str
    target: str
    path: str
    library: str | None = None
    """The pinned library project the consumer belongs to: derive it, don't replace it."""

    @classmethod
    def of(cls, usage: ProcessUsage) -> Self:
        return cls(
            kind=usage.item.kind,
            name=usage.item.name,
            reference=str(usage.item.reference),
            target=usage.target,
            path=usage.path,
            library=None if usage.library is None else str(usage.library),
        )


class ItemUsagesOutput(McpToolSchema):
    content_version: str
    usages: list[ProcessUsageBody]


class ItemUsages(TypedTool[ItemUsagesInput]):
    name: ClassVar[str] = "item_usages"
    title: ClassVar[ToolTitle] = ToolTitle(
        "Find where a process item is used", "Verwendung eines Prozesselements finden"
    )
    description: ClassVar[str] = (
        "Before extending or replacing an item, see which steps, Workflows, skills and "
        "other process definitions pin or bind it at the Thread's model version, the "
        "project's own and its pinned libraries'. Pass a bare item ID for all pinned "
        "versions, or an exact item@blob for one version. Each usage names the consuming "
        "item's version, the bound target version and field, and the library it belongs "
        "to, if any: a library's consumer is derived, not replaced."
    )
    action: ClassVar[Action | None] = Action.READ_PROJECT
    call_line: ClassVar[CallLine | None] = CallLine(
        en="Looked for uses of {name} → {usages:use|uses}",
        de="Verwendungen von {name} gesucht → {usages:Verwendung|Verwendungen}",
    )

    @property
    @override
    def input_model(self) -> type[ItemUsagesInput]:
        return ItemUsagesInput

    @property
    @override
    def output_model(self) -> type[McpToolSchema]:
        return ItemUsagesOutput

    @override
    async def run(self, context: ToolContext, arguments: ItemUsagesInput) -> ToolResult:
        version = CollectionVersionRef.parse(context.loaded.view.bindings.content_version)
        usages = await context.content.process_discovery.usages(version, arguments.ref)
        selector = (
            PinnedItemSelector(version=arguments.ref)
            if "@" in arguments.ref
            else FloatingItemSelector(item=arguments.ref)
        )
        if isinstance(selector, PinnedItemSelector):
            await context.content.collection_versions.require_in_project(
                context.loaded.thread.project_id, selector.reference
            )
        item = await context.content.process_items.item_value(version, selector)
        return ToolResult(
            output=ItemUsagesOutput(
                content_version=str(version),
                usages=[ProcessUsageBody.of(use) for use in usages],
            ),
            recorded_arguments={"ref": arguments.ref},
            result_summary={
                "usages": len(usages),
                "reference": item.ref,
                "kind": item.kind.value,
                "name": item_name(item.content),
            },
            references_read=(
                str(item.ref),
                str(version),
                *(str(use.item.reference) for use in usages),
            ),
        )


MAXIMUM_GRAPH_CHARACTERS: Final = 120_000
"""About 30,000 tokens: a whole graph above this asks for `about` instead."""


class ReadProcessGraphInput(McpToolSchema):
    about: Annotated[str, Field(min_length=36, max_length=36)] | None = None
    """An item ID: only the triples whose subject or object is that item, one of its
    versions or a node of one (step uses, parameters, bindings)."""


class ReadProcessGraphOutput(McpToolSchema):
    content_version: str
    n_triples: str
    """Canonical N-Triples in the DMW process ontology, the project's pinned library
    versions included (process-governance.md PG-2, PG-5)."""


class ReadProcessGraph(TypedTool[ReadProcessGraphInput]):
    name: ClassVar[str] = "read_process_graph"
    title: ClassVar[ToolTitle] = ToolTitle("Read the process graph", "Prozessgraph lesen")
    description: ClassVar[str] = (
        "Read the process graph of the Thread's model version: every Workflow, step, prompt, "
        "tool, skill, artifact, label list and binding, with those of the libraries the "
        "project pins, as N-Triples in the DMW process ontology. Name an item ID in "
        "`about` to read only the triples about it."
    )
    action: ClassVar[Action | None] = Action.READ_PROJECT
    call_line: ClassVar[CallLine | None] = CallLine(
        en="Read the process graph → {triples:statement|statements}",
        de="Prozessgraph gelesen → {triples:Aussage|Aussagen}",
    )

    @property
    @override
    def input_model(self) -> type[ReadProcessGraphInput]:
        return ReadProcessGraphInput

    @property
    @override
    def output_model(self) -> type[McpToolSchema]:
        return ReadProcessGraphOutput

    @override
    async def run(self, context: ToolContext, arguments: ReadProcessGraphInput) -> ToolResult:
        version = CollectionVersionRef.parse(context.loaded.view.bindings.content_version)
        graph = (await context.content.process_graphs.process_graph(version)).decode()
        if arguments.about is not None:
            item = f"/items/{ItemId.parse(arguments.about)}"
            graph = "".join(
                f"{line}\n"
                for line in graph.splitlines()
                if item in line.split(" ", 3)[0] or item in line.split(" ", 3)[2]
            )
        elif len(graph) > MAXIMUM_GRAPH_CHARACTERS:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "The process graph is too large to read whole; name an item ID in `about`.",
                details={"field": "about", "characters": len(graph)},
            )
        return ToolResult(
            output=ReadProcessGraphOutput(content_version=str(version), n_triples=graph),
            recorded_arguments={"about": arguments.about},
            result_summary={"triples": graph.count("\n")},
            references_read=(str(version),),
        )
