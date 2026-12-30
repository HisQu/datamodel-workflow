"""`builtin:run_plan_units@1`: a reviewed plan's units as sub-Runs of one Workflow step (E4),
the batch owner's side of the tool turns' `BatchSteps` port.

The step runs the plan a review step of its own Run confirmed. It starts, or finds again,
the one batch of its Run, unit Workflow and plan digest (`parent_creation_key`), through
the existing batch runner: one child Thread per unit, in dependency order, with each
earlier part as context (W-15). It adds no scheduler.

The step's turn stays open while the batch runs. The tool hands the turn's claim to the
batch (`ParentStep`) and records nothing; each batch round renews the lease with that
token (`follow`), and once the batch is final it records the turn's result with it: every
unit's final output when all are done, a failure naming the units otherwise. A stop at any
point is recovered by the existing take-over: the turn's lease runs out, the tool runs
again under a newer claim, finds the same batch, and links it or returns its result. So a
resume reaches the same child Threads, and no completed paid call is made again.

Running the step again after its batch failed retries the failed units only, in the same
batch. A person who cancels the step cancels its batch.

A large batch needs its pins first where the project's rule `large_batch_pilot_above` is on
(R10; off by default): a plan with more plannable documents than the rule's number runs only
at a content version that passes the release gate (V14), and only with a unit Workflow
version vetted by a pilot: an earlier, completed batch of this project's steps at the same
Workflow and content version, with at least one unit result a curator accepted. The batch
records its pilot.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, final

from pydantic import ValidationError

from dmw.content.public.process import (
    ArtifactContent,
    BatchPlanContent,
    BatchRunContent,
    BatchRunUnit,
    ItemValue,
    ValueKind,
)
from dmw.content.public.project import ProjectItemKind
from dmw.data import CurationState, ResultKey
from dmw.kernel.checks import CheckStatus
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.fencing import FencingToken
from dmw.kernel.ids import TurnId
from dmw.kernel.refs import CollectionVersionRef, ThreadEntryRef, VersionRef
from dmw.threads.batches.domain.parent import ParentStep, parent_creation_key
from dmw.threads.batches.domain.settings import BatchSettings, HumanStepHandling, PerItemChangeSets
from dmw.threads.batches.domain.source import PlanBatchSource
from dmw.threads.batches.domain.states import BatchItemState, BatchState
from dmw.threads.batches.services.planning import BatchRequest
from dmw.threads.domain.entries import HumanInputPayload, HumanStepRequestedPayload
from dmw.threads.domain.lifecycles import TurnState
from dmw.threads.domain.turn_entries import ToolValueOutput
from dmw.threads.preparation.step_catalogue.batch_catalogue import (
    RUN_PLAN_UNITS_INTENT,
    RUN_PLAN_UNITS_PLAN,
    RUN_PLAN_UNITS_WORKFLOW,
)
from dmw.threads.protocol.tool_turns import ToolValue, tool_value_digest
from dmw.threads.services.tool_turns.batch_steps import DEFERRED, Deferred, UnitParts
from dmw.threads.services.tool_turns.builtin_claims import BuiltinTurnClaim, ClaimLost

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.kernel.ids import BatchId, ConnectorId, ProjectId, ThreadId
    from dmw.threads.batches import BatchRecord, BatchRuns
    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.domain.tool_turn_entries import ToolTurnRequestedPayload
    from dmw.threads.ports import ResultDecisions
    from dmw.threads.services.dependencies import ServiceContext
    from dmw.threads.services.tool_turns.builtin_claims import BuiltinTurnClaims

_REVIEW_OUTPUT: Final = "review_output"
_PILOT_SEARCH: Final = 200


@final
class PlanUnitRuns:
    __slots__ = ("_batches", "_claims", "_context", "_knowledge")

    def __init__(self, claims: BuiltinTurnClaims) -> None:
        self._claims = claims
        self._batches: BatchRuns | None = None
        self._context: ServiceContext | None = None
        self._knowledge: ResultDecisions | None = None

    def connect(
        self, batches: BatchRuns, context: ServiceContext, knowledge: ResultDecisions
    ) -> None:
        """Connected once the batch runs are built: they start the units' Threads."""
        self._batches = batches
        self._context = context
        self._knowledge = knowledge

    async def run(
        self, claim: BuiltinTurnClaim, request: ToolTurnRequestedPayload
    ) -> dict[str, ToolValue] | Deferred:
        batches, context = self._connected()
        turn = claim.turn
        workflow = _unit_workflow(request)
        child_inputs = _child_inputs(request)
        loaded = await context.runner.load(turn.thread_id)
        entry, plan = _reviewed_plan(loaded.path, request)
        key = parent_creation_key(
            str(turn.thread_id),
            str(workflow),
            plan_digest=plan.plan_digest,
            model=plan.model,
            corpus_version=plan.corpus_version,
            child_inputs=child_inputs,
        )
        batch = await batches.storage.batches.find_by_creation_key(key)
        previous = batch.parent if batch is not None else None
        if batch is None:
            pilot = await self._required_pins(loaded.thread.project_id, workflow, plan)
            batch = await batches.planning.create(
                BatchRequest(
                    project_id=loaded.thread.project_id,
                    title=loaded.thread.title,
                    workflow=workflow,
                    content_version=CollectionVersionRef.parse(plan.model),
                    corpus_version=CollectionVersionRef.parse(
                        plan.corpus_version or str(loaded.view.bindings.corpus_version)
                    ),
                    scope=None,
                    source=PlanBatchSource(kind="plan", reference=f"{turn.thread_id}#{entry}"),
                    settings=BatchSettings(
                        concurrency=None,
                        human_steps=HumanStepHandling.QUEUE,
                        change_sets=PerItemChangeSets(mode="per_item"),
                    ),
                    thread_settings=loaded.view.settings,
                    connector_id=_connector(loaded.thread.attached_connector),
                    actor=loaded.thread.host,
                    client_key=key,
                    pilot=pilot,
                    child_inputs=child_inputs,
                )
            )
        if (
            batch.state is not BatchState.CANCELLED
            and previous is not None
            and previous.turn_id != str(turn.turn_id)
        ):
            # Running the step again retries its failed units, before the batch is linked to
            # this turn. The first retry reopens the batch, so a stop in between finds the
            # earlier turn still linked and retries the rest whatever the batch's state;
            # retries only ever take failed units.
            await self._retry_failed(batch)
            batch = await batches.storage.batches.find(batch.batch_id) or batch
        linked = await batches.storage.batches.link_parent(
            batch.batch_id,
            ParentStep(
                thread_id=str(turn.thread_id), turn_id=str(turn.turn_id), token=claim.token.value
            ),
            now=context.now(),
        )
        if linked is None:
            raise ClaimLost
        match linked.state:
            case BatchState.PLANNED:
                await batches.controls.start(linked.batch_id, linked.created_by)
            case BatchState.COMPLETED:
                return await self.outputs(linked)
            case BatchState.FAILED | BatchState.CANCELLED:
                raise await self._failure(linked)
            case _:
                pass
        return DEFERRED

    async def settled(
        self, batch_id: BatchId
    ) -> tuple[BuiltinTurnClaim, dict[str, ToolValue] | DmwError] | None:
        """After a batch round: renew the parent turn's lease with the batch's token, and
        once the batch is final, the turn's result to record with that claim. `None` when
        there is nothing to record: the batch runs on, or a newer claim holds the turn, or
        its result is kept already. A person who cancelled the step cancels the batch."""
        batches, context = self._connected()
        batch = await batches.storage.batches.find(batch_id)
        parent = batch.parent if batch is not None else None
        turn = (
            await context.storage.turns.find(TurnId.parse(parent.turn_id))
            if parent is not None
            else None
        )
        if batch is None or parent is None or turn is None:
            return None
        claim = BuiltinTurnClaim(turn, FencingToken(parent.token))
        cancelled = turn.cancel_reason is not None
        if not batch.state.is_final:
            # The batch runs on: renew the step's lease. A person who cancelled the step
            # stops its batch; the cancel's own follow records the step's result. A step
            # cancelled and ended by a stop without it leaves nothing waiting for it.
            held = await self._claims.confirm(claim) if turn.is_open else None
            if (held is not None and held.state is TurnState.CANCELLING) or (
                not turn.is_open and cancelled
            ):
                await batches.controls.cancel(batch_id, batch.created_by)
            return None
        if not turn.is_open or turn.lease_token != claim.token:
            return None
        # A step the person cancelled ends cancelled, even if its last unit finished first.
        result = (
            await self.outputs(batch)
            if batch.state is BatchState.COMPLETED and turn.state is not TurnState.CANCELLING
            else await self._failure(batch, cancelled=turn.state is TurnState.CANCELLING)
        )
        return claim, result

    async def advance(self, thread_id: ThreadId) -> None:
        """Let the Run go on once its step's result is recorded."""
        _, context = self._connected()
        await context.runner.advance(thread_id)

    async def run_units(
        self, run_thread: ThreadId, plan_digest: str, unit_threads: set[ThreadId]
    ) -> UnitParts:
        """The units of the batch a step of `run_thread` ran for the plan, as they are now."""
        batches, _ = self._connected()
        return await batches.execution.run_units(run_thread, plan_digest, unit_threads)

    async def outputs(self, batch: BatchRecord) -> dict[str, ToolValue]:
        """A completed batch's result: each unit's final output, labelled with the unit."""
        batches, _ = self._connected()
        plan = batch.plan
        if plan is None:
            raise DmwError(ErrorCode.INTERNAL_ERROR, "A step's batch has no plan.")
        items = {
            item.plan_unit.unit: item
            for item in await batches.storage.items.all_of(batch.batch_id)
            if item.plan_unit is not None
        }
        units: list[BatchRunUnit] = []
        for unit in plan.units:
            item = items.get(unit.unit)
            found = await batches.execution.final_output(item) if item is not None else None
            if item is None or item.thread_id is None or found is None:
                raise DmwError(
                    ErrorCode.INTERNAL_ERROR,
                    "A completed unit has no final output.",
                    details={"unit": unit.unit},
                )
            units.append(BatchRunUnit(unit=unit.unit, thread=str(item.thread_id), output=found[0]))
        refs: JsonValue = [{"ref": unit.output, "score": 1.0, "label": unit.unit} for unit in units]
        run = BatchRunContent(
            format="dmw-batch-run/1",
            batch=str(batch.batch_id),
            plan_digest=plan.plan_digest,
            workflow=batch.workflow,
            units=tuple(units),
            pilot=str(batch.pilot) if batch.pilot is not None else None,
        )
        return {
            "units": ToolValue(
                kind=ValueKind.ITEM_REFS, value=refs, digest=tool_value_digest(refs)
            ),
            "run": _artifact("Units run", "dmw-batch-run/1", run.model_dump(mode="json")),
        }

    async def _required_pins(
        self, project_id: ProjectId, workflow: VersionRef, plan: BatchPlanContent
    ) -> BatchId | None:
        """Under the project's rule, a large plan's pilot batch; refused without a released
        content version or a pilot. Smaller batches are the pilots."""
        batches, context = self._connected()
        above = await batches.large_batches.pilot_above(project_id)
        unplannable = {vita.vita for vita in plan.unplannable}
        plannable = [source.vita for source in plan.sources if source.vita not in unplannable]
        if above is None or len(plannable) <= above:
            return None
        version = CollectionVersionRef.parse(plan.model)
        gate = (await context.content.project_change_sets.model_version_checks(version)).model
        if gate.status is not CheckStatus.PASSED:
            raise DmwError(
                ErrorCode.ILLEGAL_STATE_TRANSITION,
                f"This project's batches of more than {above} documents run at a released "
                f"content version; the checks of {version} did not pass "
                f"({gate.status.value}).",
                details={"field": "plan", "status": gate.status.value},
            )
        for earlier in await batches.storage.batches.list_of_project(
            project_id, started_by=None, limit=_PILOT_SEARCH
        ):
            if (
                earlier.parent is not None
                and earlier.workflow == str(workflow)
                and earlier.content_version == plan.model
                and earlier.state is BatchState.COMPLETED
                and await self._has_accepted_result(earlier)
            ):
                return earlier.batch_id
        raise DmwError(
            ErrorCode.ILLEGAL_STATE_TRANSITION,
            f"This project's batches of more than {above} documents need a pilot first: a "
            "smaller run of this unit Workflow version at this content version, with a "
            "result a curator accepted.",
            details={"field": "plan", "workflow": str(workflow), "model": plan.model},
        )

    async def _has_accepted_result(self, batch: BatchRecord) -> bool:
        batches, _ = self._connected()
        if self._knowledge is None:
            return False
        for item in await batches.storage.items.all_of(batch.batch_id):
            found = await batches.execution.final_output(item)
            if found is None:
                continue
            ref = ThreadEntryRef.parse(found[0])
            try:
                record = await self._knowledge.view(ResultKey(ref.thread_id, ref.entry_number, 0))
            except DmwError:
                continue
            if record.state is CurationState.ACCEPTED:
                return True
        return False

    async def _retry_failed(self, batch: BatchRecord) -> None:
        batches, _ = self._connected()
        for item in await batches.storage.items.all_of(batch.batch_id):
            if item.state is BatchItemState.FAILED:
                await batches.controls.retry_item(batch.batch_id, item.key.index, batch.created_by)

    async def _failure(self, batch: BatchRecord, *, cancelled: bool = False) -> DmwError:
        batches, _ = self._connected()
        failed = [
            item.plan_unit.unit
            for item in await batches.storage.items.all_of(batch.batch_id)
            if item.plan_unit is not None
            and item.state in {BatchItemState.FAILED, BatchItemState.CANCELLED}
        ]
        if cancelled or batch.state is BatchState.CANCELLED:
            return DmwError(
                ErrorCode.ILLEGAL_STATE_TRANSITION,
                "The units' batch was cancelled. Its finished units stay; a revised plan "
                "starts a new batch.",
                details={"batch_id": str(batch.batch_id), "units": ", ".join(failed)},
            )
        return DmwError(
            ErrorCode.TOOL_FAILED,
            "Some units failed. Run this step again to retry them; finished units are kept.",
            details={"batch_id": str(batch.batch_id), "units": ", ".join(failed)},
        )

    def _connected(self) -> tuple[BatchRuns, ServiceContext]:
        if self._batches is None or self._context is None:
            raise DmwError(ErrorCode.TOOL_RUNTIME_UNAVAILABLE, "Batch runs are not connected.")
        return self._batches, self._context


