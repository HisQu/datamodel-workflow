"""Replaying one recorded change set into a project through the change-set API, as a curator
would propose, revise and decide it. Saved runs and change set histories
(saved_run_seeding.py) replay their change sets through this, one at a time.

Running it again changes nothing: a replay is found by its title, and each revision is a
keyed write, so an interrupted replay resumes and one someone else committed to is left.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, cast

from dmw.content.public.project import read_item_file
from dmw.kernel.digests import sha256_digest
from dmw.kernel.errors import DmwError
from dmw.kernel.refs import VersionRef
from dmw.seeding.failures import SeedingFailedError
from dmw.seeding.history_versions import RecordedVersions, Standing, held_versions
from dmw.seeding.review_reads import WITHOUT_BLOCKS, nested_value, open_conflicts, review_path

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.seeding.api_client import ChangeSetHead, ChangeSetSummary, DmwApiClient, ReviewState
    from dmw.seeding.library_pins import ProjectPins
    from dmw.seeding.saved_runs import ReplayedChangeSet, ReplayedItem

_REPLAYED_STATES: Final = ("open", "sent_back", "merged", "scrapped")
_SHOWN: Final = 5


@dataclass(frozen=True, slots=True)
class ChangeSetReplay:
    change_set_id: str | None
    """`None` for a history's change set whose every version the project's head holds: there
    is nothing to replay. A saved run's change set always has one."""
    made: int
    """1 if this call proposed the replay."""
    edited: bool = False
    """An open replay whose head is not the replay's last write; it was left as it is."""
    past: bool = False
    """A history's change set the project is past: its items are at its own or later
    recorded versions (history_versions.py), so it was not replayed."""


def replay_change_set(
    api: DmwApiClient,
    project_id: str,
    change_set: ReplayedChangeSet,
    pins: ProjectPins | None = None,
    *,
    recorded: RecordedVersions | None = None,
) -> ChangeSetReplay:
    """The change set that replays `change_set` in the project. Each revision is a keyed
    write, so the replay's own record says how far it got: an unfinished replay resumes
    from its next revision; one someone else committed to since is never touched.
    With `recorded`, the versions its change set history records, it records a past state of
    the project's items (a history), not a run on its current items (a saved run): one the
    project has no replay of is replayed only on the versions it was recorded on, never over
    later ones (history_versions.py)."""
    historical = recorded is not None
    existing = _existing_replay(api, project_id, change_set, historical=historical)
    if existing is not None:
        return existing
    if recorded is not None:
        current = recorded.current(api, project_id, change_set)
        held = held_versions(api, project_id)
        if recorded.standing(change_set, current, held) is Standing.PAST:
            return ChangeSetReplay(change_set_id=None, made=0, past=True)
    if pins is not None and change_set.library_pins is not None:
        pins.restore(api, project_id, change_set.library_pins)
    keys = _revision_keys(change_set)
    revisions = _revisions(change_set)
    # A revision with no item (an export kept none of its items) writes nothing, as later
    # ones do: the replay opens with the first that writes, which no empty change set does.
    first = next((index for index, items in enumerate(revisions) if items), 0)
    if historical:
        opened = _first_change(api, project_id, change_set, revisions, first)
        if opened is None:
            return ChangeSetReplay(change_set_id=None, made=0)
        first, proposed = opened
    else:
        edits = [_edit(api, project_id, item) for item in revisions[first]]
        proposed = api.propose_change_set(
            project_id, change_set.replay_title, edits, client_key=keys[first], exact_items=True
        )
    change_set_id = proposed.change_set.change_set_id
    head = _own_head(api, project_id, proposed, keys[first])
    if head is not None:
        head = _write_revisions(
            api, project_id, change_set_id, change_set, _Progress(written=first + 1, head=head)
        )
    if head is None or not _finish_replay(
        api, change_set_id, change_set, "open", head, historical=historical
    ):
        return ChangeSetReplay(change_set_id=change_set_id, made=1, edited=True)
    _restore_reviews(api, change_set_id, change_set)
    return ChangeSetReplay(change_set_id=change_set_id, made=1)


