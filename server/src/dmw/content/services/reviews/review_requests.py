"""Review requests: ask a named person to look at a change set or some of its units
(curation-ui.md CU-10, hand-off).

A request grants nothing; the API checks that the asked person is a project member, and
that the requested units exist at the head. Only the asked person declines a request,
and only the asker withdraws it (built provisionally, awaiting acceptance). It is done
when the asked person decides on the change set, or has marked every requested unit.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, NoReturn, final

from dmw.content.domain.change_sets import STATES_THAT_TAKE_COMMITS
from dmw.content.reviews.requests import (
    ReviewRequest,
    ReviewRequestEvent,
    ReviewRequestId,
    ReviewRequestState,
)
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from collections.abc import Sequence
    from collections.abc import Set as AbstractSet

    from dmw.content.services.change_sets.change_sets import ChangeSetService
    from dmw.content.services.context import ContentContext
    from dmw.kernel.ids import ChangeSetId, UserId

MAXIMUM_NOTE_CHARACTERS: Final = 2000
MAXIMUM_REQUESTED_UNITS: Final = 200


@final
class ReviewRequestService:
    __slots__ = ("_change_sets", "_context")

    def __init__(self, context: ContentContext, *, change_sets: ChangeSetService) -> None:
        self._context = context
        self._change_sets = change_sets

    async def request(
        self,
        change_set_id: ChangeSetId,
        *,
        asked: UserId,
        unit_keys: Sequence[str],
        note: str,
        actor: UserId,
    ) -> ReviewRequest:
        """Ask `asked` to look at the change set, or at `unit_keys` of it."""
        record = await self._change_sets.change_set(change_set_id)
        if record.state not in STATES_THAT_TAKE_COMMITS:  # reviewed while it takes commits
            raise DmwError(
                ErrorCode.ILLEGAL_STATE_TRANSITION,
                f"A change set that is {record.state.value} is not reviewed any more.",
                details={"state_machine": "change_set", "state": record.state.value},
            )
        if asked == actor:
            _refuse("asked", "Ask someone else; your own review needs no request.")
        if not note.strip() or len(note) > MAXIMUM_NOTE_CHARACTERS:
            _refuse("note", f"A request needs a note of 1 to {MAXIMUM_NOTE_CHARACTERS} characters.")
        keys = tuple(dict.fromkeys(unit_keys))
        if len(keys) > MAXIMUM_REQUESTED_UNITS:
            _refuse("unit_keys", f"A request names at most {MAXIMUM_REQUESTED_UNITS} units.")
        await self._context.records.ensure_ready()
        request = ReviewRequest(
            request_id=ReviewRequestId.generate(),
            change_set_id=change_set_id,
            asked_by=actor,
            asked=asked,
            unit_keys=keys,
            note=note.strip(),
            state=ReviewRequestState.OPEN,
            at=self._context.now(),
            history=(),
            revision=1,
        )
        await self._context.records.review_requests.insert(request)
        return request

    async def decline(
        self, request_id: ReviewRequestId, *, reason: str, actor: UserId
    ) -> ReviewRequest:
        request = await self.find(request_id)
        if request.asked != actor:
            _not_yours("Only the person asked can decline a request.")
        if not reason.strip():
            _refuse("reason", "Declining a request needs a reason.")
        return await self._apply(request, ReviewRequestEvent.DECLINE, actor, reason.strip())

    async def withdraw(self, request_id: ReviewRequestId, *, actor: UserId) -> ReviewRequest:
        request = await self.find(request_id)
        if request.asked_by != actor:
            _not_yours("Only the person who asked can withdraw a request.")
        return await self._apply(request, ReviewRequestEvent.WITHDRAW, actor, "")

    async def find(self, request_id: ReviewRequestId) -> ReviewRequest:
        await self._context.records.ensure_ready()
        request = await self._context.records.review_requests.find(request_id)
        if request is None:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "No review request has this ID.",
                details={"resource_kind": "review_request", "request_id": str(request_id)},
            )
        return request

    async def list_for(self, change_set_id: ChangeSetId) -> list[ReviewRequest]:
        await self._context.records.ensure_ready()
        return await self._context.records.review_requests.list_for(change_set_id)

    async def open_to(self, user: UserId, *, limit: int) -> list[ReviewRequest]:
        await self._context.records.ensure_ready()
        return await self._context.records.review_requests.list_open_to(user, limit)

    async def settle_by_decision(self, change_set_id: ChangeSetId, actor: UserId) -> None:
        """A decision answers every open request to `actor` on the change set."""
        for request in await self.list_for(change_set_id):
            if request.state is ReviewRequestState.OPEN and request.asked == actor:
                await self._settle(request, actor, "decided")

    async def settle_by_marks(
        self, change_set_id: ChangeSetId, actor: UserId, marked_unit_keys: AbstractSet[str]
    ) -> None:
        """Open requests to `actor` whose units they have all marked are done."""
        for request in await self.list_for(change_set_id):
            if (
                request.state is ReviewRequestState.OPEN
                and request.asked == actor
                and request.is_answered_by_marks(marked_unit_keys)
            ):
                await self._settle(request, actor, "marked")

    async def _settle(self, request: ReviewRequest, actor: UserId, reason: str) -> None:
        """Mark a request done as a side effect of a decision or marks. If it was declined
        or withdrawn meanwhile, that answer stands, and the decision is not undone."""
        try:
            await self._apply(request, ReviewRequestEvent.COMPLETE, actor, reason)
        except DmwError as error:
            if error.code is not ErrorCode.CONTENT_VERSION_CONFLICT:
                raise

    async def _apply(
        self, request: ReviewRequest, event: ReviewRequestEvent, actor: UserId, reason: str
    ) -> ReviewRequest:
        changed = request.with_event(event, actor=actor, at=self._context.now(), reason=reason)
        await self._context.records.review_requests.replace(changed)
        return changed


def _refuse(field: str, message: str) -> NoReturn:
    raise DmwError(ErrorCode.INVALID_VALUE, message, details={"field": field})


def _not_yours(message: str) -> NoReturn:
    raise DmwError(
        ErrorCode.PERMISSION_DENIED,
        message,
        details={"action": "answer_review_request", "resource_kind": "review_request"},
    )
