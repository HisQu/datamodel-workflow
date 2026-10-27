"""Loading a seed's saved runs into a project (Thread import): each run's change sets are
replayed through the change-set API, as a curator would propose and merge them, then the
recorded Thread is imported. No model runs.

Running it again changes nothing: a replay is found by its title, and the server imports
a recording into a project once. Change set histories (change_set_history.py) are replayed
the same way, without a Thread.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.content.public.project import read_item_file
from dmw.kernel.digests import sha256_digest
from dmw.kernel.errors import DmwError
from dmw.seeding.change_set_history import ChangeSetHistory
from dmw.seeding.failures import SeedingFailedError

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.seeding.api_client import ChangeSetHead, ChangeSetSummary, DmwApiClient, ReviewState
    from dmw.seeding.library_pins import ProjectPins
    from dmw.seeding.saved_runs import ReplayedChangeSet, ReplayedItem, SavedRun

_REPLAYED_STATES: Final = ("open", "sent_back", "merged", "scrapped")
_DOCUMENTS_PAGE: Final = 500


@dataclass(frozen=True, slots=True)
class SavedRunReport:
    title: str
    thread_id: str | None
    """`None` for a change set history or an omitted recording."""
    change_sets_replayed: int
    omitted_reason: str | None = None
    """An incompatible recording was not replayed or imported; names its document keys."""
    edited_replays_left: tuple[str, ...] = ()
    """Titles of open replays someone committed to after the replay's last write, or that
    no keyed replay wrote: left as they are, unresumed or unfinished."""


@dataclass(frozen=True, slots=True)
class _Replayed:
    change_set_id: str
    made: int
    """1 if this call proposed the replay."""
    edited: bool = False
    """An open replay whose head is not the replay's last write; it was left as it is."""


def seed_saved_runs(
    api: DmwApiClient,
    project_id: str,
    corpus_id: str | None,
    runs: tuple[SavedRun | ChangeSetHistory, ...],
    pins: ProjectPins | None = None,
) -> tuple[SavedRunReport, ...]:
    """Import compatible runs in order, reporting document mismatches as omissions.
    Other failures still raise `SeedingFailedError`; they are not compatibility issues.
    With `pins`, each replay first pins the libraries as its recording names them."""
    return tuple(
        replay_history(api, project_id, run, pins)
        if isinstance(run, ChangeSetHistory)
        else _seed_saved_run(api, project_id, corpus_id, run, pins)
        for run in runs
    )


def replay_history(
    api: DmwApiClient,
    project_id: str,
    history: ChangeSetHistory,
    pins: ProjectPins | None = None,
) -> SavedRunReport:
    """Replay a history's change sets in order, as their curators merged them."""
    replays = [_replay(api, project_id, change_set, pins) for change_set in history.change_sets]
    source = history.exported_from
    return SavedRunReport(
        title=f"Change sets of {source.project} up to {source.model_version[:12]}",
        thread_id=None,
        change_sets_replayed=sum(replay.made for replay in replays),
        edited_replays_left=_edited_titles(history.change_sets, replays),
    )


def _seed_saved_run(
    api: DmwApiClient,
    project_id: str,
    corpus_id: str | None,
    run: SavedRun,
    pins: ProjectPins | None,
) -> SavedRunReport:
    corpus_version = _corpus_version(api, project_id, corpus_id) if run.names_a_corpus else None
    documents = (
        _documents_by_key(api, corpus_version, run.recorded_documents)
        if corpus_version is not None
        else {}
    )
    incompatible = _incompatible_documents(api, run, documents)
    if incompatible:
        return SavedRunReport(
            title=str(run.thread.get("title")),
            thread_id=None,
            change_sets_replayed=0,
            omitted_reason="; ".join(incompatible),
        )
    replays = [_replay(api, project_id, change_set, pins) for change_set in run.change_sets]
    change_sets = {
        change_set.recorded_change_set_id: replay.change_set_id
        for change_set, replay in zip(run.change_sets, replays, strict=True)
    }
    run_change_sets: dict[str, JsonValue] = {
        recorded: change_sets[recorded] for recorded in run.recorded_change_set_ids
    }
    body: JsonValue = {
        "recording": run.thread,
        "provenance": run.provenance.model_dump(mode="json"),
        "content_version": api.project_content(project_id).latest_version,
        "corpus_version": corpus_version,
        "documents": dict(documents),
        "change_sets": run_change_sets,
    }
    imported = api.json("POST", f"/projects/{project_id}/threads/imports", json_body=body)
    thread_id = imported.get("thread_id") if isinstance(imported, dict) else None
    return SavedRunReport(
        title=str(run.thread.get("title")),
        thread_id=str(thread_id),
        change_sets_replayed=sum(replay.made for replay in replays),
        edited_replays_left=_edited_titles(run.change_sets, replays),
    )