def _existing_replay(
    api: DmwApiClient, project_id: str, change_set: ReplayedChangeSet, *, historical: bool
) -> ChangeSetReplay | None:
    """The replay an earlier load made, found by its title and resumed if unfinished;
    `None` if there is none."""
    keys = _revision_keys(change_set)
    for state in _REPLAYED_STATES:
        for existing in api.change_sets(project_id, state=state):
            if existing.title != change_set.replay_title:
                continue
            own_id = existing.change_set_id
            if state in {"open", "sent_back"}:
                progress = _replay_progress(api, project_id, existing, keys)
                if progress is None:
                    return ChangeSetReplay(change_set_id=own_id, made=0, edited=True)
                if not _replayed_completely(
                    existing, change_set, progress.written
                ) and not _resume_replay(
                    api, project_id, existing, change_set, progress, historical=historical
                ):
                    return ChangeSetReplay(change_set_id=own_id, made=0, edited=True)
            _restore_reviews(api, own_id, change_set)
            return ChangeSetReplay(change_set_id=own_id, made=0)
    return None


def _first_change(
    api: DmwApiClient,
    project_id: str,
    change_set: ReplayedChangeSet,
    revisions: list[tuple[ReplayedItem, ...]],
    first: int,
) -> tuple[int, ChangeSetHead] | None:
    """The first revision of a history's change set, from `first`, that changes the project,
    with the replay it opened; `None` if its head holds every version they record. The head
    holds them when the loader made them before the history recorded them: a library's
    declaration (its bindings and starters), or the `items/` layer of a server that ran the
    release first, as live servers did (items_history.py). Nothing is left to replay then."""
    keys = _revision_keys(change_set)
    for index in range(first, len(revisions)):
        if not revisions[index]:
            continue
        edits = [_edit(api, project_id, item) for item in revisions[index]]
        proposed = api.propose_unless_unchanged(
            project_id, change_set.replay_title, edits, client_key=keys[index], exact_items=True
        )
        if proposed is not None:
            return index, proposed
    return None


def _revisions(change_set: ReplayedChangeSet) -> list[tuple[ReplayedItem, ...]]:
    return [revision.items for revision in change_set.revisions] or [change_set.items]


def _revision_keys(change_set: ReplayedChangeSet) -> list[str]:
    """The retry key of each revision's write, from the title a second load finds it by."""
    replay = sha256_digest(change_set.replay_title.encode())
    return [f"seed-replay {replay} {number}" for number in range(len(_revisions(change_set)))]


@dataclass(frozen=True, slots=True)
class _Progress:
    written: int
    """How many of the recorded revisions the replay wrote."""
    head: str
    """The head its last write left, which is still the change set's head."""


def _replay_progress(
    api: DmwApiClient, project_id: str, existing: ChangeSetSummary, keys: list[str]
) -> _Progress | None:
    """How far the replay got; `None` if its head is not its own last write (`_own_write`)."""
    head = api.review(existing.change_set_id).review.head
    index = _own_write(api, project_id, existing, head, keys)
    return None if index is None else _Progress(written=index + 1, head=head)


def _own_head(api: DmwApiClient, project_id: str, written: ChangeSetHead, key: str) -> str | None:
    """The head the write of `key` left while it is still the change set's head: the
    response shows the head after the write's checks, which someone may have moved."""
    own = _own_write(api, project_id, written.change_set, written.head, [key])
    return None if own is None else written.head


