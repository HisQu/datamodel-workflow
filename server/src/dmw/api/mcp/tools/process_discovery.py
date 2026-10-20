"""Reuse-first process discovery over the same projection used by authoring forms."""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, ClassVar, Self, override

from pydantic import Field, JsonValue

from dmw.accounts import Action
from dmw.api.mcp.tool_framework import ToolModel, ToolResult, TypedTool
from dmw.content import ProjectItemKind  # noqa: TC001 - Pydantic resolves tool schemas at runtime
from dmw.kernel.refs import CollectionVersionRef

if TYPE_CHECKING:
    from dmw.api.mcp.tool_framework import ToolContext
    from dmw.content import ProcessUsage, RankedItem


class ProcessSearchHit(ToolModel):
    kind: ProjectItemKind
    item_id: str
    name: str
    description: str
    version: str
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


class FindProcessItemsInput(ToolModel):
    query: Annotated[str, Field(min_length=1, max_length=2000)]
    kinds: list[ProjectItemKind] | None = None
    limit: Annotated[int, Field(ge=1, le=100)] = 10


class FindProcessItemsOutput(ToolModel):
    content_version: str
    items: list[ProcessSearchHit]


class FindProcessItems(TypedTool[FindProcessItemsInput]):
    name: ClassVar[str] = "find_process_items"
    description: ClassVar[str] = (
        "Before creating a process item, search for reusable steps, sub-Workflows, tools, "
        "skills, artifacts, prompts and label lists. Lexically ranked at the Thread's "
        "model version; returns pinned versions, descriptions and interfaces (step inputs, "
        "outputs, propose targets, tools and skills; Workflow steps and exports; tool runtime "
        "and declared inputs/outputs). Read promising hits and reuse or extend them first."
    )
    action: ClassVar[Action | None] = Action.READ_PROJECT

    @property
    @override
    def input_model(self) -> type[FindProcessItemsInput]:
        return FindProcessItemsInput

    @property
    @override
    def output_model(self) -> type[ToolModel]:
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


class ItemUsagesInput(ToolModel):
    ref: Annotated[str, Field(min_length=36, max_length=200)]
    """Bare item ID (all pinned versions) or exact `<item id>@<blob id>`."""


class ProcessUsageBody(ToolModel):
    kind: ProjectItemKind
    name: str
    reference: str
    target: str
    path: str

    @classmethod
    def of(cls, usage: ProcessUsage) -> Self:
        return cls(
            kind=usage.item.kind,
            name=usage.item.name,
            reference=str(usage.item.reference),
            target=usage.target,
            path=usage.path,
        )


class ItemUsagesOutput(ToolModel):
    content_version: str
    usages: list[ProcessUsageBody]


class ItemUsages(TypedTool[ItemUsagesInput]):
    name: ClassVar[str] = "item_usages"
    description: ClassVar[str] = (
        "Before extending or replacing an item, see which steps, Workflows, skills and "
        "other process definitions pin or bind it at the Thread's model version. Pass "
        "a bare item ID for all pinned versions, or an exact item@blob for one version. "
        "Each usage names the consuming item's version, the bound target version and field."
    )
    action: ClassVar[Action | None] = Action.READ_PROJECT

    @property
    @override
    def input_model(self) -> type[ItemUsagesInput]:
        return ItemUsagesInput

    @property
    @override
    def output_model(self) -> type[ToolModel]:
        return ItemUsagesOutput

    @override
    async def run(self, context: ToolContext, arguments: ItemUsagesInput) -> ToolResult:
        version = CollectionVersionRef.parse(context.loaded.view.bindings.content_version)
        usages = await context.content.process_discovery.usages(version, arguments.ref)
        return ToolResult(
            output=ItemUsagesOutput(
                content_version=str(version),
                usages=[ProcessUsageBody.of(use) for use in usages],
            ),
            recorded_arguments={"ref": arguments.ref},
            result_summary={"usages": len(usages)},
            references_read=(str(version), *(str(use.item.reference) for use in usages)),
        )
