"""Recording a tool turn's result exactly once (processes.md P-6, P-7; threads.md T-11).

A completed run's outputs are checked against the tool's declaration (names, kinds,
values, digests, inline size); a run whose result breaks it is recorded as failed with
`tool_failed`. The checked result is first kept on the turn's record (`TurnResults.keep`),
in one write conditional on the claim's fencing token (no claim, for a connector's turn):
that write decides which result counts, so a built-in turn's holder whose claim was taken
over records nothing. Every entry is then written from the kept result, by whoever gets
there, so a stop in between is finished from it (ADR-0026, option A). Each output becomes a
`step_output` entry under the key
`tool-output:<turn id>:<output>`; a proposing step's output is then proposed as a change
set, recorded as part `result`. An `html_page` output's uploaded page is kept with its
entry (`persistence/html_pages.py`); a `derived_records` output's records go to module B
(`content.corpora.derived_records`), read line by line from their upload. The
`tool_turn_finished` entry is the commit point, under the same key as an agent turn's
result, so a result delivered twice is recorded once. It also records the runtime that
ran the tool (with a Python tool's environment) and the workspace files the run read.
Once it is recorded, the turn's uploaded files are deleted and its upload token is revoked.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, final

from dmw.content.public.corpus import DerivedRecordsValue
from dmw.content.public.process import (
    PROPOSED_CHANGE_SET_PART,
    HtmlPageValue,
    ToolStepDefinition,
    ValueKind,
)
from dmw.content.public.project import output_value_problems
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import TurnId
from dmw.kernel.json_forms.rfc8785 import jcs_text
from dmw.kernel.refs import CollectionVersionRef, ThreadEntryRef, VersionRef
from dmw.threads.connector_ownership import require_connector_owner
from dmw.threads.domain.entries import AgentAuthor
from dmw.threads.domain.tool_turn_entries import (
    ToolInputFile,
    ToolRunOutcome,
    ToolRuntimeUsed,
    ToolTurnFinishedPayload,
    ToolTurnRequestedPayload,
)
from dmw.threads.domain.turn_control import FromConnector, FromHolder
from dmw.threads.domain.turn_entries import (
    ChangeSetResult,
    RecordedProblem,
    StepOutputPayload,
    ToolValueOutput,
)
from dmw.threads.persistence.html_pages import (
    MAXIMUM_HTML_PAGE_BYTES,
    HtmlPageListing,
    KeptHtmlPage,
)
from dmw.threads.protocol.tool_turns import tool_value_digest
from dmw.threads.protocol.turns import ProviderContact, TurnOutcome
from dmw.threads.services.thread_log.log import EntryDraft
from dmw.threads.services.tool_turns.builtin_call_lines import builtin_call_line
from dmw.threads.services.tool_turns.builtin_claims import ClaimLost
from dmw.threads.services.tool_turns.tool_proposals import ProposedRun
from dmw.threads.services.tool_turns.tool_run_reports import reported_run
from dmw.threads.services.turns.turn_results import RecordedResult, turn_finished_key

if TYPE_CHECKING:
    from collections.abc import Mapping

    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.content.public.process import UploadedFile
    from dmw.kernel.fencing import FencingToken
    from dmw.kernel.ids import ConnectorId
    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.domain.turn_record import TurnRecord
    from dmw.threads.persistence.storage import ThreadsStorage
    from dmw.threads.persistence.thread_records import ThreadRecord
    from dmw.threads.ports import ToolUploadTokens
    from dmw.threads.protocol.tool_runs import ToolRunFinished
    from dmw.threads.protocol.tool_turns import ToolTurnFinished, ToolValue
    from dmw.threads.services.thread_log.log import ThreadLog
    from dmw.threads.services.tool_turns.tool_proposals import ToolProposals
    from dmw.threads.services.tool_turns.tool_uploads import ToolUploads
    from dmw.threads.services.turns.turn_results import TurnResults

TOOL_OUTPUT_KEY_PREFIX: Final = "tool-output:"


@final
class ToolTurnResults:
    __slots__ = (
        "_content",
        "_log",
        "_maximum_output_bytes",
        "_proposals",
        "_results",
        "_storage",
        "_upload_tokens",
        "_uploads",
    )

    def __init__(  # noqa: PLR0913 - every collaborator by keyword
        self,
        *,
        storage: ThreadsStorage,
        log: ThreadLog,
        content: ContentModule,
        results: TurnResults,
        proposals: ToolProposals,
        uploads: ToolUploads,
        upload_tokens: ToolUploadTokens,
        maximum_output_bytes: int,
    ) -> None:
        self._storage = storage
        self._log = log
        self._content = content
        self._results = results
        self._proposals = proposals
        self._uploads = uploads
        self._upload_tokens = upload_tokens
        self._maximum_output_bytes = maximum_output_bytes

    async def accept(self, result: ToolTurnFinished, connector_id: ConnectorId) -> int:
        """Record a connector's tool result; the number of its `tool_turn_finished`."""
        turn = await self._turn(result.turn_id)
        require_connector_owner(turn.connector_id, connector_id)
        if turn.finished_entry is not None:
            return turn.finished_entry
        report = result.tool_run
        run = await self._checked(
            turn,
            ToolRunOutcome(
                outcome=result.outcome,
                outputs=report.outputs,
                runtime=ToolRuntimeUsed(
                    runtime=report.runtime.runtime.value,
                    version=report.runtime.runtime_version,
                    sdk_version=report.runtime.sdk_version,
                    environment_digest=report.runtime.environment_digest,
                    model=report.runtime.model,
                ),
                memoized=report.memoized,
                usage=report.usage,
                provider_contact=result.provider_contact,
                problem=(
                    RecordedProblem.of_reported(result.problem)
                    if result.problem is not None
                    else None
                ),
                connector_id=str(connector_id),
                started_at=result.started_at,
                finished_at=result.finished_at,
                reported_by="connector",
                input_files={
                    name: ToolInputFile(
                        path=file.path, sha256=file.sha256, size_bytes=file.size_bytes
                    )
                    for name, file in report.input_files.items()
                },
            ),
        )
        return await self._keep_reported(turn, run, connector_id)

    async def accept_run(self, result: ToolRunFinished, connector_id: ConnectorId) -> int:
        """Record a connector's `tool_runs/2` result; the number of its `tool_turn_finished`."""
        turn = await self._turn(result.turn_id)
        require_connector_owner(turn.connector_id, connector_id)
        if turn.finished_entry is not None:
            return turn.finished_entry
        request = await tool_turn_request(self._storage, turn)
        run = await self._checked(turn, reported_run(result, request, connector_id))
        return await self._keep_reported(turn, run, connector_id)

    async def _keep_reported(
        self, turn: TurnRecord, run: ToolRunOutcome, connector_id: ConnectorId
    ) -> int:
        number = await self._results.keep(turn, run, FromConnector(connector_id))
        if number is None:
            raise DmwError(
                ErrorCode.ILLEGAL_STATE_TRANSITION,
                "This tool turn's result can no longer come from this connector.",
                details={"turn_id": str(turn.turn_id)},
            )
        return number

    async def record(self, turn: TurnRecord, run: ToolRunOutcome, *, fence: FencingToken) -> int:
        """Record a built-in turn's result once, if `fence` still holds its claim: the number
        of its `tool_turn_finished`. A result kept on the record before, by this holder or
        another, is the one recorded. `ClaimLost` if another claim holds the turn: taking a
        claim over changes its token, so a holder that stalled cannot keep its result
        (ADR-0026, option A)."""
        number = await self._results.keep(turn, await self._checked(turn, run), FromHolder(fence))
        if number is None:
            raise ClaimLost
        return number

    async def _checked(self, turn: TurnRecord, run: ToolRunOutcome) -> ToolRunOutcome:
        """`run`, or failed with `tool_failed` and no outputs if its outputs break the
        declaration."""
        if run.outcome is not TurnOutcome.COMPLETED:
            return run
        request = await tool_turn_request(self._storage, turn)
        invalid = _model_problem(request, run) or self._output_problem(request, run.outputs)
        if invalid is None:
            return run
        return run.model_copy(
            update={
                "outcome": TurnOutcome.FAILED,
                "problem": RecordedProblem.of(invalid),
                "outputs": {},
            }
        )

    async def write_entries(self, turn: TurnRecord, run: ToolRunOutcome) -> RecordedResult:
        """The entries of the kept result, each under its own key, by whoever gets there; the
        turn's uploads go once its result entry is written."""
        request = await tool_turn_request(self._storage, turn)
        thread = await self._thread(turn)
        outcome, problem = run.outcome, run.problem
        output_entries: list[int] = []
        if outcome is TurnOutcome.COMPLETED:
            try:
                output_entries = await self._record_outputs(thread, turn, request, run)
            except DmwError as error:
                if error.code in {ErrorCode.INTERNAL_ERROR, ErrorCode.DEPENDENCY_UNAVAILABLE}:
                    raise
                outcome, problem = TurnOutcome.FAILED, RecordedProblem.of(error)
        payload = ToolTurnFinishedPayload(
            kind="tool_turn_finished",
            turn_id=str(turn.turn_id),
            request_entry=turn.request_entry,
            outcome=outcome,
            output_entries=tuple(output_entries),
            runtime=run.runtime,
            memoized=run.memoized,
            usage=run.usage,
            provider_contact=run.provider_contact,
            problem=problem,
            connector_id=run.connector_id,
            started_at=run.started_at,
            finished_at=run.finished_at,
            reported_by=run.reported_by,
            input_files=dict(run.input_files),
            summary=(
                builtin_call_line(request.run.tool, run.outputs)
                if outcome is TurnOutcome.COMPLETED
                else None
            ),
        )
        appended = await self._log.append(
            thread,
            EntryDraft(
                author=AgentAuthor(kind="agent", turn_id=str(turn.turn_id)),
                payload=payload,
                idempotency_key=turn_finished_key(turn.turn_id),
                turn_id=turn.turn_id,
            ),
            expected_last=None,
        )
        await self._upload_tokens.revoke_turn(turn.turn_id)
        await self._uploads.discard(turn.turn_id)
        recorded = appended.entry.payload
        if not isinstance(recorded, ToolTurnFinishedPayload):
            raise DmwError(ErrorCode.THREAD_LOG_INVALID, "A tool turn's result entry is invalid.")
        return RecordedResult.of(appended.entry.number, recorded)

    async def fail(self, turn: TurnRecord, error: DmwError, *, fence: FencingToken) -> int:
        """Record a built-in turn's failure the server writes itself, if `fence` still holds
        its claim; `ClaimLost` otherwise."""
        run = await self._results.server_completion(turn, error, TurnOutcome.FAILED)
        if not isinstance(run, ToolRunOutcome):
            raise DmwError(ErrorCode.INTERNAL_ERROR, "A built-in turn has an agent session.")
        built_in = run.model_copy(update={"provider_contact": ProviderContact.NONE})
        return await self.record(turn, built_in, fence=fence)

    def _output_problem(
        self, request: ToolTurnRequestedPayload, outputs: Mapping[str, ToolValue]
    ) -> DmwError | None:
        declared = request.run.outputs
        problems: list[JsonValue] = []
        if set(outputs) != set(declared):
            problems.append(
                f"Outputs {sorted(outputs)} differ from the declared {sorted(declared)}."
            )
        size = 0
        for name, value in outputs.items():
            kind = declared.get(name)
            if kind is None:
                continue
            if value.kind is not kind:
                problems.append(f"Output '{name}' is '{value.kind}', declared '{kind}'.")
            if value.digest != tool_value_digest(value.value):
                problems.append(f"Output '{name}' does not match its digest.")
            problems.extend(
                f"Output '{name}': {text}" for text in output_value_problems(kind, value.value)
            )
            size += len(jcs_text(value.value).encode())
        if size > self._maximum_output_bytes:
            return DmwError(
                ErrorCode.TOOL_OUTPUT_TOO_LARGE,
                "The tool's outputs are larger than the server records inline.",
                details={
                    "output_bytes": size,
                    "setting": "threads.tools.maximum_inline_output_bytes",
                },
            )
        if not problems:
            return None
        return DmwError(
            ErrorCode.TOOL_FAILED,
            "The tool's result does not match its declared outputs.",
            details={"problems": problems[:20]},
        )

    async def _record_outputs(
        self,
        thread: ThreadRecord,
        turn: TurnRecord,
        request: ToolTurnRequestedPayload,
        run: ToolRunOutcome,
    ) -> list[int]:
        outputs = run.outputs
        pages = {
            name: await self._uploaded_page(turn, name, value.value)
            for name, value in outputs.items()
            if value.kind is ValueKind.HTML_PAGE
        }
        for name, value in sorted(outputs.items()):
            if value.kind is ValueKind.DERIVED_RECORDS:
                await self._store_records(turn, request, name, value.value)
        proposed_run = ProposedRun(
            project_id=turn.project_id,
            host=turn.host,
            turn_id=turn.turn_id,
            request=request,
            runtime=run.runtime,
            input_files=run.input_files,
        )
        appended: dict[str, ThreadEntry] = {}
        for name in sorted(outputs):
            value = outputs[name]
            appended[name] = await self._append_output(
                thread,
                turn,
                name,
                await self._proposals.revise(proposed_run, output=name, value=value.value)
                if value.kind is ValueKind.CHANGE_SET
                else ToolValueOutput(
                    output_kind="value",
                    value_kind=value.kind,
                    value=value.value,
                    digest=value.digest,
                ),
            )
        numbers = {name: entry.number for name, entry in appended.items()}
        for name, (title, page, html) in sorted(pages.items()):
            await self._storage.html_pages.keep(
                KeptHtmlPage(
                    listing=HtmlPageListing(
                        project_id=turn.project_id,
                        thread_id=turn.thread_id,
                        entry_number=numbers[name],
                        output=name,
                        title=title,
                        content_version=request.versions_used.content_version,
                        workflow=request.versions_used.workflow,
                        sha256=page.sha256,
                        size_bytes=page.size_bytes,
                        recorded_at=appended[name].at,
                        subject=request.versions_used.subject,
                    ),
                    html=html,
                )
            )
        entries = list(numbers.values())
        if request.proposes is None or request.step is None:
            return entries  # a run without a step proposes nothing (its request's rule)
        step = await self._content.process_items.open_step(VersionRef.parse(request.step))
        definition = step.definition
        if not isinstance(definition, ToolStepDefinition) or definition.propose is None:
            return entries
        proposed = outputs[request.proposes]
        opened = await self._proposals.propose(
            proposed_run,
            propose=definition.propose,
            kind=proposed.kind,
            value=proposed.value,
            origin=ThreadEntryRef(thread_id=turn.thread_id, entry_number=numbers[request.proposes]),
        )
        if opened is not None:
            entries.append(
                (await self._append_output(thread, turn, PROPOSED_CHANGE_SET_PART, opened)).number
            )
        return entries

    async def _uploaded_page(
        self, turn: TurnRecord, output: str, value: JsonValue
    ) -> tuple[str, UploadedFile, str]:
        """The page an `html_page` output names, read before anything is recorded."""
        page = HtmlPageValue.model_validate(value)
        if page.page.size_bytes > MAXIMUM_HTML_PAGE_BYTES:
            raise DmwError(
                ErrorCode.TOOL_OUTPUT_TOO_LARGE,
                f"An HTML page may have at most {MAXIMUM_HTML_PAGE_BYTES} bytes.",
                details={"output": output, "size_bytes": page.page.size_bytes},
            )
        data = await self._uploads.read(turn.turn_id, output, page.page.sha256)
        try:
            html = data.decode("utf-8")
        except UnicodeDecodeError as error:
            raise DmwError(
                ErrorCode.TOOL_FAILED,
                "The tool's HTML page is not UTF-8.",
                details={"output": output},
                cause=error,
            ) from error
        return page.title, page.page, html

    async def _store_records(
        self, turn: TurnRecord, request: ToolTurnRequestedPayload, output: str, value: JsonValue
    ) -> None:
        """Hand a `derived_records` output's uploaded file to module B, line by line, before
        anything is recorded. A repeat (another writer of the same result) stores nothing new:
        B keeps the first record under each key."""
        corpus_version = request.versions_used.corpus_version
        if corpus_version is None:
            raise DmwError(
                ErrorCode.TOOL_FAILED,
                "Derived records need the Thread's bound corpus version, and it binds none.",
                details={"output": output},
            )
        records = DerivedRecordsValue.model_validate(value)
        await self._content.corpora.derived_records.store_upload(
            CollectionVersionRef.parse(corpus_version),
            records,
            self._uploads.lines(turn.turn_id, output, records.records.sha256),
        )

    async def _append_output(
        self,
        thread: ThreadRecord,
        turn: TurnRecord,
        part: str,
        output: ToolValueOutput | ChangeSetResult,
    ) -> ThreadEntry:
        appended = await self._log.append(
            thread,
            EntryDraft(
                author=AgentAuthor(kind="agent", turn_id=str(turn.turn_id)),
                payload=StepOutputPayload(
                    kind="step_output", turn_id=str(turn.turn_id), part=part, output=output
                ),
                idempotency_key=f"{TOOL_OUTPUT_KEY_PREFIX}{turn.turn_id}:{part}",
                turn_id=turn.turn_id,
            ),
            expected_last=None,
        )
        return appended.entry

    async def _turn(self, turn_id: str) -> TurnRecord:
        turn = await self._storage.turns.find(TurnId.parse(turn_id))
        if turn is None:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "No turn has this ID.",
                details={"resource_kind": "turn", "turn_id": turn_id},
            )
        return turn

    async def _thread(self, turn: TurnRecord) -> ThreadRecord:
        thread = await self._storage.threads.find(turn.thread_id)
        if thread is None:
            raise DmwError(ErrorCode.THREAD_LOG_INVALID, "A turn's Thread is missing.")
        return thread


async def tool_turn_request(storage: ThreadsStorage, turn: TurnRecord) -> ToolTurnRequestedPayload:
    """The request a tool turn answers, read from its Thread log; `THREAD_LOG_INVALID` if the
    log lacks it."""
    stored = await storage.entries.find(turn.thread_id, turn.request_entry)
    payload = stored.entry().payload if stored is not None else None
    if not isinstance(payload, ToolTurnRequestedPayload):
        raise DmwError(ErrorCode.THREAD_LOG_INVALID, "A tool turn's request entry is missing.")
    return payload


def _model_problem(request: ToolTurnRequestedPayload, run: ToolRunOutcome) -> DmwError | None:
    """A connector that reports another model than the run named, for an embedding tool."""
    if run.reported_by != "connector" or run.runtime is None:
        return None
    if run.runtime.model == request.run.model:
        return None
    return DmwError(
        ErrorCode.TOOL_FAILED,
        "The connector reports another embedding model than the run named.",
        details={"reason": "model_mismatch"},
    )
