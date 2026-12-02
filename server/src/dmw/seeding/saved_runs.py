"""Saved runs: a Thread recorded on one server, to be shown as a finished example on
another (`dmw-saved-run-export`, and the `saved_runs` folder of a seed).

A saved run file (`dmw-saved-run/1`, JSON) holds:

- `thread`: the Thread's log as recorded (`dmw-thread-recording/1`), with the recording
  server's own IDs, which the importing server maps to its own;
- `change_sets`: the project content change sets to replay first, in order, each with the
  exact stored file of every item it changed: those the run made, and any it was run after
  (`--after-change-set`), such as a capability override; and its revisions, the heads the
  Thread saw before the final one, so the item versions it read there exist on replay;
- `provenance`: when, with which agent and model, and with which connector it ran;
- `corpus_keys`: the corpus documents it names, so a seed's corpus sample includes them.

Export reads only through the HTTP API, as any client would.
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Final, Literal

from pydantic import BaseModel, ConfigDict, JsonValue

from dmw.content.public.reviews import ReviewHistory
from dmw.kernel.digests import sha256_digest
from dmw.kernel.refs import CollectionVersionRef, version_references_in
from dmw.seeding.failures import SeedingFailedError
from dmw.seeding.library_pins import LibraryPin, recorded_pins
from dmw.seeding.replay_titles import replay_title
from dmw.seeding.review_reads import (
    REVIEWED_LEVELS,
    WITHOUT_BLOCKS,
    ConflictKey,
    nested_value,
    review_path,
    stored_findings,
)

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence

    from dmw.seeding.api_client import DmwApiClient

SAVED_RUN_FORMAT: Final = "dmw-saved-run/1"
RECORDING_FORMAT: Final = "dmw-thread-recording/1"
ENTRIES_PAGE: Final = 500
USER_FIELDS: Final = frozenset({"user_id", "host", "requested_by", "by", "from_user", "to_user"})
"""Payload fields that name a user: the import names the importing user instead."""
NO_AGENT: Final = "no agent: tool steps only"
PROPOSE_CHANGE_SET: Final = "propose_change_set"


class _Model(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class SavedRunProvenance(_Model):
    recorded_at: datetime
    model: str
    connector_version: str


class ReplayedItem(_Model):
    kind: str
    item_id: str
    operation: Literal["create", "replace", "remove"]
    file: str | None
    """The item's stored file at the change set's head; `None` when it is removed."""


class ReplayedRevision(_Model):
    """One head of a change set: the items that differ from the head before it (from its
    base, for the first), with their exact files."""

    items: tuple[ReplayedItem, ...]


class RecordedConflict(_Model):
    """A finding the merged review showed its curator, at level conflict or check, which the
    merge acknowledged (review_reads.py)."""

    kind: str
    term: str
    used_by: str
    """The item that uses the term, by ID, or for work another module keeps, its identifier."""

    @property
    def key(self) -> ConflictKey:
        return (self.kind, self.term, self.used_by)


class ReplayedChangeSet(_Model):
    recorded_change_set_id: str
    title: str
    merged: bool
    merge_reason: str | None
    items: tuple[ReplayedItem, ...]
    scrapped: bool = False
    """A proposal a curator turned down; its replay is scrapped again, with the same reason."""
    scrap_reason: str | None = None
    revisions: tuple[ReplayedRevision, ...] = ()
    """Its heads in order, the final one last, when a Thread read versions of earlier
    ones; empty when only the final head matters (`items` then replays it)."""
    review_history: ReviewHistory | None = None
    """External historical evidence. None means unknown, never an invented approval."""
    library_pins: tuple[LibraryPin, ...] | None = None
    """The library states its project pinned at its base, which its replay pins first;
    `None` in seeds recorded before pins were (their replay keeps the pins it finds)."""
    acknowledged_conflicts: tuple[RecordedConflict, ...] | None = None
    """What its merge acknowledged: the findings (conflicts and checks) its review showed the
    curator in the conflict check the acknowledgement names; empty when it acknowledged
    none. A replay acknowledges a conflict only if it is among them, and stops for a
    curator at any other. Exports always record it. `None` in seeds recorded before they
    did (older history files):
    their replay acknowledges its conflicts with the recorded reason,
    as before, a known gap (provisional, 30 Nov)."""

    @property
    def replay_title(self) -> str:
        """The title of its replay, by which a second load finds it (`replay_titles.py`)."""
        return replay_title(self.title, self.recorded_change_set_id)


class SavedRun(_Model):
    format: Literal["dmw-saved-run/1"]
    provenance: SavedRunProvenance
    corpus_keys: tuple[str, ...]
    change_sets: tuple[ReplayedChangeSet, ...]
    thread: dict[str, JsonValue]
    """The recording the import endpoint receives; read there, passed on as it is here."""

    @property
    def recorded_change_set_ids(self) -> tuple[str, ...]:
        value = self.thread.get("change_set_ids", [])
        return tuple(str(member) for member in value) if isinstance(value, list) else ()

    @property
    def names_a_corpus(self) -> bool:
        recorded = self.thread.get("recorded")
        return isinstance(recorded, dict) and recorded.get("corpus_collection_id") is not None

    @property
    def recorded_documents(self) -> tuple[tuple[str, str], ...]:
        """(key, recorded version) of each document the run names."""
        value = self.thread.get("documents", [])
        return tuple(
            (str(document["key"]), str(document["version"]))
            for document in (value if isinstance(value, list) else [])
            if isinstance(document, dict)
        )


def read_saved_run(content: bytes, *, shown_as: str) -> SavedRun:
    try:
        return SavedRun.model_validate_json(content)
    except ValueError as error:  # a ValidationError is a ValueError
        message = f"{shown_as} is not a {SAVED_RUN_FORMAT} file: {error}"
        raise SeedingFailedError(message) from error


def export_saved_run(
    api: DmwApiClient, thread_id: str, *, after_change_sets: Sequence[str] = ()
) -> SavedRun:
    """The Thread as a saved run; `SeedingFailedError` if it is still live or running."""
    thread = _object(api.json("GET", f"/threads/{thread_id}"))
    facts = _object(thread["facts"])
    if facts["state"] == "live" or _object(facts["detail"]).get("open_turn") is not None:
        message = f"Thread {thread_id} is live or running; detach it before saving it."
        raise SeedingFailedError(message)
    entries = list(_entries(api, thread_id))
    bindings = _object(facts["bindings"])
    content_collection = _collection_of(bindings["content_version"])
    corpus_version = bindings.get("corpus_version")
    corpus_collection = _collection_of(corpus_version) if corpus_version else None
    documents = _documents(api, entries, {content_collection, corpus_collection})
    run_change_sets = _change_set_ids(entries)
    heads = recorded_heads(entries)
    recording: dict[str, JsonValue] = {
        "format": RECORDING_FORMAT,
        "title": str(facts["title"]),
        "recorded": {
            "project_id": str(thread["project_id"]),
            "thread_id": thread_id,
            "user_ids": list[JsonValue](sorted(_user_ids(entries))),
            "content_collection_id": content_collection,
            "corpus_collection_id": corpus_collection,
        },
        "documents": list[JsonValue]([document for document, _key in documents]),
        "change_set_ids": list[JsonValue](run_change_sets),
        "entries": [
            {key: entry[key] for key in ("number", "at", "author", "payload")} for entry in entries
        ],
    }
    return SavedRun(
        format=SAVED_RUN_FORMAT,
        provenance=_provenance(api, entries),
        corpus_keys=tuple(key for _document, key in documents),
        change_sets=tuple(
            recorded_change_set(api, change_set_id, heads.get(change_set_id, ()))
            for change_set_id in [*after_change_sets, *run_change_sets]
        ),
        thread=recording,
    )


def _entries(api: DmwApiClient, thread_id: str) -> Iterator[dict[str, JsonValue]]:
    after = 0
    while True:
        query = {"after": str(after), "limit": str(ENTRIES_PAGE)}
        page = _object(api.json("GET", f"/threads/{thread_id}/entries", query=query))
        entries = [_object(entry) for entry in _list(page["entries"])]
        yield from entries
        if not entries:
            return
        after = int(str(entries[-1]["number"]))


def _change_set_ids(entries: Sequence[dict[str, JsonValue]]) -> tuple[str, ...]:
    found: list[str] = []
    for entry in entries:
        proposed = _proposed(_object(entry["payload"]))
        if proposed is not None and proposed["change_set_id"] not in found:
            found.append(str(proposed["change_set_id"]))
    return tuple(found)


def _proposed(payload: dict[str, JsonValue]) -> dict[str, JsonValue] | None:
    """The project change set an entry names as made: a step's output, or what a
    `propose_change_set` call in a reply turn returned (a free Thread has no step)."""
    output = payload.get("output")
    if (
        isinstance(output, dict)
        and output.get("output_kind") == "change_set"
        and output.get("collection", "project_content") == "project_content"
    ):
        return output
    result = payload.get("result_summary")
    if (
        payload.get("kind") == "tool_call"
        and payload.get("tool") == PROPOSE_CHANGE_SET
        and payload.get("outcome") == "ok"
        and isinstance(result, dict)
        and isinstance(result.get("change_set_id"), str)
    ):
        return result
    return None


def _user_ids(entries: Sequence[dict[str, JsonValue]]) -> set[str]:
    found: set[str] = set()

    def visit(value: JsonValue) -> None:
        if isinstance(value, dict):
            for key, member in value.items():
                if key in USER_FIELDS and isinstance(member, str):
                    found.add(member)
                visit(member)
        elif isinstance(value, list):
            for member in value:
                visit(member)

    for entry in entries:
        visit(entry["author"])
        visit(entry["payload"])
    return found


def _collection_of(version: JsonValue) -> str:
    return str(CollectionVersionRef.parse(str(version)).collection_id)


def _documents(
    api: DmwApiClient, entries: Sequence[dict[str, JsonValue]], collections: set[str | None]
) -> list[tuple[dict[str, JsonValue], str]]:
    """Each corpus document version the entries name, with its key and text digest."""
    candidates = sorted(
        {
            str(reference)
            for entry in entries
            for reference in version_references_in(str(entry["payload"]))
            if str(reference.item_id) not in collections
        }
    )
    documents: list[tuple[dict[str, JsonValue], str]] = []
    for reference in candidates:
        try:
            document = _object(api.json("GET", f"/content/documents/{reference}"))
        except SeedingFailedError:
            continue  # an item version of the project content, not a document
        text_sha256 = sha256_digest(str(document["text"]).encode())
        key = str(document["key"])
        documents.append(({"key": key, "version": reference, "text_sha256": text_sha256}, key))
    return documents


def recorded_heads(entries: Sequence[dict[str, JsonValue]]) -> dict[str, tuple[str, ...]]:
    """Each project change set's heads the entries name, in the order they appear."""
    heads: dict[str, list[str]] = {}
    for entry in entries:
        proposed = _proposed(_object(entry["payload"]))
        if proposed is not None and isinstance(proposed.get("head"), str):
            found = heads.setdefault(str(proposed["change_set_id"]), [])
            if proposed["head"] not in found:
                found.append(str(proposed["head"]))
    return {change_set_id: tuple(found) for change_set_id, found in heads.items()}


