"""The steps and Workflows a project can use at a content version: its own and those of the
libraries it pins, each marked with what a picker needs (PG-5, content.md D-18, F36), a
Workflow also with the listed Workflows that run it as a sub-workflow (F97).
One traversal for both kinds (`listed_definitions`); pins resolve as a run at that version
resolves them. Synchronous, for worker threads.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from dmw.content.process.declarations.fitting import workflow_defaults_by_destination
from dmw.content.process.declarations.step_declarations import (
    StepDeclarations,
    step_declarations,
)
from dmw.content.process.declarations.workflow_declarations import (
    WorkflowDeclarations,
    workflow_declarations,
)
from dmw.content.process.definition_files import parse_definition
from dmw.content.process.flattening import tool_interface
from dmw.content.process.graph.item_classes import WORK_AREAS
from dmw.content.process.graph.item_terms import version_class
from dmw.content.process.lifecycle import ACTIVE, ItemLifecycle, lifecycle_of
from dmw.content.process.steps import StepContent, reads_source_version
from dmw.content.process.tool_steps import ToolStepDefinition
from dmw.content.process.translations import every_text
from dmw.content.process.workflow_offers import (
    ListedWorkflow,
    offered_workflows,
    workflow_name_key,
)
from dmw.content.process.workflows import SubWorkflowUse, WorkflowContent
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.project.project_repository import list_item_files
from dmw.content.services.process.run_versions import definition_reader, flatten_in
from dmw.content.versioning.blob_reads import required_blob
from dmw.kernel.errors import DmwError
from dmw.kernel.refs import CollectionVersionRef, VersionRef

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Mapping

    from pydantic import JsonValue

    from dmw.content.process.declarations.model import InputDeclaration, WorkflowInputDeclaration
    from dmw.content.process.declarations.step_axes import StepKind
    from dmw.content.process.definition_files import ProcessContent
    from dmw.content.process.flattening import DefinitionReader, FlatWorkflow
    from dmw.content.process.steps import StepDefinition
    from dmw.content.process.tools import ToolInterface
    from dmw.content.process.translations import Translation
    from dmw.content.process.workflow_purposes import WorkflowPurpose
    from dmw.content.services.context import ContentContext
    from dmw.content.services.process.project_libraries import SearchedModules
    from dmw.kernel.ids import ProjectId


@dataclass(frozen=True, slots=True)
class ListedModule:
    """A module version whose items a listing reads: the project's content version, or a
    library version it pins."""

    version: CollectionVersionRef
    library: ProjectId | None
    """`None` for the project's own content."""


@dataclass(frozen=True, slots=True)
class ListingScope:
    """What a listing at one content version reads."""

    version: CollectionVersionRef
    modules: tuple[ListedModule, ...]
    """The content version first, then each pinned library version."""
    named_workflows: frozenset[str]
    """The library Workflows the project's bindings say it runs (`workflows`, PG-5)."""


@dataclass(frozen=True, slots=True)
class GeneralItem:
    """The more general item a listed item is a kind of (processes.md P-19)."""

    reference: VersionRef
    name: str | None
    """Its name at the pinned version; `None` where the pin does not resolve here."""
    translations: Mapping[str, Translation] = MappingProxyType({})
    """Its name in more languages, where it is a Workflow that has them (P-21)."""


