"""Runs `builtin:merge_corpus_import@1` (`import_merge_catalogue.py`): the import Run's own
merge of the corpus change set it proposed.

The tool's frozen inputs name the proposal and the findings step's answer, and the turn
records the entry the answer was read from: the merge runs as the person who wrote it, never
as the Thread's host or the server (ADR-0026-D2), and module A answers, as for the Reviews
page's merge, whether they may merge it alone (`ChangeSetCuration.merges_corpus_change`). B's
merge of a merged change set reports it again, so running the tool after a stop never merges
twice. Where they may not, or the import's impact needs an acknowledgement, the import waits
for a curator on the Reviews page, and the Run's goal (`change_set_merged`) reads that merge
when it comes (`review_outcomes.py`).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, final

from pydantic import ValidationError

from dmw.content.public.process import ValueKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId, UserId
from dmw.kernel.refs import GitObjectId
from dmw.threads.domain.turn_entries import ChangeSetResult
from dmw.threads.preparation.step_catalogue.import_merge_catalogue import (
    FINDINGS_ANSWER_INPUT,
    IMPORT_MERGE_OUTPUT,
    MERGE_CHOICE,
    PROPOSED_IMPORT_INPUT,
    ImportMergeOutcome,
)
from dmw.threads.protocol.tool_turns import ToolValue, tool_value_digest
from dmw.threads.services.tool_turns.authorizing_answers import authorizing_answer

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.threads.domain.tool_turn_entries import ToolTurnRequestedPayload
    from dmw.threads.domain.turn_record import TurnRecord
    from dmw.threads.persistence.storage import ThreadsStorage
    from dmw.threads.ports import ChangeSetCuration
    from dmw.threads.services.thread_log.log import ThreadLog

_HANDED_TO_CURATORS: Final = frozenset(
    {ErrorCode.PERMISSION_DENIED, ErrorCode.REVIEW_ACKNOWLEDGEMENT_REQUIRED}
)


@final
class CorpusImportMerges:
    __slots__ = ("_content", "_curation", "_log", "_storage")

    def __init__(
        self,
        content: ContentModule,
        storage: ThreadsStorage,
        log: ThreadLog,
        curation: ChangeSetCuration | None,
    ) -> None:
        self._content = content
        self._storage = storage
        self._log = log
        self._curation = curation

    async def run(
        self, turn: TurnRecord, request: ToolTurnRequestedPayload
    ) -> dict[str, ToolValue]:
        found = await authorizing_answer(
            self._storage, self._log, turn, request, FINDINGS_ANSWER_INPUT
        )
        if found is None:
            raise DmwError(
                ErrorCode.OUTPUT_INVALID,
                "The merge step's answer input is no person's answer.",
                details={"input": FINDINGS_ANSWER_INPUT},
            )
        if found.answer.choice != MERGE_CHOICE:
            return _outcome(ImportMergeOutcome.NOT_MERGED)
        proposal = _proposal(request)
        change_set_id = ChangeSetId.parse(proposal.change_set_id)
        _, corpus = await self._content.corpus_change_sets.corpus_change_set(change_set_id)
        if corpus.project_id != turn.project_id:
            raise DmwError(
                ErrorCode.OUTPUT_INVALID,
                "The import belongs to another project than the Thread.",
                details={"change_set_id": str(change_set_id)},
            )
        if self._curation is None:
            raise DmwError(ErrorCode.DEPENDENCY_UNAVAILABLE, "Curation answers are not connected.")
        actor = UserId.parse(found.author.user_id)
        if not await self._curation.merges_corpus_change(actor, change_set_id):
            return _outcome(ImportMergeOutcome.WAITING_FOR_CURATOR)
        try:
            await self._content.corpus_change_sets.merge(
                change_set_id,
                reviewed_head=GitObjectId.parse(proposal.head),
                actor=actor,
                reason=found.answer.comment or "",
            )
        except DmwError as error:
            if error.code not in _HANDED_TO_CURATORS:
                raise
            return _outcome(ImportMergeOutcome.WAITING_FOR_CURATOR)
        return _outcome(ImportMergeOutcome.MERGED)


def _proposal(request: ToolTurnRequestedPayload) -> ChangeSetResult:
    given = request.run.inputs.get(PROPOSED_IMPORT_INPUT)
    value = given.value if given is not None else None
    try:
        # A tool input holds the change set's fields; its output kind is the input's own.
        proposal = ChangeSetResult.model_validate(
            {**value, "output_kind": "change_set"} if isinstance(value, dict) else value
        )
    except ValidationError as error:
        raise DmwError(
            ErrorCode.OUTPUT_INVALID,
            "The merge step's import input holds no change set.",
            details={"input": PROPOSED_IMPORT_INPUT},
            cause=error,
        ) from error
    if proposal.collection != "corpus":
        raise DmwError(
            ErrorCode.OUTPUT_INVALID,
            "The merge step's import input is no corpus change set.",
            details={"input": PROPOSED_IMPORT_INPUT},
        )
    return proposal


def _outcome(outcome: ImportMergeOutcome) -> dict[str, ToolValue]:
    value = outcome.value
    return {
        IMPORT_MERGE_OUTPUT: ToolValue(
            kind=ValueKind.TEXT, value=value, digest=tool_value_digest(value)
        )
    }
