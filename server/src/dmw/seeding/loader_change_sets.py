"""The change sets the loader makes itself: how they are titled, so a second load and an
export tell them from recorded ones, and when the loader may merge one."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.seeding.failures import SeedingFailedError
from dmw.seeding.review_reads import (
    WITHOUT_BLOCKS,
    review_path,
    unchecked_questions_acknowledgement,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.seeding.api_client import DmwApiClient

LOADER_TITLE_PREFIX: Final = "Seed "


def change_set_title(seed_name: str, layer_name: str) -> str:
    """The title of a layer's change set; an open one left by an earlier run is merged."""
    return f"{LOADER_TITLE_PREFIX}{seed_name}: {layer_name}"


def pin_title(seed_name: str, libraries: Sequence[str], *, as_recorded: bool) -> str:
    """The title of a change set that pins the seed's libraries at their latest versions,
    or `as_recorded` before a replay, written for people: names, never a version's ID."""
    if not libraries:
        return change_set_title(seed_name, "pin no library")
    names = ", ".join(libraries[:-1]) + " and " if len(libraries) > 1 else ""
    if as_recorded:
        pinned = f"pin the {names}{libraries[-1]} as the next recorded change set had them"
    else:
        pinned = f"pin the latest {names}{libraries[-1]}"
    return change_set_title(seed_name, pinned)


def merge_loader_change_set(api: DmwApiClient, change_set_id: str, reason: str) -> str:
    """Merge the change set if its checks pass; a failing check is for a curator to look
    at, so it stops seeding and the change set stays open. Questions the seed holds without
    an expected answer are acknowledged as the seed holds them, and nothing else is."""
    review = api.review(change_set_id)
    findings = review.open_findings
    acknowledgement = (
        unchecked_questions_acknowledgement(
            api.json("GET", review_path(change_set_id), query=WITHOUT_BLOCKS)
        )
        if findings.needs_acknowledgement
        else None
    )
    if findings.needs_acknowledgement and acknowledgement is None:
        message = (
            f"The seed's change set {change_set_id} needs a curator's look before merging: "
            f"failing checks {findings.failing_check_ids or 'none'}, not runnable "
            f"{findings.not_runnable_check_ids or 'none'}, "
            f"{findings.conflict_finding_count} conflicts, "
            f"{findings.open_candidate_count} open duplicate candidates"
            f"{', checks not run' if findings.check_run_missing else ''}"
            f"{', conflict check not run' if findings.conflict_check_missing else ''}. "
            "Open it in Reviews."
        )
        raise SeedingFailedError(message)
    if not review.summary.caller_can_merge:
        message = f"You may not merge change set {change_set_id}: some items lack a curator."
        raise SeedingFailedError(message)
    api.merge(change_set_id, review.review.head, reason, acknowledgement=acknowledgement)
    return change_set_id