def _unit_workflow(request: ToolTurnRequestedPayload) -> VersionRef:
    """The exact Workflow each unit runs: the pinned item the step's `workflow` input
    names, a pin the definition's references read (ADR-0032 D8)."""
    bound = request.run.inputs.get(RUN_PLAN_UNITS_WORKFLOW)
    value = bound.value if bound is not None else None
    msg = "The step's workflow input names no exact Workflow version."
    try:
        item = ItemValue.model_validate(value)
    except ValidationError as error:
        raise DmwError(
            ErrorCode.OUTPUT_INVALID, msg, details={"input": RUN_PLAN_UNITS_WORKFLOW}
        ) from error
    if item.ref is None or item.kind is not ProjectItemKind.WORKFLOW:
        raise DmwError(ErrorCode.OUTPUT_INVALID, msg, details={"input": RUN_PLAN_UNITS_WORKFLOW})
    return VersionRef.parse(item.ref)


def _child_inputs(request: ToolTurnRequestedPayload) -> dict[str, JsonValue]:
    """What every unit's Run starts with as its Workflow inputs: the research intent, if
    the step reads one (R4)."""
    intent = request.run.inputs.get(RUN_PLAN_UNITS_INTENT)
    if intent is None or intent.value in {None, ""}:
        return {}
    return {RUN_PLAN_UNITS_INTENT: intent.value}


