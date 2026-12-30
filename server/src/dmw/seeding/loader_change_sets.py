"""The change sets the loader makes itself: how they are titled, so a second load and an
export tell them from recorded ones, and when the loader may merge one."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, Final

from dmw.kernel.checks import CannotRunReason
from dmw.kernel.refs import CollectionVersionRef
from dmw.seeding.failures import SeedingFailedError
from dmw.seeding.review_reads import (
    WITHOUT_BLOCKS,
    cannot_run_reasons,
    review_findings,
    review_path,
    unchecked_questions_acknowledgement,
    with_reasons,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from pydantic import JsonValue

    from dmw.seeding.api_client import DmwApiClient

LOADER_TITLE_PREFIX: Final = "Seed "


def change_set_title(seed_name: str, layer_name: str) -> str:
    """The title of a layer's change set; an open one left by an earlier run is merged."""
    return f"{LOADER_TITLE_PREFIX}{seed_name}: {layer_name}"


def made_by_loader(api: DmwApiClient, project_id: str) -> Callable[[str, str], bool]:
    """Whether a seed load's own change set made the item's latest version, by item ID, and
    that latest version is the one `reference` names: the check is bound to the version its
    caller read and acts on (#321). The server reads the origins at `main`'s head, after the
    caller's read, so a person's newer version already shows as theirs."""
    loader_change_sets = {
        change_set.change_set_id
        for change_set in api.change_sets(project_id, state="merged")
        if change_set.title.startswith(LOADER_TITLE_PREFIX)
    }
    latest = str(CollectionVersionRef.parse(api.project_content(project_id).latest_version).commit)

    def _is_loader(item_id: str, reference: str) -> bool:
        origins = api.item_origins(project_id, item_id, latest)
        if not origins or origins[0].reference != reference:
            return False
        made_by = origins[0].made_by
        return made_by is not None and made_by.change_set_id in loader_change_sets

    return _is_loader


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
    an expected answer are acknowledged as the seed holds them, and nothing else is. Checks
    the engine stopped run once more first (`run_stopped_checks_again`)."""
    review = api.review(change_set_id)
    acknowledgement = None
    if review.open_findings.needs_acknowledgement:
        read = api.json("GET", review_path(change_set_id), query=WITHOUT_BLOCKS)
        findings = review_findings(read)
        others = replace(findings, not_runnable_check_ids=(), unchecked_question_ids=())
        read = run_stopped_checks_again(api, change_set_id, read, blocked=others.any)
        acknowledgement = unchecked_questions_acknowledgement(read)
        if acknowledgement is None and review_findings(read).any:
            raise SeedingFailedError(_needs_a_curator(change_set_id, read))
    if not review.summary.caller_can_merge:
        message = f"You may not merge change set {change_set_id}: some items lack a curator."
        raise SeedingFailedError(message)
    api.merge(change_set_id, review.review.head, reason, acknowledgement=acknowledgement)
    return change_set_id


def run_stopped_checks_again(
    api: DmwApiClient, change_set_id: str, review: JsonValue, *, blocked: bool
) -> JsonValue:
    """The review to judge by. Where all that stops its merge is checks the engine stopped for a
    passing reason (`is_transient`), which say nothing about the content, they run again first, as
    "Check this version" runs them: once for each change set a load meets. `blocked`: something
    other than a check that could not run stops it too."""
    reasons = set[CannotRunReason]().union(*cannot_run_reasons(review).values())
    if blocked or not reasons or not all(reason.is_transient for reason in reasons):
        return review
    api.json("POST", f"/content/change-sets/{change_set_id}/checks")
    return api.json("GET", review_path(change_set_id), query=WITHOUT_BLOCKS)


def _needs_a_curator(change_set_id: str, review: JsonValue) -> str:
    """What stops the loader at a change set, all of what is open, for the log."""
    findings = review_findings(review)
    return (
        f"The seed's change set {change_set_id} needs a curator's look before merging: "
        f"failing checks {list(findings.failing_check_ids) or 'none'}, not runnable "
        f"{with_reasons(review, findings.not_runnable_check_ids) or 'none'}, "
        f"{findings.conflict_finding_count} conflicts, "
        f"{findings.open_candidate_count} open duplicate candidates"
        f"{', checks not run' if findings.check_run_missing else ''}"
        f"{', conflict check not run' if findings.conflict_check_missing else ''}. "
        "Open it in Reviews."
    )