def recorded_change_set(
    api: DmwApiClient, change_set_id: str, heads: Sequence[str] = ()
) -> ReplayedChangeSet:
    """A change set as recorded: title, state, reasons and every changed item's exact file;
    with `heads` (earlier heads a Thread saw), its revisions up to the final head."""
    read = _object(api.json("GET", f"/content/change-sets/{change_set_id}"))
    change_set = _object(read["change_set"])
    history = [_object(event) for event in _list(change_set.get("history", []))]
    merges = [event for event in history if event.get("event") == "merge"]
    scraps = [event for event in history if event.get("event") == "scrap"]
    items = []
    for value in _list(read["items"]):
        item = _object(value)
        old, new = item.get("old"), item.get("new")
        operation: Literal["create", "replace", "remove"] = (
            "create" if old is None else "remove" if new is None else "replace"
        )
        items.append(
            ReplayedItem(
                kind=str(item["kind"]),
                item_id=str(item["item_id"]),
                operation=operation,
                file=api.item_file(str(new)).decode() if new is not None else None,
            )
        )
    return ReplayedChangeSet(
        recorded_change_set_id=change_set_id,
        title=str(change_set["title"]),
        merged=change_set.get("state") == "merged",
        merge_reason=str(merges[-1]["reason"]) if merges else None,
        items=tuple(items),
        scrapped=change_set.get("state") == "scrapped",
        scrap_reason=str(scraps[-1]["reason"]) if scraps else None,
        revisions=_revisions(api, read, heads),
        review_history=_review_history(api, change_set_id),
        library_pins=recorded_pins(
            api, str(change_set["project_id"]), str(change_set["base_commit"])
        ),
        acknowledged_conflicts=_acknowledged_conflicts(api, change_set_id)
        if change_set.get("state") == "merged"
        else (),
    )