def _own_write(
    api: DmwApiClient, project_id: str, change_set: ChangeSetSummary, head: str, keys: list[str]
) -> int | None:
    """Which of `keys` the change set's last keyed write, which left `head`, was given, if
    the replay's account made `head`; `None` otherwise. A key is any caller's to give; who
    made a commit is the server's record. Each replay write expects the head its last one
    left, so a head the replay made has only its commits below it."""
    keyed = change_set.last_keyed_commit
    if keyed is None or keyed.client_key not in keys or keyed.head != head:
        return None
    path = f"/projects/{project_id}/content/versions"
    (version,) = cast("list[JsonValue]", api.json("GET", path, query={"version": head}))
    if nested_value(version, "author") != api.signed_in_user().id:
        return None
    return keys.index(keyed.client_key)


def _replayed_completely(
    existing: ChangeSetSummary, change_set: ReplayedChangeSet, written: int
) -> bool:
    """Whether the replay reached its recorded end. One that ends merged or scrapped has
    not while it is open or sent back; one that ends sent back has once it was sent back,
    which happens only after its last revision; one that ends open, once all are written."""
    if change_set.merged or change_set.scrapped:
        return False
    history = change_set.review_history
    if history is not None and history.state == "sent_back":
        return "send_back" in existing.events
    return written == len(_revisions(change_set))


def _write_revisions(
    api: DmwApiClient,
    project_id: str,
    change_set_id: str,
    change_set: ReplayedChangeSet,
    progress: _Progress,
) -> str | None:
    """Write the revisions after `progress` on its head, each as its keyed write; the head
    the last of them left, or `progress.head` if none was left to write. `None`, and the
    rest left unwritten, once someone committed after one of them."""
    head = progress.head
    keys = _revision_keys(change_set)
    for key, items in list(zip(keys, _revisions(change_set), strict=True))[progress.written :]:
        edits = _edits_at(api, project_id, head, items)
        if edits:
            written = api.commit_item_edits(
                change_set_id, head, edits, client_key=key, exact_items=True
            )
            own = _own_head(api, project_id, written, key)
            if own is None:
                return None
            head = own
    return head


def _resume_replay(  # noqa: PLR0913 - the replay and its progress, by keyword
    api: DmwApiClient,
    project_id: str,
    existing: ChangeSetSummary,
    change_set: ReplayedChangeSet,
    progress: _Progress,
    *,
    historical: bool,
) -> bool:
    """Write the revisions an interrupted replay has not, on the head it left, then end
    it as recorded. A commit someone makes meanwhile fails the write instead, or leaves
    the replay unfinished: False then."""
    own_id, state = existing.change_set_id, existing.state
    target = (
        change_set.review_history.state
        if change_set.review_history is not None
        else ("merged" if change_set.merged else "scrapped" if change_set.scrapped else "open")
    )
    if state == "sent_back" and target not in {"sent_back", "scrapped"}:
        api.json(
            "POST",
            f"/content/change-sets/{own_id}/resubmit",
            json_body={"reason": "Resume the recorded seed proposal."},
        )
        state = "open"
    # Its keyed revision again: a write that changes nothing keeps its key on the head it
    # was given, so the key alone never says the head holds that revision.
    again = _Progress(written=progress.written - 1, head=progress.head)
    head = _write_revisions(api, project_id, own_id, change_set, again)
    return head is not None and _finish_replay(
        api, own_id, change_set, state, head, historical=historical
    )


def _finish_replay(  # noqa: PLR0913 - the replay and its head, by keyword
    api: DmwApiClient,
    change_set_id: str,
    change_set: ReplayedChangeSet,
    state: str,
    head: str,
    *,
    historical: bool,
) -> bool:
    """End the replay as recorded, deciding on `head`, the replay's last write. False, and
    the replay left as it is, if someone committed after it: their edit is not seeding's to
    merge, scrap or send back. The server refuses a decision on a head that moved later."""
    review = _checked_review(api, change_set_id, head) if change_set.merged else None
    review = review or api.review(change_set_id)
    if review.review.head != head:
        return False
    if change_set.merged:
        _merge(api, change_set_id, change_set, review, historical=historical)
    elif change_set.scrapped:
        _scrap(api, change_set_id, change_set, head)
    elif (
        state == "open"
        and change_set.review_history is not None
        and change_set.review_history.state == "sent_back"
    ):
        reasons = [
            t.reason for t in change_set.review_history.transitions if t.event == "send_back"
        ]
        api.json(
            "POST",
            f"/content/change-sets/{change_set_id}/decisions",
            json_body={
                "kind": "request_changes",
                "reviewed_head": head,
                "comment": reasons[-1] if reasons else "Historical review requested changes.",
            },
        )
    return True