@dataclass(frozen=True, slots=True)
class WorkflowListingEntry:
    reference: VersionRef
    name: str
    description: str
    step_count: int
    """The steps a run takes, those of its sub-workflows included, as its plan lists them
    (TR-A2-09); its own steps when its pins don't resolve."""
    declarations: WorkflowDeclarations
    """Its exposed inputs and its exports (ADR-0032 D3)."""
    step_declarations: Mapping[str, StepDeclarations]
    """Each flat step's inputs and outputs, by flat key: where the step defaults are."""
    flat: FlatWorkflow | None
    """Its flattened steps and their wiring; `None` when its pins do not resolve."""
    workflow_defaults: Mapping[str, JsonValue]
    """The Workflow default of each destination that has one, nested Workflows included
    (`workflow_defaults_by_destination`): what `prepare` takes, as a run does."""
    kind_class: str
    """The IRI of its most specific DMW class: `dmwp:Workflow`, or its purpose's class."""
    library: ProjectId | None = None
    """The library project the Workflow comes from; `None` for the project's own (PG-5)."""
    reads_source_version: bool = False
    """A step reads the bound source version: the Workflow can update a corpus from a
    hosted source (content.md D-18)."""
    runs_in_project: bool = True
    """The project runs it: one of its own, or a library Workflow its bindings name
    (`workflows`, PG-5). Other library Workflows can run too; pickers offer these first."""
    purpose: WorkflowPurpose | None = None
    """The job it does for the web app's entry points (ADR-0031 D3), as its file says."""
    part_of: tuple[ParentWorkflow, ...] = ()
    """The listed Workflows with a step that runs this one, any version of it
    (`dmwp:usesDefinition`): it is a part of them (F97). Empty for a Workflow no listed one
    runs."""
    kind_of: GeneralItem | None = None
    """The more general Workflow it is a kind of (`kind_of`, P-19); `None` for none."""
    theme: str | None = None
    """What it is for: the IRI of the `dmwp:WorkArea` its `theme` names (P-20); `None` for
    none."""
    translations: Mapping[str, Translation] = MappingProxyType({})
    """Its name and description in more languages, by language (P-21)."""
    lifecycle: ItemLifecycle = ACTIVE
    """Its lifecycle as the listed version says it (PG-6): at the latest version, the current
    word; a retired one starts no new work and names what replaces it (#251)."""
    abstract: bool = False
    """It leaves a required step abstract (ADR-0043 D1): it never starts a Run, so no entry
    point offers it; the library shows it under the Workflows that use it (`part_of`)."""

    @property
    def first_step_inputs(self) -> tuple[InputDeclaration, ...]:
        """What the Workflow begins with (F28, F123, F126). A Workflow that stores its inputs
        says there what it is started with, so those decide: Annotation mode and Modelling mode
        take the entry only once their examples are ready, and store `subject` (the library
        sweep, 3 Nov). For one whose inputs are derived, what the first step that takes
        anything takes, as that step declares it; a step before it that takes nothing, such as
        a person describing the research intent, decides nothing. None when its pins do not
        resolve."""
        if not self.declarations.inputs_derived:
            return self.declarations.inputs
        if self.flat is None:
            return ()
        for step in self.flat.steps:
            declarations = self.step_declarations.get(step.key)
            if declarations is not None and declarations.inputs:
                return declarations.inputs
        return ()

    def filled_input(
        self, declaration: WorkflowInputDeclaration
    ) -> tuple[str, str, Mapping[str, Translation] | None] | None:
        """The step input a Workflow input fills: its name, its source label as the step
        declares it, and its step's translations (`translated_label`'s `filled`); `None` when
        the pins do not resolve or the step or its input is not found."""
        if self.flat is None:
            return None
        key, name = declaration.destination_step, declaration.destination_input
        step = next((s for s in self.flat.steps if s.key == key), None)
        declared = self.step_declarations.get(key)
        filled = (
            None if declared is None else next((i for i in declared.inputs if i.name == name), None)
        )
        if step is None or filled is None:
            return None
        return name, filled.label, step.definition.translations


@dataclass(frozen=True, slots=True)
class ParentWorkflow:
    """A listed Workflow that runs another as one of its steps."""

    reference: VersionRef
    name: str
    translations: Mapping[str, Translation] = MappingProxyType({})
    """Its name in more languages (P-21)."""


@dataclass(frozen=True, slots=True)
class WorkflowListing:
    """The Workflows of one model version, in creation order: a project's library."""

    version: CollectionVersionRef
    workflows: tuple[WorkflowListingEntry, ...]

    def named(self, name: str | None) -> WorkflowListing:
        """Only the Workflow offered under `name` as Content compares names (WN-1): the one a
        new Workflow saved under it continues (WN-4), so no client compares names itself;
        `None` keeps them all."""
        if name is None:
            return self
        key = workflow_name_key(name)
        return replace(
            self, workflows=tuple(w for w in self.workflows if workflow_name_key(w.name) == key)
        )


@dataclass(frozen=True, slots=True)
class StepListingEntry:
    reference: VersionRef
    name: str
    description: str
    definition: StepDefinition
    declarations: StepDeclarations
    library: ProjectId | None
    """The library project the step comes from; `None` for the project's own (PG-5)."""


@dataclass(frozen=True, slots=True)
class StepListing:
    """The steps a project can use at one content version (F36)."""

    version: CollectionVersionRef
    steps: tuple[StepListingEntry, ...]


