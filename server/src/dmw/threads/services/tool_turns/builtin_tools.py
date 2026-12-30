"""Built-in tools: tool turns the server runs itself (processes.md P-3, ADR-0015).

A built-in tool turn is queued like any turn but never sent to a connector. The runner
calls `run_queued` after each round: it claims the Thread's queued built-in turn with a
lease and a fencing token (`BuiltinTurnClaims`, so no two tasks or processes both run
it), runs the tool inside the module that owns the data while it holds the lease, and
records the result like a connector's if it still holds the claim.

`builtin:run_checks@1` runs module B's checks and outputs their report (`check_tool`).

`builtin:run_plan_units@1` runs a reviewed plan's units as sub-Runs and waits for its batch,
which holds the turn's claim: the batch owner's `BatchSteps` (E4).

`builtin:check_annotations@1` checks the annotation set its input holds with the validator
every submission passes, and outputs that as a `check_report` (`annotation_check_tool.py`);
it reads only, so it is run again after a stop.

`builtin:save_annotations@1` stages the reviewed annotation set's artifact as a revision of a
change set, which `ToolProposals.revise` commits or proposes (`save_annotations_tool.py`); it
writes nothing itself, so it is run again after a stop.

`builtin:import_upstream_modules@1` reads the project's pinned upstream files at a newer
version and proposes the changed modules and pins as a change set under its step's key
(`upstream_import_tool.py`), so a run after a stop finds the same one.

`builtin:take_over_versions@1` stages the moves module B plans around one item as a new
change set, which `ToolProposals.revise` opens under the Run's key (`take_over_tool.py`); it
reads only, so it is run again after a stop.

`builtin:import_document_records@1` reads the uploaded document records file of the bound
source version and hands it on as the step's corpus import, which the step proposes
(`document_records_tool.py`); it writes nothing itself, so it is run again after a stop.

`builtin:merge_change_set@1` merges what a curator asked to merge in a review step
(`ChangeSetMerges`, ADR-0026-D2); `builtin:merge_corpus_import@1` merges an import Run's own
corpus change set as the person who answered its findings step (`CorpusImportMerges`).

`builtin:release_dataset@1` and `builtin:export_release@1` release, and publish, what a
person confirmed in the review step of "Release the knowledge data" (`ReleaseEffects`).
`builtin:publish_ontology_release@1` publishes the ontology module release a person
confirmed in "Release an ontology module" (`OntologyReleaseEffects`).

`builtin:propose_upstream_change@1` proposes a change set a curator asked to merge to its
pinned modules' upstream repository as a draft pull request (`UpstreamProposalEffects`).

`builtin:select_ontology_slice@1` asks module B for the ontology slice of an entry (content
D-19); it reads only, so it is run again after a stop.

Once a claim's lease runs out, after a stop or a stall, the next sweep of any process takes
the turn over (`take_over`, in the runner's background) and recovers it. A result its
holder kept on the turn's record is delivered by `TurnResults.recover`, never run again.
Otherwise it is run again only where the effect's owner says whether it happened: the
checks write only their run, module B's recorded merge decision is its durable intent,
fenced by the claim's token, and module D's release and publication are idempotent by their
own keys; and only if no one cancelled it.
Any other built-in turn is recorded as interrupted; a person decides whether to run it again
(ADR-0026-D5).

The memory cleanup's four tools (`builtin:flag_unused_memories@1` and its siblings,
memory.md MEM-6) run in the Thread's project through `MemoryCleanupTools`.
"""

from __future__ import annotations

import logging
from types import MappingProxyType
from typing import TYPE_CHECKING, Final, final

