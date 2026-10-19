"""Request and response bodies of a project's content: items, edits and model versions.

Item content travels as the content module's own validated models (`ItemContent`), as the
segmentation configuration does for corpora. References are in their canonical text forms.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field

from dmw.content import (
    CompetencyQuestionContent,
    CompetencyQuestionVersion,
    CreateItem,
    ItemContent,
    ProjectItemKind,
    RemoveItem,
    ReplaceItem,
)
from dmw.kernel.checks import InferenceMode
from dmw.kernel.ids import ItemId

if TYPE_CHECKING:
    from dmw.content import (
        CollectionRecord,
        ItemEdit,
        ProjectItemListing,
        ProjectItemVersion,
    )
    from dmw.kernel.refs import CollectionVersionRef


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class CreateItemBody(_Body):
    operation: Literal["create"]
    content: ItemContent

    def to_edit(self) -> ItemEdit:
        return CreateItem(content=self.content)


class ReplaceItemBody(_Body):
    operation: Literal["replace"]
    item_id: str
    content: ItemContent

    def to_edit(self) -> ItemEdit:
        return ReplaceItem(item_id=ItemId.parse(self.item_id), content=self.content)


class RemoveItemBody(_Body):
    operation: Literal["remove"]
    kind: ProjectItemKind
    item_id: str

    def to_edit(self) -> ItemEdit:
        return RemoveItem(kind=self.kind, item_id=ItemId.parse(self.item_id))


type ItemEditBody = Annotated[
    CreateItemBody | ReplaceItemBody | RemoveItemBody, Field(discriminator="operation")
]


class ProjectContentBody(_Body):
    collection_id: str
    project_id: str
    latest_version: str = Field(
        description="Model version reference: <collection id>@<commit> of main."
    )

    @classmethod
    def of(cls, record: CollectionRecord, latest_version: CollectionVersionRef) -> Self:
        return cls(
            collection_id=str(record.collection_id),
            project_id=str(record.project_id),
            latest_version=str(latest_version),
        )


class ProjectItemEntryBody(_Body):
    kind: ProjectItemKind
    item_id: str
    name: str
    reference: str


class ProjectItemListingBody(_Body):
    version: str
    total_item_count: int
    items: list[ProjectItemEntryBody]

    @classmethod
    def of(cls, listing: ProjectItemListing) -> Self:
        return cls(
            version=str(listing.version),
            total_item_count=listing.total_item_count,
            items=[
                ProjectItemEntryBody(
                    kind=entry.kind,
                    item_id=str(entry.item_id),
                    name=entry.name,
                    reference=str(entry.reference),
                )
                for entry in listing.items
            ],
        )


class RdfItemBody(_Body):
    inference: InferenceMode | None = Field(description="Shapes only: what their checks see.")
    turtle: str = Field(description="The stored file: canonical Turtle with its header.")
    triple_count: int


class ItemVersionBody(_Body):
    reference: str
    kind: ProjectItemKind
    name: str
    rdf: RdfItemBody | None = Field(description="Set for ontology modules and shapes.")
    competency_question: CompetencyQuestionContent | None = Field(
        description="Set for competency questions."
    )

    @classmethod
    def of(cls, item_version: ProjectItemVersion) -> Self:
        if isinstance(item_version, CompetencyQuestionVersion):
            return cls(
                reference=str(item_version.reference),
                kind=ProjectItemKind.COMPETENCY_QUESTION,
                name=item_version.content.question,
                rdf=None,
                competency_question=item_version.content,
            )
        return cls(
            reference=str(item_version.reference),
            kind=item_version.kind,
            name=item_version.name,
            rdf=RdfItemBody(
                inference=item_version.inference,
                turtle=item_version.turtle,
                triple_count=item_version.triple_count,
            ),
            competency_question=None,
        )
