"""Loading a seed's saved runs into a project (Thread import): each run's change sets are
replayed through the change-set API, as a curator would propose and merge them, then the
recorded Thread is imported. No model runs. Each change set replays through
change_set_replay.py.

Running it again changes nothing: a replay is found by its title, and the server imports
a recording into a project once. Change set histories (change_set_history.py) are replayed
the same way, without a Thread.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.content.public.project import ProcessChecks
from dmw.seeding.change_set_history import ChangeSetHistory
from dmw.seeding.change_set_replay import ChangeSetReplay, replay_change_set
from dmw.seeding.document_versions import documents_of
from dmw.seeding.failures import SeedingFailedError
from dmw.seeding.history_versions import RecordedVersions

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.seeding.api_client import DmwApiClient
    from dmw.seeding.document_versions import LoadedDocuments
    from dmw.seeding.library_pins import ProjectPins
    from dmw.seeding.saved_runs import ReplayedChangeSet, SavedRun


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
    replays_past: tuple[str, ...] = ()
    """Titles of a history's change sets the project is past: their items are at their own
    or later recorded versions, so they were not replayed (history_versions.py)."""


def seed_saved_runs(
    api: DmwApiClient,
    project_id: str,
    runs: tuple[SavedRun | ChangeSetHistory, ...],
    pins: ProjectPins | None = None,
    loaded: LoadedDocuments | None = None,
) -> tuple[SavedRunReport, ...]:
    """Import compatible runs in order, reporting document mismatches as omissions.
    Other failures still raise `SeedingFailedError`; they are not compatibility issues.
    With `pins`, each replay first pins the libraries as its recording names them. `loaded`:
    the loaded corpus's version of each recorded document (document_versions.py); `None`
    when the seed loaded no corpus."""
    return tuple(
        replay_history(api, project_id, run, pins)
        if isinstance(run, ChangeSetHistory)
        else _seed_saved_run(api, project_id, loaded, run, pins)
        for run in runs
    )


def replay_history(  # noqa: PLR0913 - the history, where, and what it replays against
    api: DmwApiClient,
    project_id: str,
    history: ChangeSetHistory,
    pins: ProjectPins | None = None,
    *,
    retired: frozenset[str] = frozenset(),
    recorded: RecordedVersions | None = None,
    last_version: str | None = None,
) -> SavedRunReport:
    """Replay a history's change sets in order, as their curators merged them. A recorded
    replace of an item the seed retires (`retired`) that the project no longer holds is left
    out: the project removed it, and a removed item comes back only as draft or active.
    Each is replayed only on the versions the seed's histories (`recorded`, this one alone
    by default) recorded before it; one the project is past is left out and named in the
    report, and one over versions no history records stops the load (history_versions.py).
    With `last_version`, the recorded change set the seed's histories end with, the process
    graph is checked at that one and at none before it."""
    versions = recorded if recorded is not None else RecordedVersions.of((history,))

    def process_checks(change_set: ReplayedChangeSet) -> ProcessChecks:
        if last_version is None:
            return ProcessChecks.AS_TOUCHED
        is_last = change_set.recorded_change_set_id == last_version
        return ProcessChecks.ALWAYS if is_last else ProcessChecks.OMITTED

    replays = [
        replay_change_set(
            api,
            project_id,
            _without_removed(api, project_id, change_set, retired),
            pins,
            recorded=versions,
            process_checks=process_checks(change_set),
        )
        for change_set in history.change_sets
    ]
    source = history.exported_from
    return SavedRunReport(
        title=f"Change sets of {source.project} up to {source.model_version[:12]}",
        thread_id=None,
        change_sets_replayed=sum(replay.made for replay in replays),
        edited_replays_left=_edited_titles(history.change_sets, replays),
        replays_past=tuple(
            change_set.replay_title
            for change_set, replay in zip(history.change_sets, replays, strict=True)
            if replay.past
        ),
    )


def _without_removed(
    api: DmwApiClient, project_id: str, change_set: ReplayedChangeSet, retired: frozenset[str]
) -> ReplayedChangeSet:
    """The change set without its replaces of retired items the project no longer holds; an
    item it creates itself stays, with every revision of it."""
    recorded = [
        item
        for items in (change_set.items, *(revision.items for revision in change_set.revisions))
        for item in items
    ]
    created = {item.item_id for item in recorded if item.operation == "create"}
    replaced = {
        item.item_id
        for item in recorded
        if item.operation == "replace" and item.item_id in retired - created
    }
    removed = {item_id for item_id in replaced if api.item_reference(project_id, item_id) is None}
    if not removed:
        return change_set
    return change_set.model_copy(
        update={
            "items": tuple(item for item in change_set.items if item.item_id not in removed),
            "revisions": tuple(
                revision.model_copy(
                    update={
                        "items": tuple(
                            item for item in revision.items if item.item_id not in removed
                        )
                    }
                )
                for revision in change_set.revisions
            ),
        }
    )


def _seed_saved_run(
    api: DmwApiClient,
    project_id: str,
    loaded: LoadedDocuments | None,
    run: SavedRun,
    pins: ProjectPins | None,
) -> SavedRunReport:
    corpus_id = loaded.corpus_id if loaded is not None else None
    corpus_version = _corpus_version(api, project_id, corpus_id) if run.names_a_corpus else None
    recorded = documents_of(run.thread) if loaded is not None else ()
    documents = {d.version: loaded.versions[d] for d in recorded if loaded and d in loaded.versions}
    incompatible = [loaded.reasons[d] for d in recorded if loaded and d in loaded.reasons]
    if incompatible:
        return SavedRunReport(
            title=str(run.thread.get("title")),
            thread_id=None,
            change_sets_replayed=0,
            omitted_reason="; ".join(incompatible),
        )
    replays = [
        replay_change_set(api, project_id, change_set, pins) for change_set in run.change_sets
    ]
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


def _edited_titles(
    change_sets: tuple[ReplayedChangeSet, ...], replays: list[ChangeSetReplay]
) -> tuple[str, ...]:
    return tuple(
        change_set.replay_title
        for change_set, replay in zip(change_sets, replays, strict=True)
        if replay.edited
    )


def _corpus_version(api: DmwApiClient, project_id: str, corpus_id: str | None) -> str:
    corpora = [corpus for corpus in api.corpora(project_id) if corpus.corpus_id == corpus_id]
    if not corpora:
        message = "A saved run names corpus documents, but the seed loaded no corpus."
        raise SeedingFailedError(message)
    return corpora[0].latest_version