def _checked_review(api: DmwApiClient, change_set_id: str, head: str) -> ReviewState:
    """The review once `head` is checked: a stop between a write and its checks leaves them
    to run now. The server checks the head it has; one someone moved stays undecided."""
    review = api.review(change_set_id)
    findings = review.open_findings
    if review.review.head == head and (
        findings.check_run_missing or findings.conflict_check_missing
    ):
        api.json("POST", f"/content/change-sets/{change_set_id}/checks")
        review = api.review(change_set_id)
    return review


def _restore_reviews(api: DmwApiClient, own_id: str, change_set: ReplayedChangeSet) -> None:
    if change_set.review_history is not None:
        api.json(
            "POST",
            f"/content/change-sets/{own_id}/review-history",
            json_body=change_set.review_history.portable().model_dump(mode="json"),
        )


def _scrap(api: DmwApiClient, change_set_id: str, change_set: ReplayedChangeSet, head: str) -> None:
    """Turn the replay down at `head` as the recorded proposal was, so it is not left open."""
    reason = (
        change_set.scrap_reason or f"Scrapped in saved run {change_set.recorded_change_set_id}."
    )
    body: JsonValue = {
        "kind": "scrap",
        "reviewed_head": head,
        "comment": reason[:2000],
    }
    api.json("POST", f"/content/change-sets/{change_set_id}/decisions", json_body=body)


def _edit(api: DmwApiClient, project_id: str, item: ReplayedItem) -> JsonValue:
    current = api.item_reference(project_id, item.item_id)
    based_on = str(VersionRef.parse(current).version) if current is not None else None
    if item.operation == "remove":
        return {
            "operation": "remove",
            "kind": item.kind,
            "item_id": item.item_id,
            "based_on": based_on,
        }
    return _edit_of(item, "create" if current is None else "replace", based_on)


def _edit_of(item: ReplayedItem, operation: str, based_on: str | None) -> JsonValue:
    if item.file is None:
        message = f"The saved run's item {item.item_id} has no file to {item.operation} it with."
        raise SeedingFailedError(message)
    try:
        content: JsonValue = read_item_file(item.file.encode()).content.model_dump(mode="json")
    except DmwError as error:
        message = f"The saved run's item {item.item_id} is no valid item file: {error.message}"
        raise SeedingFailedError(message) from error
    edit: dict[str, JsonValue] = {
        "operation": operation,
        "item_id": item.item_id,
        "content": content,
    }
    if based_on is not None:
        edit["based_on"] = based_on
    return edit


def _edits_at(
    api: DmwApiClient, project_id: str, head: str, items: tuple[ReplayedItem, ...]
) -> list[JsonValue]:
    """The edits that bring an open change set's head to a revision's files."""
    at_head = {entry.item_id: entry.reference for entry in api.items(project_id, head)}
    edits: list[JsonValue] = []
    for item in items:
        current = at_head.get(item.item_id)
        based_on = None if current is None else str(VersionRef.parse(current).version)
        if item.operation == "remove":
            if current is not None:
                edits.append(
                    {
                        "operation": "remove",
                        "kind": item.kind,
                        "item_id": item.item_id,
                        "based_on": based_on,
                    }
                )
            continue
        edit = _edit_of(item, "create" if current is None else "replace", based_on)
        edits.append(edit)
    return edits


