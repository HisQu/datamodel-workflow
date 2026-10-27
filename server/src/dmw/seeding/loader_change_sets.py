"""The change sets the loader makes itself: how they are titled, so a second load and an
export tell them from recorded ones, and when the loader may merge one."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.seeding.failures import SeedingFailedError

if TYPE_CHECKING:
    from dmw.seeding.api_client import DmwApiClient

LOADER_TITLE_PREFIX: Final = "Seed "


def change_set_title(seed_name: str, layer_name: str) -> str:
    """The title of a layer's change set; an open one left by an earlier run is merged."""
    return f"{LOADER_TITLE_PREFIX}{seed_name}: {layer_name}"


def merge_loader_change_set(api: DmwApiClient, change_set_id: str, reason: str) -> str:
    """Merge the change set if its checks pass; a failing check is for a curator to look
    at, so it stops seeding and the change set stays open."""
    review = api.review(change_set_id)
    findings = review.open_findings
    if findings.needs_acknowledgement:
        message = (
            f"The seed's change set {change_set_id} needs a curator's look before merging: "
            f"failing checks {findings.failing_check_ids or 'none'}, not runnable "
            f"{findings.not_runnable_check_ids or 'none'}, "
            f"{findings.conflict_finding_count} conflicts. Open it in Reviews."
        )
        raise SeedingFailedError(message)
    if not review.summary.caller_can_merge:
        message = f"You may not merge change set {change_set_id}: some items lack a curator."
        raise SeedingFailedError(message)
    api.merge(change_set_id, review.review.head, reason)
    return change_set_id