def _incompatible_documents(
    api: DmwApiClient, run: SavedRun, documents: dict[str, str]
) -> list[str]:
    """Check actual imported text before replaying any of this recording's changes.
    Keep recordings and their digests unchanged, even when the corpus has moved on."""
    reasons: list[str] = []
    recorded = run.thread.get("documents", [])
    for document in recorded if isinstance(recorded, list) else []:
        if not isinstance(document, dict):
            continue  # The import endpoint validates malformed recordings.
        key, version = str(document["key"]), str(document["version"])
        own = documents.get(version)
        if own is None:
            reasons.append(f"{key}: missing from the imported corpus")
            continue
        opened = api.json("GET", f"/content/documents/{own}")
        if not isinstance(opened, dict) or not isinstance(opened.get("text"), str):
            message = f"The server returned no text for corpus document {key}."
            raise SeedingFailedError(message)
        if opened.get("key") != key:
            message = f"The server mapped corpus document {key} to another key."
            raise SeedingFailedError(message)
        if sha256_digest(str(opened["text"]).encode()) != document["text_sha256"]:
            reasons.append(f"{key}: recorded text differs from the imported corpus")
    return reasons


def _edited_titles(
    change_sets: tuple[ReplayedChangeSet, ...], replays: list[_Replayed]
) -> tuple[str, ...]:
    return tuple(
        change_set.replay_title
        for change_set, replay in zip(change_sets, replays, strict=True)
        if replay.edited
    )


def _replay(
    api: DmwApiClient,
    project_id: str,
    change_set: ReplayedChangeSet,
    pins: ProjectPins | None = None,
) -> _Replayed:
    """The change set that replays `change_set` in the project. Each revision is a keyed
    write, so the replay's own record says how far it got: an unfinished replay resumes
    from its next revision; one someone else committed to since is never touched."""
    keys = _revision_keys(change_set)
    for state in _REPLAYED_STATES:
        for existing in api.change_sets(project_id, state=state):
            if existing.title == change_set.replay_title:
                own_id = existing.change_set_id
                if state in {"open", "sent_back"}:
                    progress = _replay_progress(api, existing, keys)
                    if progress is None:
                        return _Replayed(change_set_id=own_id, made=0, edited=True)
                    if not _replayed_completely(
                        existing, change_set, progress.written
                    ) and not _resume_replay(api, project_id, existing, change_set, progress):
                        return _Replayed(change_set_id=own_id, made=0, edited=True)
                _restore_reviews(api, own_id, change_set)
                return _Replayed(change_set_id=own_id, made=0)
    if pins is not None and change_set.library_pins is not None:
        pins.restore(api, project_id, change_set.library_pins)
    revisions = _revisions(change_set)
    edits = [_edit(api, project_id, item) for item in revisions[0]]
    proposed = api.propose_change_set(
        project_id, change_set.replay_title, edits, client_key=keys[0]
    )
    change_set_id = proposed.change_set.change_set_id
    head = _own_head(proposed, keys[0])
    if head is not None:
        head = _write_revisions(
            api, project_id, change_set_id, change_set, _Progress(written=1, head=head)
        )
    if head is None or not _finish_replay(api, change_set_id, change_set, "open", head):
        return _Replayed(change_set_id=change_set_id, made=1, edited=True)
    _restore_reviews(api, change_set_id, change_set)
    return _Replayed(change_set_id=change_set_id, made=1)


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
    api: DmwApiClient, existing: ChangeSetSummary, keys: list[str]
) -> _Progress | None:
    """How far the replay got; `None` if someone else committed since its last write, or
    the change set is no keyed replay of these revisions."""
    keyed = existing.last_keyed_commit
    if keyed is None or keyed.client_key not in keys:
        return None
    if api.review(existing.change_set_id).review.head != keyed.head:
        return None
    return _Progress(written=keys.index(keyed.client_key) + 1, head=keyed.head)


