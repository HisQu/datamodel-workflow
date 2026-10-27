"""What a project's steps and Workflows take and give, and which of them fit (ADR-0032 D2,
D3, D7; built provisionally, awaiting acceptance).

The one owner of the listings a picker shows (F36) and of the answer to "what fits".
Every listing reads the project's content version and the library versions it pins, as a
run at that version reads them (PG-5). The rules of what fits are in
`process/declarations/fitting.py`; this service applies them to what a project can use:

- `compatible_processes(available kinds, wanted output)`: the steps and Workflows the kinds
  at hand can feed and that give the wanted output (F33, F36, F37).
- `prepare(intent)`: the eligible Workflows, each with its inputs, their values and value
  sources (D4, without presets), its readiness, the reasons Run is disabled, and its start
  form as JSON Schema (F28, F31). A Workflow the intent names is prepared even when it is
  not eligible, so its reasons say why, but only one the project can use at the version.
- `type_model(version)`: the data types of the version's pinned closure, the core's and
  those of its own and its libraries' ontology modules (D1), which every fit reads.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, final

from dmw.content.domain.collections import CollectionKind
from dmw.content.process.datatypes.type_model import core_types
from dmw.content.process.declarations.fitting import (
    Readiness,
    readiness,
    step_fits,
    unresolved,
    workflow_defaults_at,
    workflow_eligible,
)
from dmw.content.process.declarations.form_schema import form_schema
from dmw.content.process.declarations.model import DESTINATION_SEPARATOR
from dmw.content.process.flattening import flatten_workflow
from dmw.content.services.context import in_worker_thread
from dmw.content.services.process.process_listing import (
    ListedModule,
    ListingScope,
    StepListing,
    StepListingEntry,
    WorkflowListing,
    WorkflowListingEntry,
    step_entries,
    workflow_entries,
)
from dmw.content.services.process.project_libraries import searched_modules
from dmw.content.services.process.run_versions import definition_reader
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Mapping

    from pydantic import JsonValue

    from dmw.content.process.datatypes.type_model import TypeModel
    from dmw.content.process.datatypes.type_refs import GivenType, TypeRef
    from dmw.content.project.item_files import ItemFileCodec
    from dmw.content.services.context import ContentContext
    from dmw.content.services.process.project_libraries import (
        ProjectLibraryService,
        SearchedModules,
    )
    from dmw.kernel.refs import CollectionVersionRef, VersionRef


@dataclass(frozen=True, slots=True)
class CompatibleProcesses:
    version: CollectionVersionRef
    steps: tuple[StepListingEntry, ...]
    workflows: tuple[WorkflowListingEntry, ...]


@dataclass(frozen=True, slots=True)
class PrepareIntent:
    """What a start, an import or an authoring entry point has at hand (D7)."""

    version: CollectionVersionRef
    available: tuple[GivenType, ...]
    """What it starts from: a document, a segment of a type, a corpus, a value."""
    wanted_output: TypeRef | None
    """What it wants made: a corpus import, an item of a kind; `None`: anything."""
    workflow: VersionRef | None
    """The Workflow picked first; `None` prepares every eligible one."""
    values: Mapping[str, JsonValue]
    """This run's values, by exposed input name."""


@dataclass(frozen=True, slots=True)
class PreparedWorkflow:
    entry: WorkflowListingEntry
    readiness: Readiness
    form_schema: dict[str, JsonValue]


@dataclass(frozen=True, slots=True)
class Preparation:
    version: CollectionVersionRef
    workflows: tuple[PreparedWorkflow, ...]


