"""Built-in tools: tool turns the server runs itself (processes.md P-3, ADR-0015).

A built-in tool turn is queued like any turn but never sent to a connector. The runner
calls `run_queued` after each round: it claims the Thread's queued built-in turn with a
lease and a fencing token (`BuiltinTurnClaims`, so no two tasks or processes both run
it), runs the tool inside the module that owns the data while it holds the lease, and
records the result like a connector's if it still holds the claim.

`builtin:run_checks@1` checks the head of the change set its input names with module B's
check run (SHACL shapes, competency questions, consistency and unsatisfiable classes,
through D's check contract), and outputs the report as a `check_report`. Without a change
set it checks the merged model version the Thread is bound to, as a release's gate (V14).
Given instance data instead, it runs the check that data's acceptance runs (E3): the terms,
the reasoning, then the shapes, at the data's own model version.

`builtin:merge_change_set@1` merges what a curator asked to merge in a review step
(`ChangeSetMerges`, ADR-0026-D2).

`builtin:release_dataset@1` and `builtin:export_release@1` release, and publish, what a
person confirmed in the review step of "Release the knowledge data" (`ReleaseEffects`).
`builtin:publish_ontology_release@1` publishes the ontology module release a person
confirmed in "Release an ontology module" (`OntologyReleaseEffects`).

`builtin:select_ontology_slice@1` asks module B for the ontology slice of an entry (content
D-19); it reads only, so it is run again after a stop.

Once a claim's lease runs out, after a stop or a stall, the next sweep of any process takes
the turn over (`take_over`, in the runner's background) and recovers it. A result its
holder kept on the turn's record is delivered by `TurnResults.recover`, never run again.
Otherwise it is run again only where the effect's owner says whether it happened: the
checks write only their run, module B's recorded merge decision is its durable intent,
fenced by the claim's token, and module D's release and publication are idempotent by their
own keys; and only if no one cancelled it (Q-5, built provisionally, awaiting acceptance).
Any other built-in turn is recorded as interrupted; a person decides whether to run it again
(ADR-0026-D5).

The memory cleanup's four tools (`builtin:flag_unused_memories@1` and its siblings,
memory.md MEM-6) run in the Thread's project through `MemoryCleanupTools`.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Final, final

from pydantic import ValidationError

from dmw.content.public.process import BuiltinToolRef, ValueKind
from dmw.kernel.checks import ReasoningProfile
from dmw.kernel.errors import DmwError, ErrorCode, to_dmw_error
from dmw.kernel.ids import ChangeSetId
from dmw.kernel.refs import CollectionVersionRef
from dmw.kernel.structured_logging import log_fields
from dmw.threads.domain.lifecycles import TurnState
from dmw.threads.domain.tool_turn_entries import (
    ToolRunOutcome,
    ToolRuntimeUsed,
    ToolTurnRequestedPayload,
)
from dmw.threads.domain.turn_entries import InstanceDataSet, StepOutputPayload, ToolValueOutput
from dmw.threads.preparation.step_catalogue.batch_catalogue import BATCH_TOOLS, RUN_PLAN_UNITS
from dmw.threads.preparation.step_catalogue.catalogue import (
    CHECK_REPORT_OUTPUT,
    CHECKED_CHANGE_SET_INPUT,
    CHECKED_INSTANCE_DATA_INPUT,
    MERGE_CHANGE_SET,
    REASONING_PROFILE_PARAMETER,
    RUN_CHECKS,
)
from dmw.threads.preparation.step_catalogue.ontology_release_catalogue import (
    ONTOLOGY_RELEASE_TOOLS,
)
from dmw.threads.preparation.step_catalogue.ontology_slice_catalogue import SELECT_ONTOLOGY_SLICE
from dmw.threads.preparation.step_catalogue.release_catalogue import RELEASE_TOOLS
from dmw.threads.protocol.tool_turns import ToolValue, tool_value_digest
from dmw.threads.protocol.turns import ProviderContact, TurnOutcome
from dmw.threads.protocol.values import format_timestamp
from dmw.threads.services.tool_turns.batch_tools import BatchTools
from dmw.threads.services.tool_turns.builtin_claims import BuiltinTurnClaim, ClaimLost
from dmw.threads.services.tool_turns.change_set_merges import ChangeSetMerges
from dmw.threads.services.tool_turns.memory_cleanup_tools import MemoryCleanupTools, is_cleanup_tool
from dmw.threads.services.tool_turns.ontology_release_effects import OntologyReleaseEffects
from dmw.threads.services.tool_turns.ontology_slice_tool import ontology_slice_outputs
from dmw.threads.services.tool_turns.plan_unit_runs import Deferred, PlanUnitRuns
from dmw.threads.services.tool_turns.release_effects import ReleaseEffects
from dmw.threads.services.tool_turns.tool_turn_results import (
    TOOL_OUTPUT_KEY_PREFIX,
    tool_turn_request,
)
from dmw.threads.services.turns.turn_results import EMPTY_USAGE

if TYPE_CHECKING:
    from collections.abc import Callable
    from datetime import datetime

    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.content.public.project import CheckRun
    from dmw.content.public.services import VersionChecks
    from dmw.kernel.checks import CheckResult
    from dmw.kernel.ids import BatchId, ThreadId
    from dmw.threads.batches import BatchRuns
    from dmw.threads.domain.turn_record import TurnRecord
    from dmw.threads.frozen_scopes.service import SourceInputs
    from dmw.threads.persistence.storage import ThreadsStorage
    from dmw.threads.ports import (
        ChangeSetCuration,
        ReleasePermission,
        ReleasePublisher,
        ResultDecisions,
    )
    from dmw.threads.services.dependencies import ServiceContext
    from dmw.threads.services.thread_log.log import ThreadLog
    from dmw.threads.services.tool_turns.builtin_claims import BuiltinTurnClaims
    from dmw.threads.services.tool_turns.release_effects import KnowledgeReleases
    from dmw.threads.services.tool_turns.tool_turn_results import ToolTurnResults
    from dmw.threads.services.turns.turn_results import TurnResults

_logger: Final = logging.getLogger(__name__)

_RECONCILED_BY_OWNER: Final = frozenset(
    {
        RUN_CHECKS,
        MERGE_CHANGE_SET,
        SELECT_ONTOLOGY_SLICE,
        RUN_PLAN_UNITS,
        *RELEASE_TOOLS,
        *ONTOLOGY_RELEASE_TOOLS,
    }
)
"""Built-in tools safe to run again after a stop: their owner reconciles the effect (the
units' batch is found again by its key)."""


@final
class BuiltinToolRunner:
    __slots__ = (
        "_batch",
        "_claims",
        "_content",
        "_memory_cleanup",
        "_merges",
        "_now",
        "_ontology_releases",
        "_plan_units",
        "_releases",
        "_results",
        "_server_version",
        "_storage",
        "_turn_results",
    )

    def __init__(  # noqa: PLR0913 - explicit runner dependencies
        self,
        *,
        storage: ThreadsStorage,
        source_inputs: SourceInputs,
        content: ContentModule,
        results: ToolTurnResults,
        turn_results: TurnResults,
        log: ThreadLog,
        curation: ChangeSetCuration | None,
        claims: BuiltinTurnClaims,
        releases: KnowledgeReleases | None,
        release_permission: ReleasePermission | None,
        release_publisher: ReleasePublisher | None,
        server_version: str,
        now: Callable[[], datetime],
    ) -> None:
        self._batch = BatchTools(content, storage, source_inputs)
        self._claims = claims
        self._merges = ChangeSetMerges(content, storage, log, curation)
        self._releases = ReleaseEffects(storage, log, releases, release_permission)
        self._ontology_releases = OntologyReleaseEffects(
            storage, log, content, release_permission, release_publisher
        )
        self._storage = storage
        self._content = content
        self._results = results
        self._turn_results = turn_results
        self._server_version = server_version
        self._now = now
        self._memory_cleanup: MemoryCleanupTools | None = None
        self._plan_units = PlanUnitRuns(claims)

    def connect_batches(
        self, batches: BatchRuns, context: ServiceContext, knowledge: ResultDecisions
    ) -> None:
        """Connected after the batch runs are built: `run_plan_units` starts one."""
        self._plan_units.connect(batches, context, knowledge)
        self._batch.connect(batches.execution)

    async def follow_batch(self, batch_id: BatchId) -> None:
        """After a round of a batch a step runs: renew the step turn's lease, or record its
        result once the batch is final, and let the Run go on (E4)."""
        settled = await self._plan_units.settled(batch_id)
        if settled is None:
            return
        claim, result = settled
        if isinstance(result, DmwError):
            await self._failed(claim, result)
        else:
            await self._completed(claim, result, started=self._now())
        await self._plan_units.advance(claim.turn.thread_id)

    def connect_memory_cleanup(self, tools: MemoryCleanupTools) -> None:
        """Connected after the memories are built: they read Thread entries."""
        self._memory_cleanup = tools

    async def run_queued(self, thread_id: ThreadId) -> bool:
        for turn in await self._storage.turns.list_of_thread(thread_id, [TurnState.QUEUED]):
            if not turn.runs_on_server:
                continue
            claim = await self._claims.claim_queued(turn)
            if claim is None:
                return False
            await self._run(claim)
            return True
        return False

    async def expired(self) -> list[TurnRecord]:
        return await self._claims.expired()

    async def take_over(self, turn: TurnRecord) -> bool:
        """Claim `turn`, read as expired, and recover it at once, so that the new holder
        renews its lease from the start; False if another process took it first."""
        claim = await self._claims.take_over(turn)
        if claim is None:
            return False
        await self._recover(claim)
        return True

    async def _recover(self, claim: BuiltinTurnClaim) -> None:
        """A built-in turn whose holder stopped or stalled (its claim taken over, no result
        kept): finished from its result entry; from its outputs if it recorded them all
        before results were kept on its record; run again if it recorded none, its effect's
        owner reconciles it and no one cancelled it, since a cancelled turn never starts a
        new effect (Q-5); otherwise recorded as interrupted."""
        turn = claim.turn
        if await self._turn_results.deliver(turn) is not None:
            return
        request = await tool_turn_request(self._storage, turn)
        recorded = await self._recorded_outputs(turn, request)
        if recorded is not None and len(recorded) == len(request.run.outputs):
            await self._completed(claim, recorded, started=self._now())
            return
        if (
            not recorded
            and turn.state is not TurnState.CANCELLING
            and BuiltinToolRef.parse(request.run.tool) in _RECONCILED_BY_OWNER
        ):
            await self._run(claim)
            return
        await self._failed(
            claim,
            DmwError(
                ErrorCode.TURN_INTERRUPTED,
                "The server stopped while this built-in tool ran, so whether its work was "
                "done is unknown. Check, then run the step again if it is needed.",
            ),
        )

    async def _recorded_outputs(
        self, turn: TurnRecord, request: ToolTurnRequestedPayload
    ) -> dict[str, ToolValue] | None:
        """The outputs the turn recorded before a stop, by their own keys; `None` if none."""
        recorded: dict[str, ToolValue] = {}
        for name in request.run.outputs:
            stored = await self._storage.entries.find_by_key(
                turn.thread_id, f"{TOOL_OUTPUT_KEY_PREFIX}{turn.turn_id}:{name}"
            )
            payload = stored.entry().payload if stored is not None else None
            if isinstance(payload, StepOutputPayload) and isinstance(
                payload.output, ToolValueOutput
            ):
                output = payload.output
                recorded[name] = ToolValue(
                    kind=output.value_kind, value=output.value, digest=output.digest
                )
        return recorded or None

    async def _run(self, claim: BuiltinTurnClaim) -> None:
        turn = claim.turn
        started = self._now()
        try:
            async with self._claims.held(claim):
                request = await tool_turn_request(self._storage, turn)
                outputs = await self._outputs(claim, request)
        except ClaimLost:
            _left_to_newer_claim(claim)
            return
        except DmwError as error:
            await self._failed(claim, error)
            return
        except Exception as error:
            _logger.exception("A built-in tool failed", extra=log_fields(turn_id=str(turn.turn_id)))
            await self._failed(claim, to_dmw_error(error))
            return
        if isinstance(outputs, Deferred):
            # The units' batch holds the claim now and records the result (E4).
            return
        await self._completed(claim, outputs, started=started)

    async def _failed(self, claim: BuiltinTurnClaim, error: DmwError) -> None:
        try:
            await self._results.fail(claim.turn, error, fence=claim.token)
        except ClaimLost:
            _left_to_newer_claim(claim)

    async def _record(self, claim: BuiltinTurnClaim, run: ToolRunOutcome) -> None:
        """Record `run` if the claim still holds; the record's write is fenced by its token."""
        try:
            await self._results.record(claim.turn, run, fence=claim.token)
        except ClaimLost:
            _left_to_newer_claim(claim)

    async def _completed(
        self, claim: BuiltinTurnClaim, outputs: dict[str, ToolValue], *, started: datetime
    ) -> None:
        await self._record(
            claim,
            ToolRunOutcome(
                outcome=TurnOutcome.COMPLETED,
                outputs=outputs,
                runtime=ToolRuntimeUsed(
                    runtime="built_in", version=self._server_version, sdk_version=None
                ),
                memoized=False,
                usage=EMPTY_USAGE,
                provider_contact=ProviderContact.NONE,
                problem=None,
                connector_id=None,
                input_files={},
                started_at=format_timestamp(started),
                finished_at=format_timestamp(self._now()),
                reported_by="server",
            ),
        )

    async def _outputs(  # noqa: PLR0911 - one return per built-in tool family
        self, claim: BuiltinTurnClaim, request: ToolTurnRequestedPayload
    ) -> dict[str, ToolValue] | Deferred:
        turn = claim.turn
        tool = BuiltinToolRef.parse(request.run.tool)
        if tool == RUN_PLAN_UNITS:
            return await self._plan_units.run(claim, request)
        if tool in BATCH_TOOLS:
            return await self._batch.run(tool, turn.thread_id, request)
        if is_cleanup_tool(tool) and self._memory_cleanup is not None:
            thread = await self._storage.threads.find(turn.thread_id)
            if thread is None:
                raise DmwError(ErrorCode.THREAD_LOG_INVALID, "A tool turn's Thread is missing.")
            return await self._memory_cleanup.run(
                tool, thread.project_id, request.run.parameters, actor=turn.host
            )
        if tool == MERGE_CHANGE_SET:
            return await self._merges.run(claim, request)
        if tool in RELEASE_TOOLS:
            return await self._releases.run(tool, claim.turn, request)
        if tool in ONTOLOGY_RELEASE_TOOLS:
            return await self._ontology_releases.run(claim.turn, request)
        if tool == SELECT_ONTOLOGY_SLICE:
            return await ontology_slice_outputs(self._content, request)
        if tool != RUN_CHECKS:
            raise DmwError(
                ErrorCode.TOOL_RUNTIME_UNAVAILABLE,
                "This server has no such built-in tool.",
                details={"tool": request.run.tool},
            )
        return await self._check_outputs(request)

    async def _check_outputs(self, request: ToolTurnRequestedPayload) -> dict[str, ToolValue]:
        """`run_checks`: a change set's head, instance data as its acceptance checks it (E3),
        or without either the bound model version."""
        checked = request.run.inputs.get(CHECKED_CHANGE_SET_INPUT)
        instance_data = request.run.inputs.get(CHECKED_INSTANCE_DATA_INPUT)
        profile = request.run.parameters.get(REASONING_PROFILE_PARAMETER)
        if checked is not None and instance_data is not None:
            raise DmwError(
                ErrorCode.OUTPUT_INVALID,
                "run_checks checks a change set or instance data, not both.",
                details={"input": CHECKED_INSTANCE_DATA_INPUT},
            )
        if profile is not None and instance_data is None:
            raise DmwError(
                ErrorCode.OUTPUT_INVALID,
                "run_checks reasons in a chosen profile for instance data only, so far.",
                details={"parameter": REASONING_PROFILE_PARAMETER},
            )
        if instance_data is not None:
            report = await instance_data_report_value(
                self._content,
                instance_data.value,
                None if profile is None else ReasoningProfile(str(profile)),
            )
        elif checked is None:
            version = CollectionVersionRef.parse(request.versions_used.content_version)
            checks = await self._content.project_change_sets.model_version_checks(version)
            report = version_check_report_value(version, checks)
        else:
            change_set_id = (
                checked.value.get("change_set_id") if isinstance(checked.value, dict) else None
            )
            if not isinstance(change_set_id, str):
                raise DmwError(
                    ErrorCode.OUTPUT_INVALID,
                    "run_checks reads a change set from its input.",
                    details={"input": CHECKED_CHANGE_SET_INPUT},
                )
            run = await self._content.project_change_sets.run_checks(
                ChangeSetId.parse(change_set_id)
            )
            report = check_report_value(run)
        return {
            CHECK_REPORT_OUTPUT: ToolValue(
                kind=ValueKind.CHECK_REPORT, value=report, digest=tool_value_digest(report)
            )
        }


def _left_to_newer_claim(claim: BuiltinTurnClaim) -> None:
    _logger.warning(
        "Another process took this built-in turn over; this one records nothing",
        extra=log_fields(turn_id=str(claim.turn.turn_id), fencing_token=claim.token.value),
    )


def check_report_value(run: CheckRun) -> JsonValue:
    """A check run as a `check_report` value: overall status, what was checked, and each
    result with its findings; the process graph's results apart, when it was checked
    (process-governance.md PG-3)."""
    report = run.report
    value: dict[str, JsonValue] = {
        "status": run.status.value,
        "change_set_id": str(run.change_set_id),
        "check_run_id": str(run.check_run_id),
        "version": str(run.version),
        "engine": report.engine,
        "asserted_triple_count": report.asserted_triple_count,
        "inferred_triple_count": report.inferred_triple_count,
        "results": [_result_value(result) for result in report.results],
    }
    if run.process_report is not None:
        value["process_results"] = [_result_value(result) for result in run.process_report.results]
    return value


def version_check_report_value(version: CollectionVersionRef, checks: VersionChecks) -> JsonValue:
    """The checks of a merged model version as a `check_report` value: the model's results,
    which decide the status, and the process graph's beside them."""
    model = checks.model
    return {
        "status": model.status.value,
        "version": str(version),
        "engine": model.engine,
        "asserted_triple_count": model.asserted_triple_count,
        "inferred_triple_count": model.inferred_triple_count,
        "results": [_result_value(result) for result in model.results],
        "process_results": [_result_value(result) for result in checks.process.results],
    }


async def instance_data_report_value(
    content: ContentModule, value: JsonValue, reasoning_profile: ReasoningProfile | None
) -> JsonValue:
    """Instance data's checks as a `check_report` value (E3): module B's check, the one its
    acceptance runs, at its own data model version, with each statement's claim (R6) and in
    `reasoning_profile` (R8). `status` is the acceptance gate's verdict, so a report without
    the reasoning reads `cannot_run`; the problems are what keeps it from passing, the terms
    gate's and interpretive claims among them."""
    try:
        data = InstanceDataSet.model_validate(value)
    except ValidationError as error:
        raise DmwError(
            ErrorCode.OUTPUT_INVALID,
            "run_checks reads instance data from its input.",
            details={"input": CHECKED_INSTANCE_DATA_INPUT},
        ) from error
    version = CollectionVersionRef.parse(data.model)
    checked = await content.instance_data.check(
        version,
        prefixes="",
        statements=["\n".join(statement.triples) for statement in data.statements],
        claims=[statement.claim for statement in data.statements],
        reasoning_profile=reasoning_profile,
    )
    report = checked.report
    return {
        "status": checked.status.value,
        "version": str(version),
        "reasoning_profile": None if reasoning_profile is None else reasoning_profile.value,
        "engine": report.engine if report is not None else None,
        "asserted_triple_count": report.asserted_triple_count if report is not None else 0,
        "inferred_triple_count": report.inferred_triple_count if report is not None else None,
        "results": [] if report is None else [_result_value(result) for result in report.results],
        "problems": [
            {"index": problem.index, "reason": problem.reason} for problem in checked.problems
        ],
    }


def _result_value(result: CheckResult) -> JsonValue:
    return {
        "check_id": result.check_id,
        "kind": result.kind.value,
        "status": result.status.value,
        "title": result.title,
        "summary": result.summary,
        "cannot_run_reason": (result.cannot_run_reason.value if result.cannot_run_reason else None),
        "finding_count": result.finding_count,
        "findings": [
            {
                "message": finding.message,
                "severity": finding.severity.value,
                "focus": finding.focus,
                "rule": finding.rule,
            }
            for finding in result.findings
        ],
        "rule_set": (
            {"name": result.rule_set.name, "rules": list(result.rule_set.rules)}
            if result.rule_set is not None
            else None
        ),
    }