def listed_definitions(
    context: ContentContext, module: ListedModule, kind: ProjectItemKind
) -> Iterator[tuple[VersionRef, ProcessContent]]:
    """Every item of `kind` in the module version, in creation order, with its version."""
    store = context.open_store(module.version.collection_id)
    for item_file in list_item_files(store, module.version.commit):
        if item_file.location.kind is not kind:
            continue
        content = parse_definition(required_blob(store, item_file.file.blob)).content
        yield VersionRef(item_id=item_file.location.item_id, version=item_file.file.blob), content


def _matches_any(needle: str, texts: tuple[str, ...]) -> bool:
    """Every word of `needle` is in the texts, ignoring case, as every list's search reads it."""
    joined = "\n".join(texts).casefold()
    return all(word in joined for word in needle.split())


def module_workflows(
    context: ContentContext, modules: Iterable[ListedModule]
) -> list[tuple[ListedWorkflow, WorkflowContent]]:
    """Every Workflow of the modules, module by module in the order given, each in creation
    order, with where it is listed."""
    return [
        (ListedWorkflow(reference, workflow.name, module.library), workflow)
        for module in modules
        for reference, workflow in listed_definitions(context, module, ProjectItemKind.WORKFLOW)
        if isinstance(workflow, WorkflowContent)
    ]


def workflow_entries(
    context: ContentContext,
    searched: SearchedModules,
    scope: ListingScope,
    *,
    needle: str,
    offered_only: bool = True,
) -> list[WorkflowListingEntry]:
    """The Workflows the project offers (`offered_workflows`: one per name, its own before a
    library's) that `needle` finds (`search_texts`), each with the listed Workflows that run
    it, whether or not those match. Without `offered_only`, every Workflow it can use: what a
    reference to an exact version, such as a Run's, is looked up in (WN-4, Sol r1 S3)."""
    every = module_workflows(context, scope.modules)
    offered = offered_workflows(named for named, _ in every) if offered_only else None
    listed = [
        (named, workflow)
        for named, workflow in every
        if offered is None or named.reference in offered
    ]
    parents = _parents([(named.reference, workflow) for named, workflow in listed])
    entries: list[WorkflowListingEntry] = []
    for named, workflow in listed:
        reference = named.reference
        entry = workflow_entry(
            context,
            searched,
            reference,
            workflow,
            library=named.library,
            runs_in_project=(
                named.library is None or str(reference.item_id) in scope.named_workflows
            ),
            part_of=parents.get(str(reference.item_id), ()),
        )
        if _matches_any(needle, search_texts(entry)):
            entries.append(entry)
    return entries


def search_texts(entry: WorkflowListingEntry | StepListingEntry) -> tuple[str, ...]:
    """What a person finds a Workflow or step by, in every list and the listing's own search: its
    name and description in every language it has (P-21), and its inputs' labels (F123)."""
    return (
        *every_text(
            entry.name,
            entry.description,
            entry.definition.translations
            if isinstance(entry, StepListingEntry)
            else entry.translations,
        ),
        *(declaration.label for declaration in entry.declarations.inputs),
    )


def _parents(
    listed: list[tuple[VersionRef, WorkflowContent]],
) -> dict[str, tuple[ParentWorkflow, ...]]:
    """Each listed Workflow's item ID → the listed Workflows with a step that runs it."""
    found: dict[str, list[ParentWorkflow]] = {}
    for reference, workflow in listed:
        parent = ParentWorkflow(
            reference=reference,
            name=workflow.name,
            translations=MappingProxyType(dict(workflow.translations or {})),
        )
        children = {
            str(VersionRef.parse(pinned).item_id)
            for step in workflow.steps
            if isinstance(step, SubWorkflowUse)
            for pinned in (
                step.workflow,
                *(binding.definition for binding in (step.definitions or {}).values()),
            )
        }
        for child in children:
            found.setdefault(child, []).append(parent)
    return {child: tuple(parents) for child, parents in found.items()}