def _acknowledged_conflicts(api: DmwApiClient, change_set_id: str) -> tuple[RecordedConflict, ...]:
    """What the merge acknowledged: the findings its review showed the curator (levels
    conflict and check) in the conflict check its acknowledgement names; none for a merge
    that acknowledged nothing. `SeedingFailedError` when the review no longer holds that
    check, or lists fewer findings than it counted: a record of a later check, or of part
    of one, would bless findings the curator never saw."""
    review = api.json("GET", review_path(change_set_id), query=WITHOUT_BLOCKS)
    merges = [
        d for d in _list(nested_value(review, "decisions")) if nested_value(d, "kind") == "merge"
    ]
    if not merges:
        message = f"The review of merged change set {change_set_id} records no merge decision."
        raise SeedingFailedError(message)
    acknowledgement = nested_value(merges[0], "acknowledgement")  # newest first
    if acknowledgement is None:
        return ()
    acknowledged = nested_value(acknowledgement, "conflict_check_id")
    counted = nested_value(acknowledgement, "open_findings", "conflict_finding_count")
    check = nested_value(review, "conflict_check")
    findings = stored_findings(review, REVIEWED_LEVELS)
    if (
        acknowledged is None
        or nested_value(check, "conflict_check_id") != acknowledged
        or nested_value(check, "counts", "conflict") != counted
        or findings is None
    ):
        message = (
            f"The review of change set {change_set_id} no longer lists all findings of the "
            f"conflict check its merge acknowledged ({acknowledged}); its record would name "
            "findings the curator did not see, so it is not exported."
        )
        raise SeedingFailedError(message)
    return tuple(
        RecordedConflict(kind=kind, term=term, used_by=used_by)
        for kind, term, used_by in sorted(findings)
    )


