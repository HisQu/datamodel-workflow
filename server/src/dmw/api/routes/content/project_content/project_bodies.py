"""Request and response bodies of a project's content: items and model versions. The edits'
bodies are module B's (`dmw.content.public.project`, `edit_bodies.py`).

Item content travels as the content module's own validated models (`ItemContent`), as the
segmentation configuration does for corpora. References are in their canonical text forms.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, Self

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
    CompetencyQuestionContent,
    CompetencyQuestionVersion,
    DerivationRuleContent,
    DerivationRuleVersion,
    FewShotExampleContent,
    FewShotExampleVersion,
    ProcessItemVersion,
    ProjectItemKind,
)
from dmw.content.public.reviews import shown_artifact
from dmw.kernel.checks import InferenceMode

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.content.public.process import ProcessContent
    from dmw.content.public.project import ProjectItemListing, ProjectItemVersion
    from dmw.content.public.versioning import ChangeSetRecord, CollectionRecord
    from dmw.kernel.refs import CollectionVersionRef


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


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


class ItemProjectsBody(_Body):
    project_ids: list[str] = Field(
        description="The projects the caller may read that show the item version, its own first."
    )
    own_project_id: str | None = Field(
        description="The project that holds the item, where the caller may read it, else `null`: "
        "a form saves its change there, and as a copy anywhere else (audit E3)."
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
    """Where an artifact version came from: the merged change set that brought it, the
    Thread its origin names, and the Workflow that made it (processes.md P-13)."""

    change_set_id: str
    thread: str | None
    workflow: str | None = Field(
        description="The Workflow version that made it, where that is certain and the caller "
        "reads the Thread; else null."
    )
    origin_entries: list[str] = Field(description="`<thread id>#<entry number>` each.")

    @classmethod
    def of(cls, change_set: ChangeSetRecord, workflow: str | None) -> Self:
        entries = change_set.origin.thread_entries if change_set.origin is not None else ()
        return cls(
            change_set_id=str(change_set.change_set_id),
            thread=str(entries[0].thread_id) if entries else None,
            workflow=workflow,
            origin_entries=[str(entry) for entry in entries],
        )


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


class ToolEnvironmentBody(_Body):
    """What a Python tool runs on, as its PEP 723 script block declares it
    (`tool_environments.py`): read from the stored code, never stored apart from it."""

    requires_python: str
    dependencies: list[str] = Field(description="Each `name==version`.")
    exclude_newer: str = Field(
        description="An RFC 3339 time: no package release uploaded later is considered."
    )

    @classmethod
    def of(cls, tool: ToolContent) -> Self | None:
        environment = tool.python_environment()
        if environment is None:
            return None
        return cls(
            requires_python=environment.requires_python,
            dependencies=list(environment.dependencies),
            exclude_newer=environment.exclude_newer,
        )


class ToolPartTextBody(_Body):
    label: str | None = Field(description="Null where the tool gives none: show its name.")
    description: str | None


class LabelTextBody(_Body):
    name: str
    description: str
    guidelines: str


class ToolTextsBody(_Body):
    """What a person reads about a tool's inputs, settings and outputs, by name, in their
    language where the tool has one (`translated_part`)."""

    inputs: dict[str, ToolPartTextBody]
    settings: dict[str, ToolPartTextBody]
    outputs: dict[str, ToolPartTextBody]

    @classmethod
    def of(cls, tool: ToolContent, language: str | None) -> Self:
        texts = tool.part_texts(language)

        def shown(
            parts: Mapping[str, tuple[str | None, str | None]],
        ) -> dict[str, ToolPartTextBody]:
            return {
                name: ToolPartTextBody(label=label, description=description)
                for name, (label, description) in parts.items()
            }

        return cls(
            inputs=shown(texts.inputs),
            settings=shown(texts.settings),
            outputs=shown(texts.outputs),
        )


class ItemHomeBody(_Body):
    """Where an item lives (F63): the project whose content holds it."""

    project_id: str = Field(description="The project whose content holds the item.")
    project_name: str | None = Field(
        description="Its name, as anyone who may read the item may see it; none where the "
        "project no longer exists."
    )
    basis: bool = Field(
        description="The project is DMW's own, which holds the DMW basis every project "
        "inherits (F63)."
    )


def _shown_words(
    content: ProcessContent, language: str | None
) -> tuple[str, str | None, str | None, dict[str, str] | None]:
    """A process item's name, description, person-step instructions and choice labels as a
    person of `language` reads them (P-21)."""
    if isinstance(content, (WorkflowContent, StepContent, ToolContent)):
        name, description, instructions, choice_labels, _ = translated(
            content.name,
            content.description,
            content.translations,
            language,
            content.definition.instructions
            if isinstance(content, StepContent)
            and isinstance(content.definition, HumanStepDefinition)
            else None,
        )
        return name, description, instructions, choice_labels
    if isinstance(content, LabelListContent):
        return *content.shown_texts(language), None, None
    return (content.title if isinstance(content, SkillContent) else content.name), None, None, None


class ItemVersionBody(_Body):
    reference: str
    kind: ProjectItemKind
    name: str = Field(
        description="Its name, a Workflow's, step's, tool's or label list's in the person's "
        "language where it has one "
        "(`Accept-Language`, processes.md P-21); `definition` keeps its own words."
    )
    description: str | None = Field(
        default=None,
        description="A Workflow's, step's, tool's or label list's description, in the person's "
        "language where it has one (P-21); null for other items.",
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
    derivation_rule: DerivationRuleContent | None = Field(
        default=None, description="Set for derivation rules: the query as written (DR-1)."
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
    environment: ToolEnvironmentBody | None = Field(
        default=None,
        description="Python tools only: the environment the code's script block pins, "
        "computed from the code.",
    )
    tool_texts: ToolTextsBody | None = Field(
        default=None, description="Tools only: the texts of what it takes and gives."
    )
    label_texts: dict[str, LabelTextBody] | None = Field(
        default=None,
        description="Label lists only: each label's name, description and guidelines by key, "
        "in the person's language where the list has one (`Accept-Language`, P-21); "
        "`definition` keeps its own words.",
    )
    home: ItemHomeBody | None = Field(
        default=None,
        description="Where it lives: the project holding it, by name, and whether that is the "
        "DMW basis (F63), so a page says whose item it is.",
    )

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
        if isinstance(item_version, DerivationRuleVersion):
            return cls(
                reference=str(item_version.reference),
                kind=ProjectItemKind.DERIVATION_RULE,
                name=item_version.content.name,
                rdf=None,
                competency_question=None,
                derivation_rule=item_version.content,
                definition=None,
            )
        if isinstance(item_version, ProcessItemVersion):
            content = item_version.content
            name, description, instructions, choice_labels = _shown_words(content, language)
            return cls(
                reference=str(item_version.reference),
                kind=item_version.kind,
                name=name,
                description=description,
                instructions=instructions,
                choice_labels=choice_labels,
                rdf=None,
                competency_question=None,
                definition=shown_artifact(content)
                if isinstance(content, ArtifactContent)
                else content,
                environment=ToolEnvironmentBody.of(content)
                if isinstance(content, ToolContent)
                else None,
                tool_texts=ToolTextsBody.of(content, language)
                if isinstance(content, ToolContent)
                else None,
                label_texts={
                    key: LabelTextBody(name=words[0], description=words[1], guidelines=words[2])
                    for key, words in content.label_texts(language).items()
                }
                if isinstance(content, LabelListContent)
                else None,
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