def _own_head(written: ChangeSetHead, key: str) -> str | None:
    """The head the write of `key` left, while it is still the change set's head. `None` if
    someone committed after it: the response shows the head after the write's checks."""
    keyed = written.change_set.last_keyed_commit
    if keyed is None or keyed.client_key != key or keyed.head != written.head:
        return None
    return keyed.head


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
            written = api.commit_item_edits(change_set_id, head, edits, client_key=key)
            own = _own_head(written, key)
            if own is None:
                return None
            head = own
    return head


def _resume_replay(
    api: DmwApiClient,
    project_id: str,
    existing: ChangeSetSummary,
    change_set: ReplayedChangeSet,
    progress: _Progress,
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
    head = _write_revisions(api, project_id, own_id, change_set, progress)
    return head is not None and _finish_replay(api, own_id, change_set, state, head)


def _finish_replay(
    api: DmwApiClient,
    change_set_id: str,
    change_set: ReplayedChangeSet,
    state: str,
    head: str,
) -> bool:
    """End the replay as recorded, deciding on `head`, the replay's last write. False, and
    the replay left as it is, if someone committed after it: their edit is not seeding's to
    merge, scrap or send back. The server refuses a decision on a head that moved later."""
    review = api.review(change_set_id)
    if review.review.head != head:
        return False
    if change_set.merged:
        _merge(api, change_set_id, change_set, review)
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
    based_on = current.split("@", 1)[1] if current is not None else None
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
        based_on = None if current is None else current.split("@", 1)[1]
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
    api: DmwApiClient, change_set_id: str, change_set: ReplayedChangeSet, state: ReviewState
) -> None:
    """Merge the replay at the head of `state` as the recorded change set was merged.
    Findings a curator acknowledged then (conflicts with examples that use changed terms,
    say) are acknowledged again with the recorded reason; a failing check still stops
    seeding."""
    review = api.json("GET", f"/content/change-sets/{change_set_id}/review")
    if not isinstance(review, dict):
        message = f"Change set {change_set_id} has no review to read."
        raise SeedingFailedError(message)
    findings = state.open_findings
    if findings.failing_check_ids or findings.not_runnable_check_ids:
        message = (
            f"The replay of {change_set.recorded_change_set_id} fails checks "
            f"{findings.failing_check_ids or findings.not_runnable_check_ids}; it stays open "
            f"as change set {change_set_id}."
        )
        raise SeedingFailedError(message)
    reason = (
        change_set.merge_reason or f"Replayed from saved run {change_set.recorded_change_set_id}."
    )
    acknowledgement: JsonValue = None
    if findings.needs_acknowledgement:
        acknowledgement = {
            "check_run_id": _nested_id(review, "review", "checks", "check_run_id"),
            "conflict_check_id": _nested_id(review, "conflict_check", "conflict_check_id"),
            "note": f"Acknowledged as when it was recorded: {reason}"[:2000],
        }
    api.merge(change_set_id, state.review.head, reason, acknowledgement=acknowledgement)


def _nested_id(value: JsonValue, *path: str) -> JsonValue:
    for key in path:
        value = value.get(key) if isinstance(value, dict) else None
    return value


def _corpus_version(api: DmwApiClient, project_id: str, corpus_id: str | None) -> str:
    corpora = [corpus for corpus in api.corpora(project_id) if corpus.corpus_id == corpus_id]
    if not corpora:
        message = "A saved run names corpus documents, but the seed loaded no corpus."
        raise SeedingFailedError(message)
    return corpora[0].latest_version


def _documents_by_key(
    api: DmwApiClient, corpus_version: str, recorded: tuple[tuple[str, str], ...]
) -> dict[str, str]:
    """Recorded version → this corpus version's document of the same key, if present."""
    corpus_id, commit = corpus_version.split("@")
    wanted = dict(recorded)
    found: dict[str, str] = {}
    offset = 0
    while len(found) < len(wanted):
        query = {"offset": str(offset), "limit": str(_DOCUMENTS_PAGE)}
        page = api.json("GET", f"/corpora/{corpus_id}/versions/{commit}/documents", query=query)
        documents = page.get("documents", []) if isinstance(page, dict) else []
        if not isinstance(documents, list) or not documents:
            break
        for document in documents:
            if isinstance(document, dict) and document.get("key") in wanted:
                found[wanted[str(document["key"])]] = str(document["reference"])
        offset += len(documents)
    return found