@final
class ProcessContractService:
    __slots__ = ("_context", "_libraries")

    def __init__(self, context: ContentContext, libraries: ProjectLibraryService) -> None:
        self._context = context
        self._libraries = libraries

    async def list_workflows(
        self, version: CollectionVersionRef, *, text_filter: str | None
    ) -> WorkflowListing:
        """The Workflows of a model version whose name or description contains the
        filter, ignoring case."""
        scope = await self._scope(version)
        needle = _needle(text_filter)

        def read_listing() -> WorkflowListing:
            searched = searched_modules(self._context, version)
            entries = workflow_entries(self._context, searched, scope, needle=needle)
            return WorkflowListing(version=version, workflows=tuple(entries))

        return await in_worker_thread(read_listing)

    async def list_steps(
        self, version: CollectionVersionRef, *, text_filter: str | None
    ) -> StepListing:
        """The steps a project can use at a model version, its own and its libraries',
        whose name or description contains the filter, ignoring case (F36)."""
        scope = await self._scope(version)
        needle = _needle(text_filter)

        def read_listing() -> StepListing:
            searched = searched_modules(self._context, version)
            entries = step_entries(self._context, searched, scope, needle=needle)
            return StepListing(version=version, steps=tuple(entries))

        return await in_worker_thread(read_listing)

    async def compatible_processes(
        self,
        version: CollectionVersionRef,
        available: tuple[GivenType, ...],
        wanted_output: TypeRef | None,
    ) -> CompatibleProcesses:
        """The steps whose required inputs the kinds at hand fill and the Workflows that
        can start from them, each giving the wanted output if one is named."""
        steps = await self.list_steps(version, text_filter=None)
        workflows = await self.list_workflows(version, text_filter=None)
        types = await self.type_model(version)
        return CompatibleProcesses(
            version=version,
            steps=tuple(
                entry
                for entry in steps.steps
                if step_fits(
                    entry.declarations.inputs,
                    entry.declarations.outputs,
                    available,
                    wanted_output,
                    types,
                )
            ),
            workflows=tuple(
                entry
                for entry in workflows.workflows
                if _eligible(entry, available, wanted_output, types)
            ),
        )

    async def prepare(self, intent: PrepareIntent) -> Preparation:
        """The eligible Workflows, or the one the intent names, ready to start or with
        the reasons they are not."""
        if intent.workflow is None:
            compatible = await self.compatible_processes(
                intent.version, intent.available, intent.wanted_output
            )
            entries = compatible.workflows
        else:
            entries = (await self._workflow_entry(intent.version, intent.workflow),)
        types = await self.type_model(intent.version)
        return Preparation(
            version=intent.version,
            workflows=tuple(_prepared(entry, intent, types) for entry in entries),
        )

    async def type_model(self, version: CollectionVersionRef) -> TypeModel:
        """The data types of the version's pinned closure (D1)."""
        context = self._context

        def build() -> TypeModel:
            modules = searched_modules(context, version)
            return context.process_graphs.type_model(
                version, lambda: closure_types(modules, context.item_files)
            )

        return await in_worker_thread(build)

    async def workflow_defaults(
        self, version: CollectionVersionRef, workflow: VersionRef, step_key: str
    ) -> Mapping[str, JsonValue]:
        """The defaults the Workflow and each sub-workflow around the flat step `step_key`
        give its inputs (`workflow_defaults_at`), pins resolved as a run at `version`."""

        def read_defaults() -> Mapping[str, JsonValue]:
            read = definition_reader(
                searched_modules(self._context, version), self._context.item_files
            )
            depth = self._context.item_files.definition_limits.maximum_workflow_depth
            flat = flatten_workflow(workflow, read, maximum_depth=depth)
            return workflow_defaults_at(flat, step_key, read)

        return await in_worker_thread(read_defaults)

    async def _workflow_entry(
        self, version: CollectionVersionRef, reference: VersionRef
    ) -> WorkflowListingEntry:
        """The named Workflow version, only if the project can use it at `version`: one of
        its own or of the library versions it pins there, as `list_workflows` lists them.
        Anything else, such as a library's draft or later version, is not found."""
        listing = await self.list_workflows(version, text_filter=None)
        listed = next((entry for entry in listing.workflows if entry.reference == reference), None)
        if listed is None:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "No Workflow version this project can use matches this reference.",
                details={"resource_kind": "workflow", "reference": str(reference)},
            )
        return listed

    async def _scope(self, version: CollectionVersionRef) -> ListingScope:
        await self._context.collection(version.collection_id, CollectionKind.PROJECT_CONTENT)
        libraries = await self._libraries.library_versions(version)
        own_bindings = await self._libraries.bindings(version)
        return ListingScope(
            version=version,
            modules=(
                ListedModule(version=version, library=None),
                *(ListedModule(version=pin.version, library=pin.project_id) for pin in libraries),
            ),
            named_workflows=frozenset(
                () if own_bindings is None else own_bindings.bindings.workflows
            ),
        )


def _needle(text_filter: str | None) -> str:
    return text_filter.casefold().strip() if text_filter else ""


def closure_types(modules: SearchedModules, codec: ItemFileCodec) -> TypeModel:
    """The core's data types and those of the closure's ontology modules. Synchronous."""
    return core_types().extended(
        triple
        for content in modules.ontology_module_files()
        for triple in codec.rdf.parse(content).graph.triples
    )


def _eligible(
    entry: WorkflowListingEntry,
    available: tuple[GivenType, ...],
    wanted_output: TypeRef | None,
    types: TypeModel,
) -> bool:
    declarations = entry.declarations
    return declarations.resolved and workflow_eligible(
        declarations.inputs, declarations.outputs, available, wanted_output, types
    )


def _prepared(
    entry: WorkflowListingEntry, intent: PrepareIntent, types: TypeModel
) -> PreparedWorkflow:
    step_defaults: dict[str, JsonValue] = {
        f"{key}{DESTINATION_SEPARATOR}{declaration.name}": declaration.default
        for key, declarations in entry.step_declarations.items()
        for declaration in declarations.inputs
        if declaration.default is not None
    }
    prepared = readiness(
        entry.declarations.inputs,
        intent.available,
        intent.values,
        step_defaults,
        entry.workflow_defaults,
        types=types,
    )
    if not entry.declarations.resolved:
        prepared = Readiness(inputs=prepared.inputs, reasons=(unresolved(), *prepared.reasons))
    return PreparedWorkflow(
        entry=entry, readiness=prepared, form_schema=form_schema(prepared.inputs, types)
    )
