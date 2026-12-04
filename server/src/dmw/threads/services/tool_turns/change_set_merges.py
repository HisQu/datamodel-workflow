"""`builtin:merge_change_set@1`: the merge a curator asked for in a review step (ADR-0026-D2,
D5, D7).

The tool's frozen input names the curator's merge answer: the input slot is bound to the
review step's `result`, and the turn records the entry it was read from. The merge runs as
that curator, never the Thread's host or the server, through `ReviewService.merge`, after
module A answers their coverage again: authority is checked when the effect starts. Module
B's recorded merge decision is its durable intent, so running the tool again after a stop
reports the same merge and never merges twice. B admits the turn's fencing token before
anything else is checked, and the merge carries it, so B refuses a holder whose claim
another process has taken over, even if the new holder was refused (ADR-0026-D5).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

from dmw.content.public.process import ValueKind
from dmw.content.public.reviews import ReviewDecisionKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import UserId
from dmw.kernel.refs import GitObjectId
from dmw.threads.domain.turn_entries import ChangeSetResult
from dmw.threads.preparation.step_catalogue.catalogue import (
    MERGE_OUTPUT,
    MERGED_CHANGE_SET_INPUT,
)
from dmw.threads.protocol.tool_turns import ToolValue, tool_value_digest
from dmw.threads.services.tool_turns.authorizing_answers import authorizing_answer
from dmw.threads.services.turns.review_subjects import reviewed_change_set

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.kernel.ids import ChangeSetId
    from dmw.threads.domain.entries import HumanInputPayload, UserAuthor
    from dmw.threads.domain.tool_turn_entries import ToolTurnRequestedPayload
    from dmw.threads.domain.turn_record import TurnRecord
    from dmw.threads.persistence.storage import ThreadsStorage
    from dmw.threads.ports import ChangeSetCuration
    from dmw.threads.services.thread_log.log import ThreadLog
    from dmw.threads.services.tool_turns.builtin_claims import BuiltinTurnClaim

_NOT_A_MERGE_ANSWER: Final = "The merge step's input is no curator's merge answer."


@final
class ChangeSetMerges:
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
        self, claim: BuiltinTurnClaim, request: ToolTurnRequestedPayload
    ) -> dict[str, ToolValue]:
        turn = claim.turn
        reviewed = await reviewed_merge(
            self._content,
            self._storage,
            self._log,
            turn,
            request,
            input_name=MERGED_CHANGE_SET_INPUT,
        )
        answer, author, change_set, change_set_id = (
            reviewed.answer,
            reviewed.author,
            reviewed.change_set,
            reviewed.change_set_id,
        )
        review = answer.review
        if review is None:
            raise DmwError(ErrorCode.OUTPUT_INVALID, _NOT_A_MERGE_ANSWER)
        content = self._content
        await content.change_sets.raise_effect_fence(change_set_id, claim.token)
        if self._curation is None:
            raise DmwError(ErrorCode.DEPENDENCY_UNAVAILABLE, "Curation answers are not connected.")
        actor = UserId.parse(author.user_id)
        standing = await self._curation.standing(
            turn.project_id,
            actor,
            await content.project_change_sets.touched_items(change_set_id),
            ReviewDecisionKind.MERGE,
            change_set_id=change_set_id,
        )
        view = await content.reviews.merge(
            change_set_id,
            reviewed_head=GitObjectId.parse(change_set.head),
            covered_items=standing.covered_items,
            acknowledgement=(
                review.acknowledgement.request() if review.acknowledgement is not None else None
            ),
            reason=answer.comment or "",
            actor=actor,
            reviewer_grants=standing.grants,
            second_reviewer_required=standing.second_reviewer_required,
            release=review.release.release_note() if review.release is not None else None,
            fence=claim.token,
        )
        merged = view.change_set.record.merge
        if merged is None:
            raise DmwError(ErrorCode.INTERNAL_ERROR, "A merged change set records no merge.")
        # The head module B merged, which another path may have merged first; the Thread
        # shows the merge by its call line.
        head = str(merged.change_set_head)
        return {
            MERGE_OUTPUT: ToolValue(kind=ValueKind.TEXT, value=head, digest=tool_value_digest(head))
        }


@dataclass(frozen=True, slots=True)
class ReviewedMerge:
    """A curator's merge answer in this Thread's review step, which a step after it acts on."""

    answer: HumanInputPayload
    author: UserAuthor
    change_set: ChangeSetResult
    change_set_id: ChangeSetId


async def reviewed_merge(  # noqa: PLR0913 - one lookup's facts
    content: ContentModule,
    storage: ThreadsStorage,
    log: ThreadLog,
    turn: TurnRecord,
    request: ToolTurnRequestedPayload,
    *,
    input_name: str,
) -> ReviewedMerge:
    """The curator's merge answer the frozen input `input_name` was read from, and its change
    set: `OUTPUT_INVALID` for any other answer, `ILLEGAL_STATE_TRANSITION` when the change set
    is reviewed in another Thread. A fork keeps its parent's answer, but not the authority to
    act on it (D3)."""
    found = await authorizing_answer(storage, log, turn, request, input_name)
    change_set = None if found is None else found.answer.result
    if (
        found is None
        or found.answer.review is None
        or found.answer.review.decision is not ReviewDecisionKind.MERGE
        or not isinstance(change_set, ChangeSetResult)
    ):
        raise DmwError(ErrorCode.OUTPUT_INVALID, _NOT_A_MERGE_ANSWER, details={"input": input_name})
    change_set_id = await reviewed_change_set(content, turn.project_id, change_set)
    subject = await content.review_subjects.find(change_set_id)
    if subject is None or not subject.is_step(turn.thread_id, found.request.step_key):
        raise DmwError(
            ErrorCode.ILLEGAL_STATE_TRANSITION,
            "This change set is reviewed in another Thread; only there it is merged.",
            details={"review_thread_id": str(subject.thread_id) if subject is not None else None},
        )
    return ReviewedMerge(found.answer, found.author, change_set, change_set_id)