def _reviewed_plan(
    path: tuple[ThreadEntry, ...], request: ToolTurnRequestedPayload
) -> tuple[int, BatchPlanContent]:
    """The last confirmed `review_output` answer before the request whose result is the
    plan the step reads: the frozen plan (E-1). A plan no review of this Run confirmed is
    refused before any batch exists."""
    bound = request.run.inputs.get(RUN_PLAN_UNITS_PLAN)
    if bound is None:
        msg = "The step reads no plan."
        raise _invalid(msg)
    questions: dict[int, HumanStepRequestedPayload] = {}
    found: int | None = None
    for entry in path:
        number, payload = entry.number, entry.payload
        if number > request.based_on_entry:
            continue
        if isinstance(payload, HumanStepRequestedPayload):
            questions[number] = payload
        elif (
            isinstance(payload, HumanInputPayload)
            and isinstance(payload.result, ToolValueOutput)
            and payload.result.value_kind is ValueKind.ITEM
            and payload.result.value == bound.value
        ):
            question = questions.get(payload.answers_entry)
            if question is not None and question.response.get("kind") == _REVIEW_OUTPUT:
                found = number
    if found is None or not isinstance(bound.value, dict):
        msg = "The step runs only a plan a review step of this Run confirmed."
        raise _invalid(msg)
    try:
        artifact = ArtifactContent.model_validate(bound.value.get("content"))
        if artifact.schema_name != "dmw-batch-plan/1":
            msg = "The reviewed item is not a batch plan."
            raise _invalid(msg)
        return found, BatchPlanContent.model_validate(artifact.content)
    except ValidationError as error:
        msg = "The reviewed plan is invalid."
        raise _invalid(msg) from error


def _connector(connector: ConnectorId | None) -> ConnectorId:
    if connector is None:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "Attach a connector to the Run: its units run there.",
            details={"field": "attached_connector"},
        )
    return connector


def _artifact(name: str, schema: str, content: JsonValue) -> ToolValue:
    artifact = ArtifactContent.model_validate(
        {
            "kind": "artifact",
            "name": name,
            "media_type": "application/json",
            "schema": schema,
            "derived_from": [],
            "content": content,
        }
    )
    value: JsonValue = {
        "ref": None,
        "kind": "artifact",
        "content": artifact.model_dump(mode="json", by_alias=True),
    }
    return ToolValue(kind=ValueKind.ITEM, value=value, digest=tool_value_digest(value))


def _invalid(message: str) -> DmwError:
    return DmwError(ErrorCode.OUTPUT_INVALID, message, details={"input": "plan"})
