"""The loaded corpus's version of each document a seed recorded (TR-B4-04).

A seed's files name the document versions of the corpus they were made on; a load imports
that corpus anew, and its documents get new versions. A seed's saved runs record every
document they name with its key, its version there and its text's digest
(`dmw-thread-recording/1`); a seed's document records (`dmw-seed-document-records/1`) add those
its items name that no run records. The load finds each one's loaded version by key: one
listing query per key, never a scan of the corpus. A document whose loaded text differs, or that the
corpus lacks, keeps no loaded version: offsets into its recorded text would point elsewhere.

Saved runs import their recordings with these versions (saved_run_seeding.py); the seed's
annotation sets and few-shot examples (their `source`, which example ranking and the subject's
exclusion read, vector-search.md V-7) name them in place of the recorded ones
(`with_loaded_documents`), wherever the load writes them: its history, its item layers and its
runs' change sets.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Final, Literal

from pydantic import BaseModel, ConfigDict

from dmw.content.public.process import ANNOTATION_SET_SCHEMA, ArtifactContent
from dmw.content.public.project import FewShotExampleContent, read_item_file
from dmw.kernel.digests import sha256_digest
from dmw.kernel.errors import DmwError
from dmw.seeding.change_set_history import ChangeSetHistory
from dmw.seeding.failures import SeedingFailedError

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from dmw.seeding.api_client import DmwApiClient
    from dmw.seeding.process_seed import ProcessSeed, SeedItem
    from dmw.seeding.saved_runs import ReplayedChangeSet, ReplayedItem

DOCUMENT_RECORDS_FORMAT: Final = "dmw-seed-document-records/1"


@dataclass(frozen=True, slots=True)
class RecordedDocument:
    key: str
    version: str
    """`<document id>@<blob>` in the corpus the recording was made on."""
    text_sha256: str


@dataclass(frozen=True, slots=True)
class LoadedDocuments:
    corpus_id: str
    versions: Mapping[RecordedDocument, str]
    """Each recorded document → the loaded corpus's version of its key, with the same text."""
    reasons: Mapping[RecordedDocument, str]
    """Each other recorded document → why it has none, naming its key."""

    @property
    def by_recorded_version(self) -> dict[str, str]:
        """Recorded version → loaded version, for the files that name the recorded one."""
        return {document.version: loaded for document, loaded in self.versions.items()}


def recorded_documents(run_files: Iterable[bytes]) -> tuple[RecordedDocument, ...]:
    """Each document the seed's saved run files record, once, in order. Read without validating
    the rest of a run, so a seed loaded without its saved runs maps too; a file or entry that
    holds no such record adds none."""
    found: dict[RecordedDocument, None] = {}
    for content in run_files:
        try:
            run = json.loads(content)
        except ValueError:
            continue
        thread = run.get("thread") if isinstance(run, dict) else None
        for document in documents_of(thread if isinstance(thread, dict) else {}):
            found[document] = None
    return tuple(found)