from dmw.content.public.process import BuiltinToolRef
from dmw.kernel.errors import DmwError, ErrorCode, to_dmw_error
from dmw.kernel.structured_logging import log_fields
from dmw.threads.domain.lifecycles import TurnState
from dmw.threads.domain.tool_turn_entries import (
    ToolRunOutcome,
    ToolRuntimeUsed,
    ToolTurnRequestedPayload,
)
from dmw.threads.domain.turn_entries import StepOutputPayload, ToolValueOutput
from dmw.threads.preparation.step_catalogue.batch_catalogue import BATCH_TOOLS, RUN_PLAN_UNITS
from dmw.threads.preparation.step_catalogue.catalogue import (
    CHECK_ANNOTATIONS,
    MERGE_CHANGE_SET,
    RUN_CHECKS,
    SAVE_ANNOTATIONS,
)
from dmw.threads.preparation.step_catalogue.derived_records_catalogue import (
    PUBLISH_DERIVED_RECORDS,
)
from dmw.threads.preparation.step_catalogue.document_records_catalogue import (
    IMPORT_DOCUMENT_RECORDS,
)
from dmw.threads.preparation.step_catalogue.import_merge_catalogue import MERGE_CORPUS_IMPORT
from dmw.threads.preparation.step_catalogue.ontology_release_catalogue import (
    ONTOLOGY_RELEASE_TOOLS,
)
from dmw.threads.preparation.step_catalogue.ontology_slice_catalogue import SELECT_ONTOLOGY_SLICE
from dmw.threads.preparation.step_catalogue.release_catalogue import RELEASE_TOOLS
from dmw.threads.preparation.step_catalogue.take_over_catalogue import TAKE_OVER_VERSIONS
from dmw.threads.preparation.step_catalogue.upstream_import_catalogue import (
    IMPORT_UPSTREAM_MODULES,
)
from dmw.threads.preparation.step_catalogue.upstream_proposal_catalogue import (
    PROPOSE_UPSTREAM_CHANGE,
)
from dmw.threads.protocol.tool_turns import ToolValue
from dmw.threads.protocol.turns import ProviderContact, TurnOutcome
from dmw.threads.protocol.values import format_timestamp
from dmw.threads.services.tool_turns.annotation_check_tool import annotation_check_outputs
from dmw.threads.services.tool_turns.batch_steps import Deferred
from dmw.threads.services.tool_turns.batch_tools import BatchTools
from dmw.threads.services.tool_turns.builtin_claims import BuiltinTurnClaim, ClaimLost
from dmw.threads.services.tool_turns.change_set_merges import ChangeSetMerges
from dmw.threads.services.tool_turns.check_tool import check_outputs
from dmw.threads.services.tool_turns.corpus_import_merges import CorpusImportMerges
from dmw.threads.services.tool_turns.derived_records_tool import (
    publish_derived_records_outputs,
)
from dmw.threads.services.tool_turns.document_records_tool import DocumentRecordsTool
from dmw.threads.services.tool_turns.memory_cleanup_tools import MemoryCleanupTools, is_cleanup_tool
from dmw.threads.services.tool_turns.ontology_release_effects import OntologyReleaseEffects
from dmw.threads.services.tool_turns.ontology_slice_tool import ontology_slice_outputs
from dmw.threads.services.tool_turns.release_effects import ReleaseEffects
from dmw.threads.services.tool_turns.save_annotations_tool import save_annotations_outputs
from dmw.threads.services.tool_turns.take_over_tool import take_over_outputs
from dmw.threads.services.tool_turns.tool_turn_results import (
    TOOL_OUTPUT_KEY_PREFIX,
    tool_turn_request,
)
from dmw.threads.services.tool_turns.upstream_import_tool import upstream_import_outputs
from dmw.threads.services.tool_turns.upstream_proposal_effects import UpstreamProposalEffects
from dmw.threads.services.turns.turn_results import EMPTY_USAGE

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Mapping
    from datetime import datetime

    from dmw.content import ContentModule
    from dmw.kernel.ids import BatchId, ThreadId
    from dmw.threads.domain.turn_record import TurnRecord
    from dmw.threads.frozen_scopes.service import SourceInputs
    from dmw.threads.persistence.storage import ThreadsStorage
    from dmw.threads.ports import (
        ChangeSetCuration,
        DraftPullRequests,
        RunPermissions,
    )
    from dmw.threads.services.thread_log.log import ThreadLog
    from dmw.threads.services.tool_turns.batch_steps import BatchSteps
    from dmw.threads.services.tool_turns.builtin_claims import BuiltinTurnClaims
    from dmw.threads.services.tool_turns.release_effects import KnowledgeReleases
    from dmw.threads.services.tool_turns.tool_turn_results import ToolTurnResults
    from dmw.threads.services.turns.turn_results import TurnResults

_logger: Final = logging.getLogger(__name__)

_RECONCILED_BY_OWNER: Final = frozenset(
    {
        RUN_CHECKS,
        CHECK_ANNOTATIONS,
        SAVE_ANNOTATIONS,
        IMPORT_UPSTREAM_MODULES,
        TAKE_OVER_VERSIONS,
        IMPORT_DOCUMENT_RECORDS,
        MERGE_CHANGE_SET,
        MERGE_CORPUS_IMPORT,
        SELECT_ONTOLOGY_SLICE,
        RUN_PLAN_UNITS,
        PUBLISH_DERIVED_RECORDS,
        *RELEASE_TOOLS,
        *ONTOLOGY_RELEASE_TOOLS,
        PROPOSE_UPSTREAM_CHANGE,
    }
)
"""Built-in tools safe to run again after a stop: their owner reconciles the effect (the
units' batch is found again by its key)."""


