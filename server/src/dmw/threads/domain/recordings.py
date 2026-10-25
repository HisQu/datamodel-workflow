"""A recorded Thread, as a saved example run carries it (threads.md T-1; Thread import).

A recording is a Thread's log as one server wrote it: the entries, plus the IDs that are
local to that server (project, users, Thread, collections, documents), so another server
can map them to its own. Item versions are blob-level (`<item id>@<blob>`): a seed that
loads the same item files gives the same versions, so they are kept and must resolve.

The recording's entries stay raw JSON until they are mapped: only then are they the
importing server's entries, checked as `ThreadEntry` like every entry the live path writes.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Final, Literal

from pydantic import Field, JsonValue, StringConstraints

from dmw.kernel.json_forms import JcsDigest
from dmw.threads.domain.values import (
    EntryNumber,
    ProjectIdText,
    ThreadIdText,
    ThreadsModel,
    Title,
    UserIdText,
    VersionRefText,
)

RECORDING_FORMAT: Final = "dmw-thread-recording/1"
MAXIMUM_RECORDED_ENTRIES: Final = 5000
MAXIMUM_RECORDED_DOCUMENTS: Final = 100
Sha256Text = Annotated[str, StringConstraints(pattern=r"^sha256:[0-9a-f]{64}$")]
CollectionIdText = Annotated[
    str,
    StringConstraints(pattern=r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"),
]
ShortText = Annotated[str, StringConstraints(min_length=1, max_length=200)]


class ImportedExample(ThreadsModel):
    """What marks an imported Thread, so nobody takes it for a live run: when and with
    what it was recorded, and which recording it is."""

    recorded_at: datetime
    model: ShortText
    """The agent and model that ran its turns, as the recording's turns report them."""
    connector_version: ShortText
    recording_sha256: JcsDigest
    """Of the recorded Thread (RFC 8785 form): the same recording imports once per user."""


class RecordedDocument(ThreadsModel):
    """A corpus document the recording names; the importing server finds its own version
    by key and proves it is the same text."""

    key: Annotated[str, StringConstraints(min_length=1, max_length=500)]
    version: VersionRefText
    """The version on the recording server."""
    text_sha256: Sha256Text
    """Of the document's UTF-8 text."""


class RecordedIdentifiers(ThreadsModel):
    """The recording server's own IDs that its entries hold."""

    project_id: ProjectIdText
    thread_id: ThreadIdText
    user_ids: tuple[UserIdText, ...] = Field(min_length=1, max_length=50)
    """Every user the entries name; the import names the importing user instead."""
    content_collection_id: CollectionIdText
    corpus_collection_id: CollectionIdText | None


class RecordedEntry(ThreadsModel):
    number: EntryNumber
    at: datetime
    author: dict[str, JsonValue]
    payload: dict[str, JsonValue]


class RecordedThread(ThreadsModel):
    """One Thread's log as recorded; what the import endpoint receives."""

    format: Literal["dmw-thread-recording/1"]
    title: Title
    recorded: RecordedIdentifiers
    documents: tuple[RecordedDocument, ...] = Field(max_length=MAXIMUM_RECORDED_DOCUMENTS)
    change_set_ids: tuple[CollectionIdText, ...] = Field(max_length=MAXIMUM_RECORDED_DOCUMENTS)
    """The project content change sets the entries name, made during the recorded run."""
    entries: tuple[RecordedEntry, ...] = Field(min_length=1, max_length=MAXIMUM_RECORDED_ENTRIES)
