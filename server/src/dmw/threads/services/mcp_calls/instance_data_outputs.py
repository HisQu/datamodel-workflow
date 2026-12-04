"""An agent step's instance-data draft (threads.md T-3b): read from its host's connector,
checked and submitted all or nothing (K-9), and handed in when the turn's time limit ends it
after a clean check. The check of what the draft holds is output_checks'
(`instance_data_draft_checks`)."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING, Protocol, final

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.threads.domain.turn_entries import StepOutputPayload
from dmw.threads.protocol.draft_messages import DraftText, DraftUnavailable, DraftUnavailableReason
from dmw.threads.services.mcp_calls.clean_drafts import CleanDraft, CleanDrafts
from dmw.threads.services.mcp_calls.submissions import ActiveTurn, invalid_submission
from dmw.threads.services.output_checks.instance_data_draft_checks import check_draft
from dmw.threads.services.output_checks.instance_data_drafts import read_instance_data_draft

if TYPE_CHECKING:
    from dmw.kernel.ids import TurnId
    from dmw.kernel.refs import VersionRef
    from dmw.threads.domain.turn_entries import InstanceDataSet, TurnRequestedPayload
    from dmw.threads.domain.turn_record import TurnRecord
    from dmw.threads.services.dependencies import ServiceContext
    from dmw.threads.services.output_checks.instance_data_draft_checks import (
        CheckedInstanceDataDraft,
    )
    from dmw.threads.services.output_checks.instance_data_drafts import InstanceDataDraft

_UNAVAILABLE = {
    DraftUnavailableReason.NO_TURN: "The host's PC runs no turn with this draft any more.",
    DraftUnavailableReason.NO_FILE: (
        "The draft file is not there, or is not a plain file: write it at the path this turn names."
    ),
    DraftUnavailableReason.TOO_LARGE: "The draft file is larger than DMW reads in one turn.",
    DraftUnavailableReason.NOT_TEXT: "The draft file is not UTF-8 text.",
}


class StepOutputAppender(Protocol):
    """Appends a `step_output` the turn's agent writes (`ToolSupport`): its number."""

    async def __call__(
        self, active: ActiveTurn, payload: StepOutputPayload, *, key: str
    ) -> int: ...


@final
class InstanceDataSubmissions:
    __slots__ = ("_append", "_clean_drafts", "_context", "_maximum_statements")

    def __init__(
        self, context: ServiceContext, append: StepOutputAppender, *, maximum_statements: int
    ) -> None:
        self._context = context
        self._append = append
        self._maximum_statements = maximum_statements
        self._clean_drafts = CleanDrafts()

    async def read(self, active: ActiveTurn) -> InstanceDataDraft:
        """The turn's draft file, as its host's connector reads it."""
        if active.request.draft is None:
            raise DmwError(
                ErrorCode.TOOL_NOT_ALLOWED,
                "This turn's step writes no draft file.",
                details={"tool": "check_instance_data"},
            )
        connector = active.turn.connector_id
        if connector is None:
            raise DmwError(
                ErrorCode.CONNECTOR_OFFLINE, "The turn's connector is not connected now."
            )
        answer = await self._context.require_hub().read_draft(connector, str(active.turn.turn_id))
        if isinstance(answer, DraftText):
            return read_instance_data_draft(
                answer.text, sha256=answer.sha256, size_bytes=answer.size_bytes
            )
        if isinstance(answer, DraftUnavailable):
            if answer.reason is not DraftUnavailableReason.NO_TURN:
                # A draft the connector refused fails its check; a closed box says nothing of it.
                self._clean_drafts.checked(active.turn.turn_id, None)
            raise DmwError(
                ErrorCode.OUTPUT_INVALID,
                _UNAVAILABLE[answer.reason],
                details={"problems": [{"line": None, "reason": _UNAVAILABLE[answer.reason]}]},
            )
        raise DmwError(
            ErrorCode.CONNECTOR_OFFLINE,
            "The host's connector did not answer for the draft file; try again.",
            details={"reason": answer.value},
        )

    async def check(
        self, active: ActiveTurn, draft: InstanceDataDraft, *, document: VersionRef | None
    ) -> CheckedInstanceDataDraft:
        """The submission's check on a draft, recording nothing. A clean draft is kept until
        the turn ends, to hand in should its time limit end it."""
        checked = await check_draft(
            self._context.content,
            active.request,
            draft,
            document=document,
            maximum_statements=self._maximum_statements,
        )
        clean = CleanDraft(draft, document) if checked.output is not None else None
        self._clean_drafts.checked(active.turn.turn_id, clean)
        return checked

    async def submit(
        self,
        active: ActiveTurn,
        draft: InstanceDataDraft,
        *,
        document: VersionRef | None,
        key: str | None = None,
    ) -> tuple[InstanceDataSet, int]:
        """Check, anchor and record a draft's instance data: all or nothing, every problem
        listed by line."""
        checked = await self.check(active, draft, document=document)
        if checked.output is None:
            raise invalid_submission(checked.problems)
        number = await self._append(
            active,
            StepOutputPayload(
                kind="step_output",
                turn_id=str(active.turn.turn_id),
                part="result",
                output=checked.output,
            ),
            key=key or f"step-output:{active.turn.turn_id}:{uuid.uuid4()}",
        )
        self._clean_drafts.recorded(active.turn.turn_id, draft)
        return checked.output, number

    async def hand_in_checked_draft(self, turn: TurnRecord, request: TurnRequestedPayload) -> bool:
        """The turn's time limit ended it: its last checked draft, if that check passed, is
        submitted as the agent's own submission would be. Whether the turn has the step's
        output now; `False` when its last check found problems or none ran."""
        clean = self._clean_drafts.last(turn.turn_id)
        if clean is None:
            return False
        if clean.recorded:
            return True
        try:
            await self.submit(
                ActiveTurn(turn=turn, request=request),
                clean.draft,
                document=clean.document,
                # By digest: a result delivered again finds its entry, even after a later check.
                key=f"step-output:{turn.turn_id}:time-limit:{clean.draft.sha256}",
            )
        except DmwError as error:
            if error.code is not ErrorCode.OUTPUT_INVALID:
                raise
            return False  # the data model changed since the check
        return True

    def forget_checked_draft(self, turn_id: TurnId) -> None:
        """The turn has its result."""
        self._clean_drafts.forget(turn_id)
