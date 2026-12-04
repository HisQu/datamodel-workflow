"""What the step and Workflow listings answer: each entry with what it takes and gives, in
the language asked (ADR-0032 D2, D3; processes.md P-21; built provisionally, awaiting
acceptance).

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from typing import Self

from pydantic import Field

from dmw.api.routes.content.project_content.declaration_bodies import (
    Body,
    DeclaredInputBody,
    DeclaredOutputBody,
    DeclaredWorkflowInputBody,
)
from dmw.content.public.process import (
    StepKind,
    WorkflowPurpose,
    translated,
    translated_label,
    translated_name,
)
from dmw.content.public.project import ItemLifecycle
from dmw.content.public.services import (
    StepListing,
    WorkflowListing,
    WorkflowListingEntry,
    search_texts,
)
from dmw.kernel.ids import ProjectId


class StepListingEntryBody(Body):
    reference: str
    name: str
    description: str
    step_kind: StepKind
    library: str | None = Field(
        description="The library project the step comes from; `null` for the project's own."
    )
    from_basis: bool = Field(
        default=False,
        description="It comes from the DMW library the server installs, the DMW basis every "
        "project inherits (F63), as a listed Workflow's `from_basis` says.",
    )
    inputs: list[DeclaredInputBody]
    outputs: list[DeclaredOutputBody]
    search_text: str = Field(
        description="Its name and description in every language, and its input labels (P-21)."
    )


class StepListingBody(Body):
    version: str
    steps: list[StepListingEntryBody]

    @classmethod
    def of(
        cls, listing: StepListing, language: str | None = None, basis: ProjectId | None = None
    ) -> Self:
        """`basis`: the installed DMW library's project, `None` while it loads."""
        return cls(
            version=str(listing.version),
            steps=[
                StepListingEntryBody(
                    reference=str(entry.reference),
                    name=translated_name(entry.name, entry.definition.translations, language),
                    description=translated(
                        entry.name, entry.description, entry.definition.translations, language
                    )[1],
                    step_kind=entry.definition.kind,
                    library=None if entry.library is None else str(entry.library),
                    from_basis=basis is not None and entry.library == basis,
                    inputs=[
                        DeclaredInputBody.of(item).model_copy(
                            update={
                                "label": translated_label(
                                    item.name, item.label, entry.definition.translations, language
                                )
                            }
                        )
                        for item in entry.declarations.inputs
                    ],
                    outputs=[DeclaredOutputBody.of(item) for item in entry.declarations.outputs],
                    search_text="\n".join(search_texts(entry)),
                )
                for entry in listing.steps
            ],
        )


class ParentWorkflowBody(Body):
    reference: str
    name: str


class GeneralItemBody(Body):
    reference: str = Field(description="The exact version of the more general item.")
    name: str | None = Field(
        description="Its name at that version; none where the pin does not resolve."
    )


