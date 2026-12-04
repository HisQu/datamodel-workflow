"""Historical review evidence of seeds: export, restore and attribution (ADR-0027).

Built provisionally, awaiting acceptance. Imported evidence is stored apart from local
decisions and never counts as a local approval. Accounts (module A) attribute actors
through `HistoricalActorAccounts`, injected per caller, so B imports nothing of A.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Protocol

from dmw.content.reviews.history import HistoricalDecision, HistoricalTransition, ReviewHistory
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from collections.abc import Awaitable, Collection, Mapping

    from dmw.content.domain.change_sets import ChangeSetRecord
    from dmw.content.reviews.history import ActorMapping, HistoricalActor
    from dmw.content.services.change_sets.project_change_sets import ProjectChangeSetService
    from dmw.content.services.context import ContentContext
    from dmw.kernel.ids import ChangeSetId, UserId


@dataclass(frozen=True, slots=True, kw_only=True)
class HistoricalAccount:
    """The account a recorded actor maps to here."""

    account_id: UserId
    unverified_placeholder: bool
    """A passwordless placeholder whose owner has not proved the email yet."""

    @property
    def mapping(self) -> ActorMapping:
        return "invited" if self.unverified_placeholder else "matched"


class HistoricalActorAccounts(Protocol):
    """Accounts behind historical attribution, from module A for one caller."""

    async def recorded(self, user_ids: Collection[UserId]) -> Mapping[UserId, HistoricalActor]:
        """Local accounts as portable attribution: display name, email and its proof."""
        ...

    async def existing(
        self, actor: HistoricalActor, *, source_email_verified: bool
    ) -> HistoricalAccount | None:
        """The account the attribution matches now; matching needs proof on both sides."""
        ...

    async def resolved(
        self, actor: HistoricalActor, *, source_email_verified: bool
    ) -> HistoricalAccount | None:
        """As `existing`, but an unknown email becomes a passwordless placeholder."""
        ...


class _AccountLookup(Protocol):
    def __call__(
        self, actor: HistoricalActor, *, source_email_verified: bool
    ) -> Awaitable[HistoricalAccount | None]: ...


class ReviewHistoryService:
    def __init__(
        self, context: ContentContext, project_change_sets: ProjectChangeSetService
    ) -> None:
        self._context, self._project_change_sets = context, project_change_sets

    async def imported(self, change_set_id: ChangeSetId) -> ReviewHistory | None:
        record, _ = await self._project_change_sets.project_change_set(change_set_id)
        return record.imported_review_history

    async def export(
        self, change_set_id: ChangeSetId, accounts: HistoricalActorAccounts
    ) -> tuple[ReviewHistory, bool]:
        """The change set's review history and whether it is imported external evidence;
        otherwise its local transitions and decisions, attributed by email."""
        record, collection = await self._project_change_sets.project_change_set(change_set_id)
        if record.imported_review_history is not None:
            return await self.attributed(record.imported_review_history, accounts), True
        decisions = await self._context.records.review_decisions.list_for(change_set_id)
        people = await accounts.recorded(
            {
                record.opened_by,
                *(t.actor for t in record.history),
                *(d.reviewer for d in decisions),
            }
        )

        def actor(user_id: UserId) -> HistoricalActor:
            found = people.get(user_id)
            if found is None:
                raise DmwError(
                    ErrorCode.RESOURCE_NOT_FOUND, "A historical actor account is missing."
                )
            return found

        head = await self._project_change_sets.displayed_head(record, collection)
        history = ReviewHistory(
            source_change_set_id=str(change_set_id),
            reviewed_head=str(head),
            state=record.state,
            author=actor(record.opened_by),
            opened_at=record.opened_at,
            transitions=tuple(
                HistoricalTransition(event=t.event, actor=actor(t.actor), at=t.at, reason=t.reason)
                for t in record.history
            ),
            decisions=tuple(
                HistoricalDecision.of(d, actor(d.reviewer)) for d in reversed(decisions)
            ),
        )
        return history, False

    async def attributed(
        self, history: ReviewHistory, accounts: HistoricalActorAccounts
    ) -> ReviewHistory:
        """Map attribution afresh: a later email proof can match an old unmatched actor."""
        return await _mapped(history, accounts.existing)

    async def restore(
        self, change_set_id: ChangeSetId, history: ReviewHistory, accounts: HistoricalActorAccounts
    ) -> ReviewHistory:
        """Append once; retrying identical evidence is safe. No local decision is made.
        Unknown actors become placeholders only once the evidence fits the replay."""
        record, _ = await self._project_change_sets.project_change_set(change_set_id)
        _require_fits(record, history)
        if record.imported_review_history is not None:
            return record.imported_review_history
        mapped = await _mapped(history, accounts.resolved)
        await self._context.records.change_sets.replace(
            replace(record, revision=record.revision + 1, imported_review_history=mapped)
        )
        return mapped


def _require_fits(record: ChangeSetRecord, history: ReviewHistory) -> None:
    if record.state is not history.state:
        raise DmwError(
            ErrorCode.INVALID_VALUE, "Replay state differs from the historical change set."
        )
    stored = record.imported_review_history
    if stored is not None and stored.portable() != history.portable():
        raise DmwError(
            ErrorCode.INVALID_VALUE, "This replay already has different historical reviews."
        )


async def _mapped(history: ReviewHistory, account_of: _AccountLookup) -> ReviewHistory:
    """Each email maps once. Every occurrence of an email must carry source proof, so a
    repeated reference cannot bypass a missing one."""
    proven: dict[str, bool] = {}
    for actor in history.actors():
        email = actor.normalised_email
        proven[email] = proven.get(email, True) and actor.email_verified
    accounts: dict[str, HistoricalAccount | None] = {}
    for actor in history.actors():
        email = actor.normalised_email
        if email not in accounts:
            accounts[email] = await account_of(actor, source_email_verified=proven[email])

    def mapped(actor: HistoricalActor) -> HistoricalActor:
        account = accounts[actor.normalised_email]
        return actor.model_copy(
            update={
                "account_id": None if account is None else str(account.account_id),
                "mapping": "unmatched" if account is None else account.mapping,
            }
        )

    return history.with_actors(mapped)