def _merge(
    api: DmwApiClient,
    change_set_id: str,
    change_set: ReplayedChangeSet,
    state: ReviewState,
    *,
    historical: bool,
) -> None:
    """Merge the replay at the head of `state` as the recorded change set was merged.
    Conflicts a curator acknowledged then (examples that use changed terms, say) are
    acknowledged again with the recorded reason, and where the record names them
    (`acknowledged_conflicts`), only those: any other, such as an item that uses the term
    since, stops seeding for a curator, as the loader's own change sets do. A history replay
    also acknowledges failing process checks: the process graph is written by today's
    server, not by the release the change set was checked on, so the recorded version's
    own shapes and
    questions read it in terms it no longer has (V21: old versions stay as history; the
    loader's `items/` brings the current ones). A saved run replays on the current items,
    so its failing process checks are current ones and stop seeding. A failing model check,
    or a check that cannot run, always stops it: the model replays byte for byte, so its
    failure is a replay that went wrong."""
    review = api.json("GET", review_path(change_set_id), query=WITHOUT_BLOCKS)
    if not isinstance(review, dict):
        message = f"Change set {change_set_id} has no review to read."
        raise SeedingFailedError(message)
    findings = state.open_findings
    process_checks = _process_check_ids(review) if historical else set()
    stopping = [
        *(check for check in findings.failing_check_ids if check not in process_checks),
        *findings.not_runnable_check_ids,
        # No merge acknowledges checks that never ran (`_checked_review` runs them first).
        *(["none ran"] if findings.check_run_missing or findings.conflict_check_missing else []),
    ]
    if stopping:
        message = (
            f"The replay of {change_set.recorded_change_set_id} fails checks {stopping}; it "
            f"stays open as change set {change_set_id}."
        )
        raise SeedingFailedError(message)
    unrecorded = _unrecorded_conflicts(review, change_set)
    if unrecorded:
        message = (
            f"The replay of {change_set.recorded_change_set_id} has conflicts its record does "
            f"not name: {', '.join(unrecorded[:_SHOWN])}; it stays open as change set "
            f"{change_set_id} for a curator's look in Reviews."
        )
        raise SeedingFailedError(message)
    reason = (
        change_set.merge_reason or f"Replayed from saved run {change_set.recorded_change_set_id}."
    )
    acknowledgement: JsonValue = None
    if findings.needs_acknowledgement:
        historical_note = (
            "Its process checks ran on today's process graph, which the version it recorded "
            "was not checked on. "
            if set(findings.failing_check_ids) & process_checks
            else ""
        )
        acknowledgement = {
            "check_run_id": nested_value(review, "review", "checks", "check_run_id"),
            "conflict_check_id": nested_value(review, "conflict_check", "conflict_check_id"),
            "note": f"Acknowledged as when it was recorded: {historical_note}{reason}"[:2000],
            # Its shapes violations too, which would block a curator's merge (reviews.md R-3).
            "replays_recorded_history": historical,
        }
    api.merge(change_set_id, state.review.head, reason, acknowledgement=acknowledgement)


def _unrecorded_conflicts(review: JsonValue, change_set: ReplayedChangeSet) -> list[str]:
    """The replay's conflicts that the recorded merge did not acknowledge, as text; all of
    them if the review lists fewer than it counts. A record from before conflicts were
    recorded (`None`) names none to compare: it is acknowledged with its reason, as before."""
    if change_set.acknowledged_conflicts is None:
        return []
    current = open_conflicts(review)
    if current is None:
        return ["more conflicts than its review lists"]
    recorded = {conflict.key for conflict in change_set.acknowledged_conflicts or ()}
    return [f"{kind} {term} by {used_by}" for kind, term, used_by in sorted(current - recorded)]


def _process_check_ids(review: JsonValue) -> set[str]:
    """The IDs of the review head's process checks (the check run's `process` section)."""
    results = nested_value(review, "review", "checks", "process", "results")
    if not isinstance(results, list):
        return set()
    return {
        str(result["check_id"])
        for result in results
        if isinstance(result, dict) and "check_id" in result
    }
