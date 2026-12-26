"""The edits of a change set as JSON (D-8, mcp-endpoint.md, Tools): one shape for the HTTP
routes, an agent's `propose_change_set` and a tool step's staged edits. Each body turns into
the edit it names (`edit_operations.py`). Item content travels as the content module's own
validated models (`ItemContent`); references are in their canonical text forms.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from dmw.content.project.edit_operations import (
    CarriedCopy,
    CarryCopies,
    CreateItem,
    DeriveItem,
    PatchRdfItem,
    RemoveItem,
    ReplaceItem,
    SaveIntent,
)
from dmw.content.project.item_contents import ItemContent
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.kernel.ids import ItemId
from dmw.kernel.reference_texts import GitObjectIdText, VersionRefText
from dmw.kernel.refs import GitObjectId, VersionRef

if TYPE_CHECKING:
    from dmw.content.project.edit_operations import ItemEdit, ProjectEdit


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


_INTENT_DESCRIPTION = (
    "For a Workflow whose name one of the project's own Workflows holds: `continue` saves it as "
    "that Workflow's next version; `new` asks for a new Workflow, and the commit is refused with "
    "`definition_invalid`, rule `workflow_name_held`, naming that Workflow. Other kinds "
    "ignore it, but for `derive`: a copy saved as `new` that is held already is refused with "
    "`content_version_conflict`, unless `based_on` names its version."
)


class CreateItemBody(_Body):
    """A new item with this content."""

    operation: Literal["create"]
    content: ItemContent
    item_id: str | None = Field(
        default=None,
        description="An item ID the caller chose, so a definition in the same commit can pin "
        "the item (reviews.md R-8); it must be new. Omit it to get a generated one.",
    )
    intent: SaveIntent = Field(default=SaveIntent.CONTINUE, description=_INTENT_DESCRIPTION)

    def to_edit(self) -> ItemEdit:
        return CreateItem(
            content=self.content,
            item_id=ItemId.parse(self.item_id) if self.item_id is not None else None,
            intent=self.intent,
        )


_BASED_ON_DESCRIPTION = (
    "The version (blob ID) the edit was made on: the part after `@` of the item's version "
    "reference `<item id>@<blob id>`. If the item has another version where the edits apply, "
    "the commit fails with content_version_conflict and nothing is written."
)


def _blob(text: str | None) -> GitObjectId | None:
    return GitObjectId.parse(text) if text is not None else None


class ReplaceItemBody(_Body):
    """The item's whole content, replaced."""

    operation: Literal["replace"]
    item_id: str
    content: ItemContent
    based_on: GitObjectIdText | None = Field(default=None, description=_BASED_ON_DESCRIPTION)

    def to_edit(self) -> ReplaceItem:
        return ReplaceItem(
            item_id=ItemId.parse(self.item_id), content=self.content, based_on=_blob(self.based_on)
        )


class PatchRdfItemBody(_Body):
    """Triples to add to and remove from an ontology module or shapes graph. The Turtle may
    use the prefixes the item declares; removed blank-node structures are given whole."""

    operation: Literal["patch_rdf"]
    kind: ProjectItemKind
    item_id: str
    based_on: GitObjectIdText = Field(description=_BASED_ON_DESCRIPTION)
    add_turtle: str
    remove_turtle: str

    def to_edit(self) -> ItemEdit:
        return PatchRdfItem(
            kind=self.kind,
            item_id=ItemId.parse(self.item_id),
            based_on=GitObjectId.parse(self.based_on),
            add_turtle=self.add_turtle,
            remove_turtle=self.remove_turtle,
        )


class RemoveItemBody(_Body):
    """The item, removed."""

    operation: Literal["remove"]
    kind: ProjectItemKind
    item_id: str
    based_on: GitObjectIdText | None = Field(default=None, description=_BASED_ON_DESCRIPTION)

    def to_edit(self) -> ItemEdit:
        return RemoveItem(
            kind=self.kind, item_id=ItemId.parse(self.item_id), based_on=_blob(self.based_on)
        )


class DeriveItemBody(_Body):
    """A changed copy of an item version this project runs but does not hold, such as a
    library's: DMW makes the copy and moves each Workflow on the way to `within` to it, and
    the project's `workflows` to the new root (ADR-0037 D7)."""

    operation: Literal["derive"]
    source: VersionRefText = Field(
        description="The exact version you changed: `<item id>@<blob id>`, as you read it."
    )
    content: ItemContent = Field(description="The changed item, of the source's kind.")
    within: VersionRefText | None = Field(
        description="The Workflow version whose uses of `source` change: the one the request is "
        "about, as the person names it or opened it, never the Workflow of the Thread that changes "
        "the process. It must run `source`. `null` makes only the copy, which no Workflow uses yet."
    )
    item_id: str | None = Field(
        default=None,
        description="An item ID the caller chose for the copy, so it can read it back; it "
        "must be new. Omit it to get a generated one.",
    )
    intent: SaveIntent = Field(default=SaveIntent.CONTINUE, description=_INTENT_DESCRIPTION)
    based_on: GitObjectIdText | None = Field(
        default=None, description=f"Of the copy, saved again. {_BASED_ON_DESCRIPTION}"
    )

    def to_edit(self) -> DeriveItem:
        return DeriveItem(
            source=VersionRef.parse(self.source),
            content=self.content,
            within=VersionRef.parse(self.within) if self.within is not None else None,
            item_id=ItemId.parse(self.item_id) if self.item_id is not None else None,
            intent=self.intent,
            based_on=_blob(self.based_on),
        )


class CarriedCopyBody(_Body):
    """A copy saved in this change set while the Workflow was edited."""

    version: VersionRefText = Field(description="The copy's version in this change set.")
    source: VersionRefText = Field(description="The exact version it was copied from.")

    def to_copy(self) -> CarriedCopy:
        return CarriedCopy(
            source=VersionRef.parse(self.source), copy=VersionRef.parse(self.version)
        )


class CarryCopiesBody(_Body):
    """A Workflow's edit with the copies made while editing it: each takes every placement of
    its source inside the Workflow's tree, and each Workflow on the way is replaced or copied
    (WD-1+3 D-8b). The Workflow editor sends it;
    agents derive within a Workflow instead, so their tool doesn't offer it."""

    operation: Literal["carry"]
    edit: Annotated[ReplaceItemBody | DeriveItemBody, Field(discriminator="operation")]
    copies: list[CarriedCopyBody] = Field(min_length=1)
    submitted: dict[str, VersionRefText] = Field(
        description="The draft's placements by key as the editor last saved them, or as it "
        "opened them before any save: a placement changed since is never continued in an "
        "earlier save's copy."
    )

    def to_edit(self) -> ProjectEdit:
        return CarryCopies(
            edit=self.edit.to_edit(),
            copies=tuple(copy.to_copy() for copy in self.copies),
            submitted={key: VersionRef.parse(pin) for key, pin in self.submitted.items()},
        )


type ItemEditBody = Annotated[
    CreateItemBody | ReplaceItemBody | PatchRdfItemBody | RemoveItemBody | DeriveItemBody,
    Field(discriminator="operation"),
]
"""The edits an agent proposes (`propose_change_set`)."""

type ChangeSetEditBody = Annotated[
    CreateItemBody
    | ReplaceItemBody
    | PatchRdfItemBody
    | RemoveItemBody
    | DeriveItemBody
    | CarryCopiesBody,
    Field(discriminator="operation"),
]
"""The edits the change-set routes take: an agent's, and the Workflow editor's carry."""