@final
class BuiltinToolRunner:
    __slots__ = (
        "_batch",
        "_batch_steps",
        "_claims",
        "_content",
        "_import_merges",
        "_memory_cleanup",
        "_merges",
        "_now",
        "_ontology_releases",
        "_records",
        "_releases",
        "_results",
        "_server_version",
        "_storage",
        "_turn_results",
        "_upstream_proposals",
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
        run_permissions: RunPermissions | None,
        draft_pull_requests: DraftPullRequests | None,
        server_version: str,
        now: Callable[[], datetime],
    ) -> None:
        self._batch = BatchTools(content, storage, source_inputs)
        self._claims = claims
        self._merges = ChangeSetMerges(content, storage, log, curation)
        self._import_merges = CorpusImportMerges(content, storage, log, curation)
        self._records = DocumentRecordsTool(content, results.uploads)
        self._releases = ReleaseEffects(storage, log, releases, run_permissions)
        self._ontology_releases = OntologyReleaseEffects(
            storage, log, content, run_permissions, draft_pull_requests
        )
        self._upstream_proposals = UpstreamProposalEffects(
            storage, log, content, run_permissions, draft_pull_requests
        )
        self._storage = storage
        self._content = content
        self._results = results
        self._turn_results = turn_results
        self._server_version = server_version
        self._now = now
        self._memory_cleanup: MemoryCleanupTools | None = None
        self._batch_steps: BatchSteps | None = None

    def connect_batches(self, steps: BatchSteps) -> None:
        """Connected after the batch runs are built: `run_plan_units` starts one."""
        self._batch_steps = steps
        self._batch.connect(steps)

    async def follow_batch(self, batch_id: BatchId) -> None:
        """After a round of a batch a step runs: renew the step turn's lease, or record its
        result once the batch is final, and let the Run go on (E4)."""
        if self._batch_steps is None:
            return
        settled = await self._batch_steps.settled(batch_id)
        if settled is None:
            return
        claim, result = settled
        if isinstance(result, DmwError):
            await self._failed(claim, result)
        else:
            await self._completed(claim, result, started=self._now())
        await self._batch_steps.advance(claim.turn.thread_id)

    def connect_memory_cleanup(self, tools: MemoryCleanupTools) -> None:
        """Connected after the memories are built: they read Thread entries."""
        self._memory_cleanup = tools

    async def queued(self, thread_id: ThreadId) -> bool:
        turns = await self._storage.turns.list_of_thread(thread_id, [TurnState.QUEUED])
        return any(turn.runs_on_server for turn in turns)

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
            if self._batch_steps is None:
                raise DmwError(ErrorCode.TOOL_RUNTIME_UNAVAILABLE, "Batch runs are not connected.")
            return await self._batch_steps.run(claim, request)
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
        if tool == IMPORT_DOCUMENT_RECORDS:
            return await self._records.run(turn, request)
        if tool == MERGE_CORPUS_IMPORT:
            return await self._import_merges.run(turn, request)
        if tool in RELEASE_TOOLS:
            return await self._releases.run(tool, claim.turn, request)
        if tool in ONTOLOGY_RELEASE_TOOLS:
            return await self._ontology_releases.run(claim.turn, request)
        if tool == PROPOSE_UPSTREAM_CHANGE:
            return await self._upstream_proposals.run(claim.turn, request)
        content_tool = _CONTENT_TOOLS.get(tool)
        if content_tool is None:
            raise DmwError(
                ErrorCode.TOOL_RUNTIME_UNAVAILABLE,
                "This server has no such built-in tool.",
                details={"tool": request.run.tool},
            )
        return await content_tool(self._content, turn, request)


type _ContentTool = Callable[
    [ContentModule, TurnRecord, ToolTurnRequestedPayload], Awaitable[dict[str, ToolValue]]
]


async def _save_annotations(
    content: ContentModule, turn: TurnRecord, request: ToolTurnRequestedPayload
) -> dict[str, ToolValue]:
    return await save_annotations_outputs(
        content, request, project_id=turn.project_id, thread_id=turn.thread_id
    )


_CONTENT_TOOLS: Final[Mapping[BuiltinToolRef, _ContentTool]] = MappingProxyType(
    {
        RUN_CHECKS: lambda content, turn, request: check_outputs(
            content, request, project_id=turn.project_id
        ),
        CHECK_ANNOTATIONS: lambda content, _turn, request: annotation_check_outputs(
            content, request
        ),
        SELECT_ONTOLOGY_SLICE: lambda content, turn, request: ontology_slice_outputs(
            content, request, project_id=turn.project_id
        ),
        PUBLISH_DERIVED_RECORDS: publish_derived_records_outputs,
        SAVE_ANNOTATIONS: _save_annotations,
        IMPORT_UPSTREAM_MODULES: upstream_import_outputs,
        TAKE_OVER_VERSIONS: take_over_outputs,
    }
)
"""The built-ins that only read or stage through the content module: by tool, each run with
the content module, its turn and its request."""


def _left_to_newer_claim(claim: BuiltinTurnClaim) -> None:
    _logger.warning(
        "Another process took this built-in turn over; this one records nothing",
        extra=log_fields(turn_id=str(claim.turn.turn_id), fencing_token=claim.token.value),
    )
