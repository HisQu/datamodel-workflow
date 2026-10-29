"""What a project's steps and Workflows take and give, and which of them fit (ADR-0032 D2,
D3, D7; built provisionally, awaiting acceptance).

The one owner of the listings a picker shows (F36) and of the answer to "what fits".
Every listing reads the project's content version and the library versions it pins, as a
run at that version reads them (PG-5). The rules of what fits are in
`process/declarations/fitting.py`; this service applies them to what a project can use:

- `compatible_processes(available kinds, wanted output)`: the steps and Workflows the kinds
  at hand can feed and that give the wanted output (F33, F36, F37); `eligible_workflows`,
  their Workflows only, also started from a part of what is at hand (F123).
- `prepare(intent)`: the eligible Workflows, each with its inputs, their values and value
  sources (D4, without presets), its readiness, the reasons Run is disabled, and its start
  form as JSON Schema (F28, F31). A Workflow the intent names is prepared even when it is
  not eligible, so its reasons say why, but only one the project can use at the version.
  Each comes with its steps' plans before anything ran (`input_sources.py`): which step
  fills which input, what each step waits for, and the step inputs nothing fills, which
  the start asks for by destination (Johannes, 27 Oct, point 8).
- `step_plans(version, workflow, facts)`: the same plans for a Thread, with what has run.
- `type_model(version)`: the data types of the version's pinned closure, the core's and
  those of its own and its libraries' ontology modules (D1), which every fit reads.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from types import MappingProxyType
from typing import TYPE_CHECKING, final

from dmw.content.domain.collections import CollectionKind
from dmw.content.process.datatypes.type_model import core_types
from dmw.content.process.declarations.fitting import (
    DisabledCode,
    DisabledReason,
    Readiness,
    ValueSource,
    is_context_input,
    readiness,
    step_fits,
    unresolved,
    workflow_defaults_at,
    workflow_defaults_by_destination,
    workflow_eligible,
)
from dmw.content.process.declarations.form_schema import form_schema
from dmw.content.process.declarations.input_sources import (
    AskedInput,
    StepPlan,
    WiringFacts,
    step_plans,
    with_prompts,
)
from dmw.content.process.declarations.model import DESTINATION_SEPARATOR
from dmw.content.process.flattening import flatten_workflow
from dmw.content.services.context import in_worker_thread
from dmw.content.services.process.model_closure import model_closure
from dmw.content.services.process.process_listing import (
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
from dmw.content.services.process.project_libraries import searched_modules
from dmw.content.services.process.run_versions import definition_reader
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Mapping

    from pydantic import JsonValue

    from dmw.content.process.datatypes.type_model import TypeModel
    from dmw.content.process.datatypes.type_refs import GivenType, TypeRef
    from dmw.content.process.declarations.model import WorkflowInputDeclaration
    from dmw.content.project.item_files import ItemFileCodec
    from dmw.content.services.context import ContentContext
    from dmw.content.services.process.model_closure import ModelClosure
    from dmw.content.services.process.project_libraries import ProjectLibraryService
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
    """This run's values, by exposed input name, or by destination for a step input no
    exposed input fills (one the start asks for)."""


@dataclass(frozen=True, slots=True)
class PreparedWorkflow:
    entry: WorkflowListingEntry
    readiness: Readiness
    """Its exposed inputs, and the reasons Run is disabled, its steps' included."""
    steps: tuple[StepPlan, ...]
    """Each step's plan before anything ran."""
    asked: tuple[AskedInput, ...]
    """The step inputs no exposed input fills that need a value from the start: a required
    one nothing fills, or one given by destination."""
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
        started_from: tuple[GivenType, ...] | None = None,
    ) -> tuple[WorkflowListingEntry, ...]:
        """`workflow_eligible` over the listing; `started_from`: the part a start begins with."""
        workflows = await self.list_workflows(version, text_filter=None)
        types = await self.type_model(version)
        return tuple(
            entry
            for entry in workflows.workflows
            if entry.declarations.resolved
            and workflow_eligible(
                entry.declarations.inputs,
                entry.declarations.outputs,
                available,
                wanted_output,
                types,
                started_from=started_from,
            )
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
        prepared = tuple(_prepared(entry, intent, types) for entry in entries)
        if intent.workflow is not None:
            # The Workflow picked first is shown step by step, its prompts prefilled (F56).
            prepared = await in_worker_thread(lambda: self._with_prompts(intent.version, prepared))
        return Preparation(version=intent.version, workflows=prepared)

    async def type_model(self, version: CollectionVersionRef) -> TypeModel:
        """The data types of the version's pinned closure (D1)."""
        context = self._context

        def build() -> TypeModel:
            closure = model_closure(context, version)
            return context.process_graphs.type_model(
                version, lambda: closure_types(closure, context.item_files)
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
        by_name, by_destination = _by_name_and_destination(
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

    async def step_plans(
        self, version: CollectionVersionRef, workflow: VersionRef, facts: WiringFacts
    ) -> tuple[StepPlan, ...]:
        """Each step's plan, pins resolved as a run at `version`, with what has run
        (`facts`): the one answer a Thread's current and upcoming steps render."""
        types = await self.type_model(version)

        def plan() -> tuple[StepPlan, ...]:
            searched = searched_modules(self._context, version)
            read = definition_reader(searched, self._context.item_files)
            depth = self._context.item_files.definition_limits.maximum_workflow_depth
            flat = flatten_workflow(workflow, read, maximum_depth=depth)
            plans = step_plans(
                flat,
                flat_step_declarations(self._context, searched, flat),
                workflow_defaults_by_destination(flat, read),
                facts,
                types=types,
            )
            return with_prompts(plans, flat, read)

        return await in_worker_thread(plan)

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


def closure_types(closure: ModelClosure, codec: ItemFileCodec) -> TypeModel:
    """The data types of the closure's core and of all its modules, domain and process
    extensions alike. Synchronous."""
    return core_types(closure.core.vocabulary.turtle).extended(
        triple
        for module in closure.modules()
        for triple in codec.rdf.parse(module.content).graph.triples
    )


def _prepared(
    entry: WorkflowListingEntry, intent: PrepareIntent, types: TypeModel
) -> PreparedWorkflow:
    exposed = entry.declarations.inputs
    by_name, by_destination = _by_name_and_destination(exposed, intent.values)
    step_defaults: dict[str, JsonValue] = {
        f"{key}{DESTINATION_SEPARATOR}{declaration.name}": declaration.default
        for key, declarations in entry.step_declarations.items()
        for declaration in declarations.inputs
        if declaration.default is not None
    }
    prepared = readiness(
        exposed, intent.available, by_name, step_defaults, entry.workflow_defaults, types=types
    )
    plans: tuple[StepPlan, ...] = ()
    if entry.flat is not None:
        values = {
            **by_destination,
            **{item.destination: by_name[item.name] for item in exposed if item.name in by_name},
        }
        facts = WiringFacts(available=intent.available, values=values)
        plans = step_plans(
            entry.flat, entry.step_declarations, entry.workflow_defaults, facts, types=types
        )
    asked = _asked_at_start(plans, frozenset(item.destination for item in exposed), types)
    reasons = (
        *(() if entry.declarations.resolved else (unresolved(),)),
        *prepared.reasons,
        *_unknown_destinations(by_destination, plans),
        *(_at_destination(reason, item) for item in asked for reason in _reasons_of(plans, item)),
    )
    return PreparedWorkflow(
        entry=entry,
        readiness=Readiness(inputs=prepared.inputs, reasons=reasons),
        steps=plans,
        asked=asked,
        form_schema=form_schema(prepared.inputs, types, asked),
    )


def _by_name_and_destination(
    exposed: tuple[WorkflowInputDeclaration, ...], values: Mapping[str, JsonValue]
) -> tuple[dict[str, JsonValue], dict[str, JsonValue]]:
    """This start's values by exposed input name, and by destination for the step inputs
    no exposed input fills. A value given by the destination of an exposed input is that
    input's, so it is checked as that input."""
    exposed_at = {item.destination: item.name for item in exposed}
    by_name: dict[str, JsonValue] = {}
    by_destination: dict[str, JsonValue] = {}
    for key, value in values.items():
        if key in exposed_at:
            by_name[exposed_at[key]] = value
        elif DESTINATION_SEPARATOR in key:
            by_destination[key] = value
        else:
            by_name[key] = value
    return by_name, by_destination


def _asked_at_start(
    plans: tuple[StepPlan, ...], exposed: frozenset[str], types: TypeModel
) -> tuple[AskedInput, ...]:
    """The step inputs the start asks for that no exposed input fills: a required one
    nothing fills, and one given a value by destination. Context inputs are the Thread's
    bindings, which what the start starts from fills."""
    return tuple(
        asked
        for plan in plans
        for item in plan.inputs
        if (asked := AskedInput(step_key=plan.key, input=item)).destination not in exposed
        and not is_context_input(item.declaration, types)
        and (
            (item.source is ValueSource.MISSING and item.declaration.required)
            or item.source is ValueSource.RUN_VALUE
        )
    )


def _reasons_of(plans: tuple[StepPlan, ...], asked: AskedInput) -> tuple[DisabledReason, ...]:
    plan = next(plan for plan in plans if plan.key == asked.step_key)
    return tuple(reason for reason in plan.reasons if reason.input == asked.input.declaration.name)


def _at_destination(reason: DisabledReason, asked: AskedInput) -> DisabledReason:
    """A step's reason about an input the start asks for, naming it by destination."""
    return DisabledReason(reason.code, asked.destination, reason.accepts, reason.source)


def _unknown_destinations(
    values: Mapping[str, JsonValue], plans: tuple[StepPlan, ...]
) -> tuple[DisabledReason, ...]:
    """A value by destination that fills no step input."""
    taken = {
        f"{plan.key}{DESTINATION_SEPARATOR}{item.declaration.name}"
        for plan in plans
        for item in plan.inputs
        if item.source is ValueSource.RUN_VALUE
    }
    return tuple(
        DisabledReason(DisabledCode.UNKNOWN_INPUT, name, ()) for name in values if name not in taken
    )