class WorkflowListingEntryBody(Body):
    reference: str
    name: str
    description: str
    step_count: int = Field(
        description="The steps a run takes, those of its sub-workflows included, as a start's "
        "plan lists them."
    )
    library: str | None = Field(
        default=None,
        description="The library project the Workflow comes from; `null` for the project's own.",
    )
    from_basis: bool = Field(
        default=False,
        description="It comes from the DMW library the server installs, the DMW basis every "
        "project inherits (F63, F97); otherwise it is the project's, its own or a library's it "
        "pins.",
    )
    part_of: list[ParentWorkflowBody] = Field(
        default_factory=list,
        description="The listed Workflows with a step that runs this one: it is a part of them "
        "(F97).",
    )
    reads_source_version: bool = Field(
        description="A step reads the Thread's bound source version: the Workflow can "
        "update a corpus from a hosted source."
    )
    runs_in_project: bool = Field(
        description="The project runs it: one of its own, or a library Workflow its bindings "
        "name. Pickers offer these first."
    )
    inputs: list[DeclaredWorkflowInputBody] = Field(
        description="What it takes to start: declared, or derived from its steps."
    )
    outputs: list[DeclaredOutputBody] = Field(description="Its exports.")
    purpose: WorkflowPurpose | None = Field(
        default=None,
        description="The job a shipped Workflow does, so the web app finds it without its "
        "name or ID: `edit_item`, `change_process`, `keep_memory`, `review_memories`, "
        "`draft_questions`, `accept_results`, `present_documents` or `import_upstream` "
        "(ADR-0031 D3, built provisionally); none for every other Workflow.",
    )
    kind_class: str = Field(
        description="The IRI of its most specific DMW class: `dmwp:Workflow`, or the class of "
        "its purpose (`dmwp:EditItemWorkflow` …). The process terms name it (processes.md P-19)."
    )
    kind_of: GeneralItemBody | None = Field(
        default=None,
        description="The more general Workflow it is a more specific kind of (`kind_of`, "
        "processes.md P-19); none for none.",
    )
    search_text: str = Field(
        description="What a list's search finds it by: its name and description in every "
        "language it has and its inputs' labels, one per line (processes.md P-21)."
    )
    theme: str | None = Field(
        default=None,
        description="What it is for: the IRI of the work area it serves (a `dmwp:WorkArea`), "
        "by which Workflow lists group it (processes.md P-20); none for none.",
    )
    abstract: bool = Field(
        default=False,
        description="It leaves a required step abstract, which a Workflow nesting it binds: it "
        "never starts a run, so no entry point offers it; a list shows it under the Workflows "
        "that use it (`part_of`; ADR-0043 D1).",
    )
    lifecycle: ItemLifecycle = Field(
        description="Its lifecycle as this model version says it (process-governance.md PG-6): "
        "its state, why, and what replaces it."
    )
    starts_new_work: bool = Field(
        description="Its state lets a new Run start with it: a retired or withdrawn Workflow "
        "starts none, so no start chooser offers it (#251). What it runs is checked at the start."
    )

    @classmethod
    def of(cls, entry: WorkflowListingEntry, basis: ProjectId | None, language: str | None) -> Self:
        """`language`: the name and description in it where the Workflow has them (P-21)."""
        name, description, _, _, _ = translated(
            entry.name, entry.description, dict(entry.translations), language
        )
        return cls(
            reference=str(entry.reference),
            name=name,
            description=description,
            step_count=entry.step_count,
            library=None if entry.library is None else str(entry.library),
            from_basis=basis is not None and entry.library == basis,
            part_of=[
                ParentWorkflowBody(
                    reference=str(parent.reference),
                    name=translated_name(parent.name, parent.translations, language),
                )
                for parent in entry.part_of
            ],
            reads_source_version=entry.reads_source_version,
            runs_in_project=entry.runs_in_project,
            inputs=[
                DeclaredWorkflowInputBody.of_workflow(item).model_copy(
                    update={
                        "label": translated_label(
                            item.name,
                            item.label,
                            dict(entry.translations),
                            language,
                            entry.filled_input(item),
                        )
                    }
                )
                for item in entry.declarations.inputs
            ],
            outputs=[DeclaredOutputBody.of(item) for item in entry.declarations.outputs],
            purpose=entry.purpose,
            kind_class=entry.kind_class,
            kind_of=(
                None
                if entry.kind_of is None
                else GeneralItemBody(
                    reference=str(entry.kind_of.reference),
                    name=(
                        None
                        if entry.kind_of.name is None
                        else translated_name(
                            entry.kind_of.name, entry.kind_of.translations, language
                        )
                    ),
                )
            ),
            theme=entry.theme,
            abstract=entry.abstract,
            lifecycle=entry.lifecycle,
            starts_new_work=entry.lifecycle.state.starts_new_work,
            search_text="\n".join(search_texts(entry)),
        )


class WorkflowListingBody(Body):
    version: str
    workflows: list[WorkflowListingEntryBody]

    @classmethod
    def of(cls, listing: WorkflowListing, basis: ProjectId | None, language: str | None) -> Self:
        """`basis`: the installed DMW library's project, `None` while it loads."""
        return cls(
            version=str(listing.version),
            workflows=[
                WorkflowListingEntryBody.of(entry, basis, language) for entry in listing.workflows
            ],
        )
