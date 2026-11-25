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
  Each comes with its steps' plans before anything ran (`input_sources.py`): which step
  fills which input, what each step waits for, and the step inputs nothing fills, which
  the start asks for by destination (Johannes, 27 Oct, point 8). A Thread that switches
  Workflow (F126) prepares the same way, with the outputs its steps made so far: those
  are what an eligible Workflow begins with, and each input they can fill carries one.
- `step_plans(version, workflow, facts)`: the same plans for a Thread, with what has run;
  `workflow_planner(version, workflow)`: what they are planned from, which a Thread keeps.
- `type_model(version)`: the data types of the version's pinned closure, the core's and
  those of its own and its libraries' ontology modules (D1), which every fit reads.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from types import MappingProxyType
from typing import TYPE_CHECKING, final

from pydantic import ValidationError

from dmw.content.domain.collections import CollectionKind
from dmw.content.process.declarations.fitting import (
    DisabledCode,
    DisabledReason,
    is_context_input,
    offered_each,
    step_fits,
    workflow_defaults_at,
    workflow_defaults_by_destination,
    workflow_eligible,
)
from dmw.content.process.declarations.input_sources import (
    NOTHING_RAN,
    StepPlan,
    WiringFacts,
    WorkflowPlanner,
    with_prompts,
)
from dmw.content.process.declarations.value_sources import ValueSource
from dmw.content.process.declarations.workflow_declarations import draft_declared_inputs
from dmw.content.process.flattening import flatten_workflow
from dmw.content.process.steps import StepContent
from dmw.content.process.workflow_offers import workflow_name_key
from dmw.content.process.workflow_rules import InputFill, slot_fills
from dmw.content.process.workflows import StepUse, WorkflowContent
from dmw.content.services.context import in_worker_thread
from dmw.content.services.process.model_closure import version_types
from dmw.content.services.process.process_listing import (
    PLACED_STEP_KINDS,
    ListedModule,
    ListingScope,
    StepListing,
    StepListingEntry,
    WorkflowListing,
    WorkflowListingEntry,
    flat_step_declarations,
    step_entries,
    workflow_entries,
)
from dmw.content.services.process.process_repository import draft_version
from dmw.content.services.process.project_libraries import searched_modules
from dmw.content.services.process.run_versions import definition_reader
from dmw.content.services.process.workflow_preparation import (
    Preparation,
    PreparedWorkflow,
    PrepareIntent,
    by_name_and_destination,
    offered_outputs,
    prepared_workflow,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from collections.abc import Mapping

    from pydantic import JsonValue

    from dmw.content.domain.project_items import ProcessItemVersion
    from dmw.content.process.datatypes.type_model import TypeModel
    from dmw.content.process.datatypes.type_refs import GivenType, TypeRef
    from dmw.content.process.declarations.fitting import Offered
    from dmw.content.process.declarations.model import WorkflowInputDeclaration
    from dmw.content.process.declarations.step_axes import StepKind
    from dmw.content.process.definition_files import ProcessContent
    from dmw.content.process.flattening import DefinitionReader
    from dmw.content.services.context import ContentContext
    from dmw.content.services.process.process_lifecycles import ProcessLifecycleService
    from dmw.content.services.process.project_libraries import ProjectLibraryService
    from dmw.kernel.ids import ItemId
    from dmw.kernel.refs import CollectionVersionRef


@dataclass(frozen=True, slots=True)
class DraftWorkflow:
    """What a Workflow draft's check shows beside its problems (`draft_workflow`)."""

    plans: tuple[StepPlan, ...]
    declared_inputs: tuple[WorkflowInputDeclaration, ...]
    input_fills: Mapping[str, Mapping[str, InputFill]]
    """What fills each input slot of each step use whose pin reads, by step key (`slot_fills`)."""


@dataclass(frozen=True, slots=True)
class CompatibleProcesses:
    version: CollectionVersionRef
    steps: tuple[StepListingEntry, ...]
    workflows: tuple[WorkflowListingEntry, ...]


@final
class ProcessContractService:
    __slots__ = ("_context", "_libraries", "_lifecycles")

    def __init__(
        self,
        context: ContentContext,
        libraries: ProjectLibraryService,
        lifecycles: ProcessLifecycleService,
    ) -> None:
        self._context = context
        self._libraries = libraries
        self._lifecycles = lifecycles

    async def list_workflows(
        self, version: CollectionVersionRef, *, text_filter: str | None, named: str | None = None
    ) -> WorkflowListing:
        """The Workflows a version offers (one per name, WN-5) matching the filter, any case;
        with `named`, only the one offered under that name as Content compares names (WN-1):
        the Workflow a save under it continues (WN-4), so no client compares names itself."""
        listing = await self._listing(version, _needle(text_filter), offered_only=True)
        if named is None:
            return listing
        key = workflow_name_key(named)
        return replace(
            listing,
            workflows=tuple(
                entry for entry in listing.workflows if workflow_name_key(entry.name) == key
            ),
        )

    async def _listing(
        self, version: CollectionVersionRef, needle: str, *, offered_only: bool
    ) -> WorkflowListing:
        scope = await self._scope(version)

        def read_listing() -> WorkflowListing:
            searched = searched_modules(self._context, version)
            entries = workflow_entries(
                self._context, searched, scope, needle=needle, offered_only=offered_only
            )
            return WorkflowListing(version=version, workflows=tuple(entries))

        return await in_worker_thread(read_listing)

    async def list_steps(
        self,
        version: CollectionVersionRef,
        *,
        text_filter: str | None,
        kind: StepKind | None = None,
    ) -> StepListing:
        """The steps a project can use at a model version, its own and its libraries',
        whose name or description contains the filter, ignoring case (F36): those of `kind`,
        or without it those a Workflow places. Talk steps are listed only when asked (F105)."""
        scope = await self._scope(version)
        needle = _needle(text_filter)
        kinds = PLACED_STEP_KINDS if kind is None else frozenset({kind})

        def read_listing() -> StepListing:
            searched = searched_modules(self._context, version)
            entries = step_entries(self._context, searched, scope, needle=needle, kinds=kinds)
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
            workflows=await self.eligible_workflows(version, available, wanted_output),
        )

    async def eligible_workflows(
        self,
        version: CollectionVersionRef,
        available: tuple[GivenType, ...],
        wanted_output: TypeRef | None,
        *,
        begins_with: tuple[Offered, ...] | None = None,
    ) -> tuple[WorkflowListingEntry, ...]:
        """`workflow_eligible` over the listing, of those a new Thread may start: nothing
        they run is retired or withdrawn at its project's `main` (PG-6), as the start checks.
        `begins_with`: what an eligible Workflow's first step must take one of, such as a
        start's documents (F123)."""
        workflows = await self.list_workflows(version, text_filter=None)
        types = await self.type_model(version)
        fitting = [
            entry
            for entry in workflows.workflows
            if entry.declarations.resolved
            and not entry.abstract
            and workflow_eligible(
                entry.declarations.inputs,
                entry.declarations.outputs,
                available,
                wanted_output,
                types,
                first_step_inputs=entry.first_step_inputs,
                begins_with=begins_with,
            )
        ]
        startable = self._lifecycles.starts_new_work
        return tuple([entry for entry in fitting if await startable(entry.reference, version)])

    async def prepare(self, intent: PrepareIntent) -> Preparation:
        """The eligible Workflows, or the one the intent names, ready to start or with
        the reasons they are not."""
        types = await self.type_model(intent.version)
        offered = await in_worker_thread(
            lambda: offered_outputs(self._context, intent.version, intent.made, types)
        )
        if intent.workflow is None:
            started = None if intent.started_from is None else offered_each(intent.started_from)
            entries = await self.eligible_workflows(
                intent.version,
                intent.available,
                intent.wanted_output,
                begins_with=offered or started,
            )
        else:
            entries = (await self._workflow_entry(intent.version, intent.workflow),)
        bound = await self.bound_roles(intent.version)
        prepared = tuple(
            prepared_workflow(entry, intent, types, offered, bound_roles=bound) for entry in entries
        )
        if intent.workflow is not None:
            # The Workflow picked first is shown step by step, its prompts prefilled (F56).
            prepared = await in_worker_thread(lambda: self._with_prompts(intent.version, prepared))
        return Preparation(version=intent.version, workflows=prepared)

    async def type_model(self, version: CollectionVersionRef) -> TypeModel:
        """The data types of the version's pinned closure (D1)."""
        return await in_worker_thread(lambda: version_types(self._context, version))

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

    async def start_values(
        self,
        version: CollectionVersionRef,
        workflow: VersionRef,
        available: tuple[GivenType, ...],
        values: Mapping[str, JsonValue],
    ) -> Mapping[str, JsonValue]:
        """A start's values by destination (`<flat step key>.<input>`), checked as
        `prepare` checks them. Refused: a value that names no input, or one a context input
        would take, which the Thread's bindings fill, or one that does not fit. A missing
        value is not refused: each step says what it needs when it is due."""
        intent = PrepareIntent(
            version=version,
            available=available,
            wanted_output=None,
            workflow=workflow,
            values=values,
        )
        (prepared,) = (await self.prepare(intent)).workflows
        types = await self.type_model(version)
        exposed = {item.name: item for item in prepared.entry.declarations.inputs}
        by_name, by_destination = by_name_and_destination(
            prepared.entry.declarations.inputs, values
        )
        problems = [
            reason
            for reason in prepared.readiness.reasons
            if reason.code is DisabledCode.UNKNOWN_INPUT
            or (
                reason.code is DisabledCode.INVALID_VALUE and reason.source is ValueSource.RUN_VALUE
            )
        ]
        problems.extend(
            DisabledReason(DisabledCode.NOT_A_VALUE_INPUT, name, exposed[name].accepts)
            for name in by_name
            if name in exposed and is_context_input(exposed[name], types)
        )
        if problems:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "The input values do not fit the Workflow's inputs.",
                details={
                    "field": f"input_values.{problems[0].input}",
                    "rule": problems[0].code.value,
                    "problems": [
                        {"field": f"input_values.{problem.input}", "rule": problem.code.value}
                        for problem in problems
                    ],
                },
            )
        return MappingProxyType(
            {
                **{exposed[name].destination: value for name, value in by_name.items()},
                **by_destination,
            }
        )

    async def workflow_planner(
        self, version: CollectionVersionRef, workflow: VersionRef
    ) -> WorkflowPlanner:
        """What the Workflow's steps are planned from, pins resolved as a run at `version`;
        a Thread keeps it and plans with what has run."""
        types = await self.type_model(version)
        return await in_worker_thread(
            lambda: _planner(
                self._context, version, workflow, types, _draft_reader(self._context, version, None)
            )
        )

    async def draft_workflow(
        self, version: CollectionVersionRef, item_id: ItemId, content: JsonValue
    ) -> DraftWorkflow | None:
        """A Workflow draft as saving it on top of `version` would make it: its step plans
        before anything ran (WD-1+3 D-6), the same planner on the draft's canonical version,
        and the inputs it stores once an editor gives one a default (S4-G1). `None` for
        another kind, or a draft that does not parse or flatten. A draft the cross-item rules
        find problems in is planned as written, so an editor shows what is still open, such as
        a required input nothing fills. Another kind reads nothing more than its own canonical
        version, so its check needs none of a Workflow's planning."""

        def parsed() -> ProcessItemVersion | None:
            try:
                return draft_version(
                    content,
                    item_id=item_id,
                    codec=self._context.item_files,
                    blob_id_of=self._context.open_store(version.collection_id).blob_id_of,
                )
            except ValidationError:
                return None
            except DmwError as error:
                if error.code is ErrorCode.CONTENT_LIMIT_EXCEEDED:
                    return None
                raise

        draft = await in_worker_thread(parsed)
        if draft is None or not isinstance(draft.content, WorkflowContent):
            return None
        workflow = draft.content
        types = await self.type_model(version)

        def planned() -> DraftWorkflow | None:
            read = _draft_reader(self._context, version, draft)
            try:
                planner = _planner(self._context, version, draft.reference, types, read)
            except DmwError as error:
                if error.code is ErrorCode.DEFINITION_INVALID:
                    return None
                raise
            exposed = frozenset(item.destination for item in workflow.declared_inputs or ())
            return DraftWorkflow(
                plans=planner.plans(NOTHING_RAN),
                declared_inputs=draft_declared_inputs(
                    workflow, planner.flat, planner.declarations, read
                ),
                input_fills={
                    use.key: slot_fills(use, step.definition, exposed)
                    for use in workflow.steps
                    if isinstance(use, StepUse)
                    and isinstance(step := read(VersionRef.parse(use.step)), StepContent)
                },
            )

        return await in_worker_thread(planned)

    async def step_plans(
        self, version: CollectionVersionRef, workflow: VersionRef, facts: WiringFacts
    ) -> tuple[StepPlan, ...]:
        """Each step's plan, pins resolved as a run at `version`, with what has run
        (`facts`) and each agent step's prompt: the one answer a Thread's current and
        upcoming steps render."""
        planner = await self.workflow_planner(version, workflow)
        read = definition_reader(searched_modules(self._context, version), self._context.item_files)
        bound = replace(facts, bound_roles=await self.bound_roles(version))
        return await in_worker_thread(
            lambda: with_prompts(planner.plans(bound), planner.flat, read)
        )

    async def bound_roles(self, version: CollectionVersionRef) -> frozenset[str]:
        """The roles the project's bindings assign at a content version (PG-5)."""
        found = await self._libraries.bindings(version)
        return frozenset() if found is None else frozenset(found.bindings.roles)

    def _with_prompts(
        self, version: CollectionVersionRef, prepared: tuple[PreparedWorkflow, ...]
    ) -> tuple[PreparedWorkflow, ...]:
        read = definition_reader(searched_modules(self._context, version), self._context.item_files)
        return tuple(
            replace(item, steps=with_prompts(item.steps, item.entry.flat, read))
            if item.entry.flat is not None
            else item
            for item in prepared
        )

    async def _workflow_entry(
        self, version: CollectionVersionRef, reference: VersionRef
    ) -> WorkflowListingEntry:
        """The named Workflow version if the project can use it at `version`: its own or a pinned
        library's, offered or not, as a Run pinned to a version since carried on still asks (WN-4).
        Anything else, such as a library's draft or later version, is not found."""
        listing = await self._listing(version, "", offered_only=False)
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


def _draft_reader(
    context: ContentContext, version: CollectionVersionRef, draft: ProcessItemVersion | None
) -> DefinitionReader:
    """Pins read where a run at `version` finds them; `draft`, an unsaved version read in
    place of the stored one it names."""
    stored = definition_reader(searched_modules(context, version), context.item_files)

    def read(pinned: VersionRef) -> ProcessContent | None:
        return draft.content if draft is not None and pinned == draft.reference else stored(pinned)

    return read


def _planner(
    context: ContentContext,
    version: CollectionVersionRef,
    workflow: VersionRef,
    types: TypeModel,
    read: DefinitionReader,
) -> WorkflowPlanner:
    """What `workflow`'s steps are planned from, its pins read by `read`."""
    depth = context.item_files.definition_limits.maximum_workflow_depth
    flat = flatten_workflow(workflow, read, maximum_depth=depth)
    return WorkflowPlanner(
        flat,
        flat_step_declarations(context, searched_modules(context, version), flat),
        workflow_defaults_by_destination(flat, read),
        types,
    )