class _Record(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    key: str
    version: str
    text_sha256: str


class _DocumentRecords(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    format: Literal["dmw-seed-document-records/1"]
    description: str
    """Where the records come from."""
    source_commit: str | None = None
    """The corpus source commit whose converted texts the digests are of, when the records
    were computed from a conversion (`python -m dmw_rg.document_records`), not a recording: a
    seed keeps it equal to its corpus/source.json, so a load maps them (F158)."""
    documents: tuple[_Record, ...]


def read_document_records(content: bytes, *, shown_as: str) -> tuple[RecordedDocument, ...]:
    """A seed's records of documents its items name that no saved run records."""
    try:
        records = _DocumentRecords.model_validate_json(content)
    except ValueError as error:  # a ValidationError is a ValueError
        message = f"{shown_as} is not a {DOCUMENT_RECORDS_FORMAT} file: {error}"
        raise SeedingFailedError(message) from error
    return tuple(RecordedDocument(r.key, r.version, r.text_sha256) for r in records.documents)


def documents_of(thread: Mapping[str, object]) -> tuple[RecordedDocument, ...]:
    """The documents a recorded Thread names (`dmw-thread-recording/1`)."""
    recorded = thread.get("documents")
    return tuple(
        RecordedDocument(entry["key"], entry["version"], entry["text_sha256"])
        for entry in (recorded if isinstance(recorded, list) else [])
        if isinstance(entry, dict)
        and all(isinstance(entry.get(field), str) for field in ("key", "version", "text_sha256"))
    )


def load_documents(
    api: DmwApiClient, corpus_version: str, recorded: Iterable[RecordedDocument]
) -> LoadedDocuments:
    """The loaded version of each recorded document whose text is unchanged; the reasons of
    the others. Each key is looked up and opened once."""
    corpus_id, commit = corpus_version.split("@")
    versions: dict[RecordedDocument, str] = {}
    reasons: dict[RecordedDocument, str] = {}
    loaded_by_key: dict[str, tuple[str, str] | None] = {}
    for document in recorded:
        if document.key not in loaded_by_key:
            loaded_by_key[document.key] = _loaded(api, corpus_id, commit, document.key)
        loaded = loaded_by_key[document.key]
        if loaded is None:
            reasons[document] = f"{document.key}: missing from the imported corpus"
        elif loaded[1] == document.text_sha256:
            versions[document] = loaded[0]
        else:
            reasons[document] = f"{document.key}: recorded text differs from the imported corpus"
    return LoadedDocuments(corpus_id=corpus_id, versions=versions, reasons=reasons)


def _loaded(api: DmwApiClient, corpus_id: str, commit: str, key: str) -> tuple[str, str] | None:
    """The corpus version's document with exactly this key, and its text's digest."""
    own = _version_of_key(api, corpus_id, commit, key)
    if own is None:
        return None
    opened = api.json("GET", f"/content/documents/{own}")
    if not isinstance(opened, dict) or not isinstance(opened.get("text"), str):
        message = f"The server returned no text for corpus document {key}."
        raise SeedingFailedError(message)
    return own, sha256_digest(str(opened["text"]).encode())


def _version_of_key(api: DmwApiClient, corpus_id: str, commit: str, key: str) -> str | None:
    """The corpus version's document with exactly this key: the listing finds keys by word."""
    page = api.json(
        "GET",
        f"/corpora/{corpus_id}/versions/{commit}/documents",
        query={"query": key, "order": "key", "limit": "50"},
    )
    documents = page.get("documents") if isinstance(page, dict) else None
    exact = [
        str(document["reference"])
        for document in (documents if isinstance(documents, list) else [])
        if isinstance(document, dict) and document.get("key") == key
    ]
    return exact[0] if len(exact) == 1 else None


def loaded_seed(
    api: DmwApiClient, seed: ProcessSeed, corpus_version: str | None
) -> tuple[ProcessSeed, LoadedDocuments | None]:
    """The seed with its annotation sets and few-shot examples on the loaded corpus, and its
    recorded documents' loaded versions; the seed as it is when it loaded no corpus."""
    if corpus_version is None:
        return seed, None
    loaded = load_documents(api, corpus_version, seed.recorded_documents)
    return with_loaded_documents(seed, loaded.by_recorded_version), loaded


def with_loaded_documents(seed: ProcessSeed, versions: Mapping[str, str]) -> ProcessSeed:
    """The seed with its annotation sets and few-shot examples naming the loaded document
    versions."""
    if not versions:
        return seed
    return replace(
        seed,
        layers=tuple(
            replace(layer, items=tuple(_seed_item(item, versions) for item in layer.items))
            for layer in seed.layers
        ),
        history=tuple(_history(history, versions) for history in seed.history),
        saved_runs=tuple(
            _history(run, versions)
            if isinstance(run, ChangeSetHistory)
            else run.model_copy(update={"change_sets": _change_sets(run.change_sets, versions)})
            for run in seed.saved_runs
        ),
    )


def _history(history: ChangeSetHistory, versions: Mapping[str, str]) -> ChangeSetHistory:
    return history.model_copy(update={"change_sets": _change_sets(history.change_sets, versions)})


def _change_sets(
    change_sets: tuple[ReplayedChangeSet, ...], versions: Mapping[str, str]
) -> tuple[ReplayedChangeSet, ...]:
    return tuple(
        change_set.model_copy(
            update={
                "items": _items(change_set.items, versions),
                "revisions": tuple(
                    revision.model_copy(update={"items": _items(revision.items, versions)})
                    for revision in change_set.revisions
                ),
            }
        )
        for change_set in change_sets
    )


def _items(
    items: tuple[ReplayedItem, ...], versions: Mapping[str, str]
) -> tuple[ReplayedItem, ...]:
    return tuple(
        item.model_copy(update={"file": _named(item.file, versions)})
        if item.file is not None and _names_documents(item.file.encode())
        else item
        for item in items
    )


def _seed_item(item: SeedItem, versions: Mapping[str, str]) -> SeedItem:
    if not _names_documents(item.content):
        return item
    content = _named(item.content.decode(), versions).encode()
    return replace(item, file=read_item_file(content), content=content)


def file_with_loaded_documents(content: bytes, versions: Mapping[str, str]) -> bytes:
    """An item file as a load writes it: naming the loaded document versions if it names
    documents (as `with_loaded_documents` maps the seed's); any other file as it is, also one
    that is no item file."""
    try:
        names = _names_documents(content)
    except DmwError:
        return content
    return _named(content.decode(), versions).encode() if names and versions else content


def _names_documents(content: bytes) -> bool:
    """Whether the item names corpus documents: an annotation set, or a few-shot example."""
    stored = read_item_file(content).content
    if isinstance(stored, FewShotExampleContent):
        return stored.source is not None
    return isinstance(stored, ArtifactContent) and stored.schema_name == ANNOTATION_SET_SCHEMA


def _named(text: str, versions: Mapping[str, str]) -> str:
    """`text` with each recorded document version, also inside a segment reference, replaced
    by its loaded one: references are fixed-length, so the file keeps its layout."""
    for recorded, loaded in versions.items():
        text = text.replace(recorded, loaded)
    return text