def workflow_entry(  # noqa: PLR0913 - one Workflow version and where it was listed
    context: ContentContext,
    searched: SearchedModules,
    reference: VersionRef,
    workflow: WorkflowContent,
    *,
    library: ProjectId | None,
    runs_in_project: bool,
    part_of: tuple[ParentWorkflow, ...] = (),
) -> WorkflowListingEntry:
    """One Workflow version with its declarations, flattened as a run at the version
    flattens it."""
    plan = _flattened(context, searched, reference)
    steps = {} if plan is None else flat_step_declarations(context, searched, plan)
    read = definition_reader(searched, context.item_files)
    return WorkflowListingEntry(
        reference=reference,
        name=workflow.name,
        description=workflow.description,
        step_count=len(workflow.steps) if plan is None else len(plan.steps),
        declarations=workflow_declarations(workflow, plan, steps, read),
        step_declarations=MappingProxyType(steps),
        flat=plan,
        workflow_defaults=(
            MappingProxyType({}) if plan is None else workflow_defaults_by_destination(plan, read)
        ),
        library=library,
        reads_source_version=plan is not None
        and any(reads_source_version(step.definition) for step in plan.steps),
        runs_in_project=runs_in_project,
        purpose=workflow.purpose,
        part_of=part_of,
        kind_class=version_class(workflow).value,
        kind_of=_general_item(workflow.kind_of, read),
        theme=None if workflow.theme is None else WORK_AREAS[workflow.theme].value,
        translations=MappingProxyType(dict(workflow.translations or {})),
        lifecycle=lifecycle_of(workflow.lifecycle),
        abstract=workflow.is_abstract,
    )


def _general_item(kind_of: str | None, read: DefinitionReader) -> GeneralItem | None:
    if kind_of is None:
        return None
    reference = VersionRef.parse(kind_of)
    general = read(reference)
    translations = general.translations if isinstance(general, WorkflowContent) else None
    return GeneralItem(
        reference=reference,
        name=None if general is None else general.name,
        translations=MappingProxyType(dict(translations or {})),
    )


PLACED_STEP_KINDS: Final[frozenset[StepKind]] = frozenset({"agent", "human", "tool"})
"""The step kinds a Workflow places. A talk step is offered by a review step instead (F105)."""


def step_entries(
    context: ContentContext,
    searched: SearchedModules,
    scope: ListingScope,
    *,
    needle: str,
    kinds: frozenset[StepKind],
) -> list[StepListingEntry]:
    """The steps of `kinds` in every listed module whose name or description holds `needle`,
    with their declarations; a tool step's tool resolves as a run at the version resolves it."""
    read = definition_reader(searched, context.item_files)
    entries: list[StepListingEntry] = []
    for module in scope.modules:
        for reference, step in listed_definitions(context, module, ProjectItemKind.STEP):
            if not isinstance(step, StepContent) or step.definition.kind not in kinds:
                continue
            definition = step.definition
            entries.append(
                StepListingEntry(
                    reference=reference,
                    name=definition.name,
                    description=definition.description,
                    definition=definition,
                    declarations=_declarations_of(context, definition, read),
                    library=module.library,
                )
            )
    return [entry for entry in entries if _matches_any(needle, search_texts(entry))]


def _declarations_of(
    context: ContentContext, definition: StepDefinition, read: DefinitionReader
) -> StepDeclarations:
    """The step's declarations, its tool resolved as a run resolves it; a tool that does
    not resolve, or whose library cannot be searched, leaves its parameters unknown."""
    tool: ToolInterface | None = None
    if isinstance(definition, ToolStepDefinition):
        try:
            tool = tool_interface(definition, read, context.step_catalogue)
        except DmwError:
            tool = None
    return step_declarations(definition, tool)


def flat_step_declarations(
    context: ContentContext, searched: SearchedModules, plan: FlatWorkflow
) -> dict[str, StepDeclarations]:
    """Each flat step's declarations, by flat key, its tool resolved as a run resolves it."""
    read = definition_reader(searched, context.item_files)
    return {step.key: _declarations_of(context, step.definition, read) for step in plan.steps}


def step_version_declarations(
    context: ContentContext, read: DefinitionReader, reference: VersionRef
) -> StepDeclarations | None:
    """A step version's declarations, read as a run reads it; `None` when it does not read
    as a step."""
    content = read(reference)
    if not isinstance(content, StepContent):
        return None
    return _declarations_of(context, content.definition, read)


def _flattened(
    context: ContentContext, searched: SearchedModules, reference: VersionRef
) -> FlatWorkflow | None:
    """The Workflow's flattened steps, sub-workflows included; `None` if its pins do not
    resolve."""
    try:
        return flatten_in(searched, reference, context.item_files)
    except DmwError:
        return None