def _review_history(api: DmwApiClient, change_set_id: str) -> ReviewHistory | None:
    """Portable reviewer emails need an administrator; for anyone else history stays
    unknown, as in older recordings."""
    if api.signed_in_user().account_role != "administrator":
        return None
    path = f"/content/change-sets/{change_set_id}/review-history"
    return ReviewHistory.model_validate(_object(api.json("GET", path))["history"]).portable()


def _revisions(
    api: DmwApiClient, read: dict[str, JsonValue], heads: Sequence[str]
) -> tuple[ReplayedRevision, ...]:
    """The change set's heads in order, each as the items that differ from the one before;
    none if the Thread saw only the final head."""
    final = str(read["head"])
    earlier = [head for head in heads if head != final]
    if not earlier:
        return ()
    project_id = str(_object(read["change_set"])["project_id"])
    previous = _references_at(api, project_id, str(read["diff_base"]))
    revisions: list[ReplayedRevision] = []
    for head in [*earlier, final]:
        current = _references_at(api, project_id, head)
        revisions.append(ReplayedRevision(items=_changed_items(api, previous, current)))
        previous = current
    return tuple(revisions)


def _references_at(api: DmwApiClient, project_id: str, commit: str) -> dict[str, tuple[str, str]]:
    """Item ID → (kind, reference) of every item at a commit of the project content."""
    return {entry.item_id: (entry.kind, entry.reference) for entry in api.items(project_id, commit)}


def _changed_items(
    api: DmwApiClient,
    before: dict[str, tuple[str, str]],
    after: dict[str, tuple[str, str]],
) -> tuple[ReplayedItem, ...]:
    changed: list[ReplayedItem] = []
    for item_id in sorted(before.keys() | after.keys()):
        old, new = before.get(item_id), after.get(item_id)
        if old == new:
            continue
        kind = (new or old or ("", ""))[0]
        changed.append(
            ReplayedItem(
                kind=kind,
                item_id=item_id,
                operation="remove" if new is None else "create" if old is None else "replace",
                file=None if new is None else api.item_file(new[1]).decode(),
            )
        )
    return tuple(changed)


def _provenance(api: DmwApiClient, entries: Sequence[dict[str, JsonValue]]) -> SavedRunProvenance:
    agents = sorted(
        {
            f"{agent['name']} {agent['version']}, model {agent['model_id']}"
            for entry in entries
            if isinstance(agent := _object(entry["payload"]).get("agent"), dict)
        }
    )
    connector_ids = {
        str(connector)
        for entry in entries
        if (connector := _object(entry["payload"]).get("connector_id")) is not None
    }
    versions = sorted(
        str(_object(_object(connector)["device"])["connector_version"])
        for connector in _list(api.json("GET", "/connectors"))
        if _object(connector)["connector_id"] in connector_ids
    )
    return SavedRunProvenance(
        recorded_at=datetime.fromisoformat(str(entries[0]["at"])),
        model="; ".join(agents) or NO_AGENT,
        connector_version=", ".join(sorted(set(versions))) or "unknown",
    )


def _object(value: JsonValue) -> dict[str, JsonValue]:
    if not isinstance(value, dict):
        message = "The server answered with something other than a JSON object."
        raise SeedingFailedError(message)
    return value


def _list(value: JsonValue) -> list[JsonValue]:
    if not isinstance(value, list):
        message = "The server answered with something other than a JSON list."
        raise SeedingFailedError(message)
    return value
