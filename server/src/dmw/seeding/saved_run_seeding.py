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
from typing import TYPE_CHECKING, Final

from dmw.kernel.digests import sha256_digest
from dmw.seeding.change_set_history import ChangeSetHistory
from dmw.seeding.change_set_replay import ChangeSetReplay, replay_change_set
from dmw.seeding.failures import SeedingFailedError

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.seeding.api_client import DmwApiClient
    from dmw.seeding.library_pins import ProjectPins
    from dmw.seeding.saved_runs import ReplayedChangeSet, SavedRun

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
    replays = [
        replay_change_set(api, project_id, change_set, pins, historical=True)
        for change_set in history.change_sets
    ]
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
