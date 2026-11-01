"""Request and response bodies of a project's content: items, edits and model versions.

Item content travels as the content module's own validated models (`ItemContent`), as the
segmentation configuration does for corpora. References are in their canonical text forms.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field

from dmw.content.public.process import (
    ArtifactContent,
    CapabilityOverridesContent,
    HumanStepDefinition,
    InputSlot,
    LabelListContent,
    PromptContent,
    SkillContent,
    StepContent,
    ToolContent,
    ValueKind,
    WorkflowContent,
    translated,
)
from dmw.content.public.project import (
    CarriedCopy,
    CarryCopies,
    CompetencyQuestionContent,
    CompetencyQuestionVersion,
    CreateItem,
    DeriveItem,
    FewShotExampleContent,
    FewShotExampleVersion,
    ItemContent,
    PatchRdfItem,
    ProcessItemVersion,
    ProjectItemKind,
    RemoveItem,
    ReplaceItem,
)
from dmw.kernel.checks import InferenceMode
from dmw.kernel.ids import ItemId
from dmw.kernel.reference_texts import GitObjectIdText, VersionRefText
from dmw.kernel.refs import GitObjectId, VersionRef

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.content.public.project import (
        ItemEdit,
        ProjectEdit,
        ProjectItemListing,
        ProjectItemVersion,
    )
    from dmw.content.public.versioning import CollectionRecord
    from dmw.kernel.refs import CollectionVersionRef


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class CreateItemBody(_Body):
    """A new item with this content."""

    operation: Literal["create"]
    content: ItemContent
    item_id: str | None = Field(
        default=None,
        description="An item ID the caller chose, so a definition in the same commit can pin "
        "the item (reviews.md R-8); it must be new. Omit it to get a generated one.",
    )

    def to_edit(self) -> ItemEdit:
        return CreateItem(
            content=self.content,
            item_id=ItemId.parse(self.item_id) if self.item_id is not None else None,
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

    def to_edit(self) -> DeriveItem:
        return DeriveItem(
            source=VersionRef.parse(self.source),
            content=self.content,
            within=VersionRef.parse(self.within) if self.within is not None else None,
            item_id=ItemId.parse(self.item_id) if self.item_id is not None else None,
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
    (WD-1+3 D-8b, built provisionally, awaiting acceptance). The Workflow editor sends it;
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

type ProcessDefinitionBody = Annotated[
    PromptContent
    | LabelListContent
    | StepContent
    | WorkflowContent
    | ToolContent
    | SkillContent
    | ArtifactContent
    | CapabilityOverridesContent,
    Field(discriminator="kind"),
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


class ItemMadeByBody(_Body):
    """Where an artifact version came from: the merged change set that brought it, and
    the Workflow and Thread its origin names (processes.md P-13)."""

    change_set_id: str
    thread: str | None
    workflow: str | None = Field(description="The Workflow version the Thread followed.")
    origin_entries: list[str] = Field(description="`<thread id>#<entry number>` each.")


class StepPortsBody(_Body):
    """What a step version takes and gives in a Workflow (W-6): what an editor binds."""

    inputs: dict[str, InputSlot]
    outputs: dict[str, list[ValueKind]] | None = Field(
        description="Each output part with the value kinds it may hold, its response's and its "
        "tool's included; null while its tool does not read."
    )

    @classmethod
    def of(cls, step: StepContent, parts: Mapping[str, frozenset[ValueKind]] | None) -> Self:
        return cls(
            inputs=dict(step.definition.slots()),
            outputs=None
            if parts is None
            else {name: sorted(kinds) for name, kinds in parts.items()},
        )


class ItemVersionBody(_Body):
    reference: str
    kind: ProjectItemKind
    name: str = Field(
        description="Its name, a Workflow's or step's in the person's language where it has one "
        "(`Accept-Language`, processes.md P-21); `definition` keeps its own words."
    )
    description: str | None = Field(
        default=None,
        description="A Workflow's or step's description, in the person's language where it has one "
        "(P-21); null for other items.",
    )
    instructions: str | None = Field(
        default=None, description="Person-step instructions in the viewer's language (P-21)."
    )
    choice_labels: dict[str, str] | None = Field(
        default=None,
        description="Person-step choice labels by response key, in the viewer's language (P-21).",
    )
    rdf: RdfItemBody | None = Field(description="Set for ontology modules and shapes.")
    competency_question: CompetencyQuestionContent | None = Field(
        description="Set for competency questions."
    )
    few_shot_example: FewShotExampleContent | None = Field(
        default=None, description="Set for few-shot examples; the output in canonical Turtle."
    )
    definition: ProcessDefinitionBody | None = Field(
        description="Set for prompts, label lists, steps, Workflows, tools, skills and artifacts."
    )
    made_by: ItemMadeByBody | None = Field(
        default=None,
        description="Artifacts only: the change set, Thread and Workflow that made this "
        "version; null if it was not merged from a Thread.",
    )
    ports: StepPortsBody | None = Field(default=None, description="Steps only.")

    @classmethod
    def of(cls, item_version: ProjectItemVersion, language: str | None) -> Self:
        if isinstance(item_version, CompetencyQuestionVersion):
            return cls(
                reference=str(item_version.reference),
                kind=ProjectItemKind.COMPETENCY_QUESTION,
                name=item_version.content.question,
                rdf=None,
                competency_question=item_version.content,
                definition=None,
            )
        if isinstance(item_version, FewShotExampleVersion):
            return cls(
                reference=str(item_version.reference),
                kind=ProjectItemKind.FEW_SHOT_EXAMPLE,
                name=item_version.content.name,
                rdf=None,
                competency_question=None,
                few_shot_example=item_version.content,
                definition=None,
            )
        if isinstance(item_version, ProcessItemVersion):
            content = item_version.content
            name, description, instructions, choice_labels, _ = (
                translated(
                    content.name,
                    content.description,
                    content.translations,
                    language,
                    content.definition.instructions
                    if isinstance(content, StepContent)
                    and isinstance(content.definition, HumanStepDefinition)
                    else None,
                )
                if isinstance(content, (WorkflowContent, StepContent, ToolContent))
                else (content.name, None, None, None, None)
            )
            return cls(
                reference=str(item_version.reference),
                kind=item_version.kind,
                name=name,
                description=description,
                instructions=instructions,
                choice_labels=choice_labels,
                rdf=None,
                competency_question=None,
                definition=content,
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
            definition=None,
        )
