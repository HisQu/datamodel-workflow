"""Admin seed export/restore of historical reviews (ADR-0027, provisional).

External evidence retains original heads and account attribution. It is never inserted
into local review decisions or curator assignments. No credentials enter this route.
"""

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict

from dmw.accounts import Action, DisplayName, EmailAddress, InstallationResource
from dmw.api.routes.content.dependencies import Caller, ContentCaller
from dmw.api.routes.content.reviews.review_bodies import DecisionBody
from dmw.content.public.reviews import (
    HistoricalActor,
    HistoricalDecision,
    HistoricalTransition,
    ReviewHistory,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId

history_router = APIRouter(tags=["reviews"])


class HistoricalReviewBody(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    history: ReviewHistory
    external: bool


async def _context(change_set_id: str, caller: ContentCaller) -> ChangeSetId:
    change_set, project = await caller.readable_change_set(change_set_id)
    await caller.accounts.access.require(
        caller.principal, Action.MANAGE_ACCOUNTS, InstallationResource()
    )
    await caller.require(Action.READ_PROJECT, project)
    return change_set


@history_router.get("/content/change-sets/{change_set_id}/review-history")
async def export_review_history(change_set_id: str, caller: Caller) -> HistoricalReviewBody:
    change_set = await _context(change_set_id, caller)
    imported = await caller.content.imported_history.read(change_set)
    if imported is not None:
        return HistoricalReviewBody(
            history=await map_history(imported, caller, create_invites=False), external=True
        )
    record, _ = await caller.content.project_change_sets.project_change_set(change_set)
    view = await caller.content.reviews.review_view(change_set, caller_covered=frozenset())
    people = await caller.accounts.seed_accounts.actors(
        {
            record.opened_by,
            *(t.actor for t in record.history),
            *(d.reviewer for d in view.decisions),
        }
    )

    def actor(user_id: str) -> HistoricalActor:
        found = next((user for key, user in people.items() if str(key) == user_id), None)
        if found is None:
            raise DmwError(ErrorCode.RESOURCE_NOT_FOUND, "A historical actor account is missing.")
        return HistoricalActor(
            display_name=found.display_name.text,
            email=found.email.normalised,
            email_verified=found.email_verified,
        )

    decisions = []
    for decision in view.decisions:
        payload = DecisionBody.of(decision, str(view.summary.head)).model_dump(mode="json")
        payload.pop("outdated")
        payload["reviewer"] = actor(str(decision.reviewer)).model_dump(mode="json")
        decisions.append(HistoricalDecision.model_validate(payload))
    history = ReviewHistory(
        source_change_set_id=change_set_id,
        reviewed_head=str(view.summary.head),
        state=record.state,
        author=actor(str(record.opened_by)),
        opened_at=record.opened_at,
        transitions=tuple(
            HistoricalTransition(event=t.event, actor=actor(str(t.actor)), at=t.at, reason=t.reason)
            for t in record.history
        ),
        decisions=tuple(decisions),
    )
    return HistoricalReviewBody(history=history, external=False)


@history_router.post("/content/change-sets/{change_set_id}/review-history")
async def restore_review_history(
    change_set_id: str,
    body: ReviewHistory,
    caller: Caller,
) -> HistoricalReviewBody:
    """Built provisionally, awaiting acceptance (ADR-0027). Creates no local approval."""
    change_set = await _context(change_set_id, caller)
    record, _ = await caller.content.project_change_sets.project_change_set(change_set)
    existing = await caller.content.imported_history.read(change_set)
    if record.state != body.state or (
        existing is not None and existing.portable() != body.portable()
    ):
        raise DmwError(
            ErrorCode.INVALID_VALUE, "Replay state or stored history differs from this restore."
        )
    restored = await map_history(body, caller, create_invites=True)
    result = await caller.content.imported_history.restore(change_set, restored)
    return HistoricalReviewBody(history=result, external=True)


async def map_history(
    body: ReviewHistory, caller: ContentCaller, *, create_invites: bool
) -> ReviewHistory:
    """Resolve display attribution afresh; verification can resolve an old unmatched email."""
    actors = (
        body.author,
        *(t.actor for t in body.transitions),
        *(d.reviewer for d in body.decisions),
    )
    proof_by_email: dict[str, bool] = {}
    for actor in actors:
        normalized = actor.email.strip().lower()
        proof_by_email[normalized] = proof_by_email.get(normalized, True) and actor.email_verified
    mappings: dict[str, tuple[str | None, str]] = {}
    for actor in actors:
        email = EmailAddress(actor.email.strip().lower())
        if email.normalised in mappings:
            continue
        if create_invites:
            user = await caller.accounts.seed_accounts.resolve(
                caller.principal,
                email=email,
                display_name=DisplayName(actor.display_name),
                source_email_verified=proof_by_email[email.normalised],
            )
        else:
            user = await caller.accounts.seed_accounts.existing_actor(
                email=email, source_email_verified=proof_by_email[email.normalised]
            )
        mappings[email.normalised] = (
            (None, "unmatched")
            if user is None
            else (
                str(user.id),
                "invited" if user.invited and not user.email_verified else "matched",
            )
        )

    def mapped(actor: HistoricalActor) -> HistoricalActor:
        account_id, mapping = mappings[actor.email.strip().lower()]
        return actor.model_copy(update={"account_id": account_id, "mapping": mapping})

    return body.model_copy(
        update={
            "author": mapped(body.author),
            "transitions": tuple(
                t.model_copy(update={"actor": mapped(t.actor)}) for t in body.transitions
            ),
            "decisions": tuple(
                d.model_copy(update={"reviewer": mapped(d.reviewer)}) for d in body.decisions
            ),
        }
    )
