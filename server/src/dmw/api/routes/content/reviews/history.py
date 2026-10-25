"""Admin seed export/restore of historical reviews (ADR-0027, provisional).

External evidence retains original heads and account attribution. It is never inserted
into local review decisions or curator assignments. No credentials enter this route.

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict

from dmw.accounts import Action, InstallationResource
from dmw.api.content_ports import AccountsHistoricalActors
from dmw.api.routes.content.dependencies import Caller, ContentCaller
from dmw.content.public.reviews import ReviewHistory
from dmw.kernel.ids import ChangeSetId

history_router = APIRouter(tags=["reviews"])


class HistoricalReviewBody(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    history: ReviewHistory
    external: bool


async def _administered(
    change_set_id: str, caller: ContentCaller
) -> tuple[ChangeSetId, AccountsHistoricalActors]:
    """Portable actor emails need `manage_accounts` and a readable project."""
    await caller.accounts.access.require(
        caller.principal, Action.MANAGE_ACCOUNTS, InstallationResource()
    )
    change_set, _ = await caller.readable_change_set(change_set_id)
    return change_set, AccountsHistoricalActors(caller.accounts, caller.principal)


@history_router.get("/content/change-sets/{change_set_id}/review-history")
async def export_review_history(change_set_id: str, caller: Caller) -> HistoricalReviewBody:
    change_set, actors = await _administered(change_set_id, caller)
    history, external = await caller.content.review_history.export(change_set, actors)
    return HistoricalReviewBody(history=history, external=external)


@history_router.post("/content/change-sets/{change_set_id}/review-history")
async def restore_review_history(
    change_set_id: str,
    body: ReviewHistory,
    caller: Caller,
) -> HistoricalReviewBody:
    """Built provisionally, awaiting acceptance (ADR-0027). Creates no local approval."""
    change_set, actors = await _administered(change_set_id, caller)
    restored = await caller.content.review_history.restore(change_set, body, actors)
    return HistoricalReviewBody(history=restored, external=True)
