"""Importing a recorded Thread as a saved example run (Thread import).

The import writes the recorded entries through the log, as the live path does: one
conditional append per entry, numbered 1 … n without a gap, each under an idempotency
key, so an import that stopped half-way goes on where it stopped, and a repeat changes
nothing. It refuses, before writing anything:

- a recording that is not a whole Thread from its start, or whose digests do not match;
- a document the caller maps to a version that is not the same key and text in the
  bound corpus, or a change set that is not this project's;
- any item, document or collection version the mapped entries name that does not
  resolve here (item versions are blob-level, so a seed that loads the same files gives
  the same versions): a version the project may reference itself (its own, or what a
  library version it pins holds), or one the recorded Workflow's reviewed definitions pin,
  resolved as its run resolved them;
- a recording that ends live or with an open turn: an example is saved, never running.

The Thread is marked as an imported example (`threads_imports`) with when and with which
agent and connector it was recorded, so nobody takes it for a live run.
"""

from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

from dmw.kernel.digests import sha256_digest
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ThreadId, TurnId
from dmw.kernel.json_forms.rfc8785 import jcs_digest
from dmw.kernel.persistence.documents import InsertOutcome
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from dmw.threads.domain.entries import (
    SettingsChangedPayload,
    ThreadStartedPayload,
)
from dmw.threads.domain.host_change_format import CarriedSettings, CarriesSettings
from dmw.threads.domain.lifecycles import ThreadState
from dmw.threads.domain.message_entries import MessagePayload
from dmw.threads.domain.path_view import fold_path
from dmw.threads.domain.recording_mapping import (
    VERSION_REFERENCE,
    RecordingRefusal,
    entries_as_recorded,
    mapped_entries,
    recorded_turn_ids,
    refusal,
    require_gap_free_start,
    require_recorded_digests,
    started_payload,
    version_references,
)
from dmw.threads.domain.recordings import ImportedExample
from dmw.threads.domain.turn_entries import (
    ChangeSetResult,
    StepOutputPayload,
    ToolCallPayload,
    TurnRequestedPayload,
)
from dmw.threads.domain.workflow_event_entries import WorkflowEventPayload
from dmw.threads.persistence.imports import stored_import
from dmw.threads.persistence.thread_records import StoredThread
from dmw.threads.services.thread_actions.earlier_imports import earlier_import, recording_imported
from dmw.threads.services.thread_log.log import EntryDraft

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping
    from datetime import datetime

    from pydantic import JsonValue

    from dmw.kernel.ids import ChangeSetId, CollectionId, ProjectId, UserId
    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.domain.recordings import RecordedThread
    from dmw.threads.domain.turn_entries import ToolCallLine
    from dmw.threads.persistence.thread_records import ThreadRecord
    from dmw.threads.services.dependencies import ServiceContext
    from dmw.threads.services.run_visibility import RunVisibility
    from dmw.threads.services.turns.runner_parts import LoadedThread

IMPORT_KEY_PREFIX: Final = "import:"
_UUID_VERSION_BITS: Final = 0x7000
_VARIANT_BITS: Final = 0x8000


@dataclass(frozen=True, slots=True, kw_only=True)
class RecordingProvenance:
    recorded_at: datetime
    model: str
    connector_version: str


@dataclass(frozen=True, slots=True, kw_only=True)
class ThreadImportRequest:
    project_id: ProjectId
    recording: RecordedThread
    provenance: RecordingProvenance
    content_version: CollectionVersionRef
    """This project's model version that stands for every model version the recording
    names (its item versions are checked one by one)."""
    corpus_version: CollectionVersionRef | None
    documents: Mapping[str, VersionRef]
    """Recorded document version → this server's version of the same key and text."""
    change_sets: Mapping[str, ChangeSetId]
    """Recorded change set → the change set that replays it in this project."""
    actor: UserId
    call_line: Callable[[str, dict[str, JsonValue], dict[str, JsonValue]], ToolCallLine | None]
    """A tool's line for a call, from its tool, arguments and result summary: recordings
    made before tools had lines get them, as a live call would."""


@final
class ThreadImports:
    __slots__ = ("_context", "_visibility")

    def __init__(self, context: ServiceContext, visibility: RunVisibility) -> None:
        self._context = context
        self._visibility = visibility

    async def import_recording(self, request: ThreadImportRequest) -> LoadedThread:
        """Import the recording; an earlier whole import of it is returned as it is, a
        partial one is completed by who began it, each only while they read its Run
        (`earlier_import`)."""
        recording = request.recording
        require_gap_free_start(recording)
        require_recorded_digests(entries_as_recorded(recording))
        example = ImportedExample(
            recorded_at=request.provenance.recorded_at,
            model=request.provenance.model,
            connector_version=request.provenance.connector_version,
            recording_sha256=jcs_digest(recording.model_dump(mode="json")),
        )
        earlier = await earlier_import(
            self._context.storage,
            self._visibility,
            request.actor,
            request.project_id,
            example.recording_sha256,
        )
        if earlier is not None and earlier.last_entry_number == len(recording.entries):
            # Imported whole before: the same Thread, as it was mapped then.
            try:
                return await self._context.runner.load(earlier.thread_id)
            except DmwError as error:
                if await self._context.storage.threads.find(earlier.thread_id) is not None:
                    raise
                raise recording_imported() from error  # removed since
        thread_id = earlier.thread_id if earlier is not None else ThreadId.generate()
        replacements = await self._replacements(request, thread_id)
        entries = tuple(
            _with_call_line(entry, request.call_line)
            for entry in mapped_entries(recording, str(thread_id), replacements)
        )
        await self._require_resolvable(request, entries)
        await self._require_importable(request, entries)
        record = (
            await self._insert(request, thread_id, example, entries)
            if earlier is None
            else await self._context.storage.threads.find(thread_id)
        )
        if record is None:  # that Run was removed while the recording was checked
            raise recording_imported()
        for entry in entries:
            await self._context.log.append(record, _draft(entry), expected_last=entry.number - 1)
        await self._context.runner.refresh(thread_id)
        return await self._context.runner.load(thread_id)

    async def _replacements(
        self, request: ThreadImportRequest, thread_id: ThreadId
    ) -> dict[str, str]:
        recorded = request.recording.recorded
        content = await self._context.content.project_content.project_content(request.project_id)
        if request.content_version.collection_id != content.collection_id:
            raise refusal(RecordingRefusal.CONTENT_VERSION_OF_ANOTHER_PROJECT)
        await self._context.content.collection_versions.resolve_version(
            content.collection_id, request.content_version.commit
        )
        replacements = {
            recorded.project_id: str(request.project_id),
            recorded.thread_id: str(thread_id),
            recorded.content_collection_id: str(content.collection_id),
            **{user_id: str(request.actor) for user_id in recorded.user_ids},
            **{
                turn_id: str(_derived_id(thread_id, turn_id))
                for turn_id in recorded_turn_ids(request.recording)
            },
        }
        replacements |= await self._change_set_replacements(request, content.collection_id)
        for commit in _commits_of(request.recording, recorded.content_collection_id):
            replacements.setdefault(commit, str(request.content_version.commit))
        if recorded.corpus_collection_id is not None:
            corpus_version = await self._bound_corpus(request)
            replacements[recorded.corpus_collection_id] = str(corpus_version.collection_id)
            for commit in _commits_of(request.recording, recorded.corpus_collection_id):
                replacements[commit] = str(corpus_version.commit)
            replacements |= await self._document_replacements(request, corpus_version)
        return replacements

    async def _bound_corpus(self, request: ThreadImportRequest) -> CollectionVersionRef:
        corpus_version = request.corpus_version
        if corpus_version is None:
            raise refusal(RecordingRefusal.CORPUS_VERSION_MISSING)
        corpus = await self._context.content.corpora.corpus(corpus_version.collection_id)
        if corpus.project_id != request.project_id:
            raise refusal(RecordingRefusal.CORPUS_OF_ANOTHER_PROJECT)
        await self._context.content.collection_versions.resolve_version(
            corpus_version.collection_id, corpus_version.commit
        )
        return corpus_version

    async def _document_replacements(
        self, request: ThreadImportRequest, corpus_version: CollectionVersionRef
    ) -> dict[str, str]:
        corpora = self._context.content.corpora
        replacements: dict[str, str] = {}
        for document in request.recording.documents:
            own = request.documents.get(document.version)
            if own is None:
                raise refusal(RecordingRefusal.DOCUMENT_NOT_MAPPED, document.key)
            in_corpus = await corpora.open_document_in_version(corpus_version, own.item_id)
            text_sha256 = sha256_digest(in_corpus.document.text.encode())
            if (
                in_corpus.reference != own
                or in_corpus.document.key != document.key
                or text_sha256 != document.text_sha256
            ):
                raise refusal(RecordingRefusal.DOCUMENT_DIFFERS, document.key)
            recorded = VersionRef.parse(document.version)
            replacements[str(recorded.item_id)] = str(own.item_id)
            replacements[str(recorded.version)] = str(own.version)
        return replacements

    async def _change_set_replacements(
        self, request: ThreadImportRequest, content_collection_id: CollectionId
    ) -> dict[str, str]:
        content = self._context.content
        recorded_heads = _recorded_change_set_heads(request.recording)
        replacements: dict[str, str] = {}
        for recorded_id in request.recording.change_set_ids:
            own_id = request.change_sets.get(recorded_id)
            if own_id is None:
                raise refusal(RecordingRefusal.CHANGE_SET_NOT_MAPPED, recorded_id)
            record = await content.change_sets.change_set(own_id)
            if record.collection_id != content_collection_id:
                raise refusal(RecordingRefusal.CHANGE_SET_OF_ANOTHER_PROJECT, recorded_id)
            replacements[recorded_id] = str(own_id)
            recorded_head = recorded_heads.get(recorded_id)
            if recorded_head is not None:
                collection = await content.project_content.project_content(request.project_id)
                head = await content.project_change_sets.displayed_head(record, collection)
                replacements[recorded_head] = str(head)
        return replacements

    async def _require_importable(
        self, request: ThreadImportRequest, entries: tuple[ThreadEntry, ...]
    ) -> None:
        started = started_payload(entries)
        if started.project_id != str(request.project_id):
            raise refusal(RecordingRefusal.STARTED_IN_ANOTHER_PROJECT)
        own_change_sets = {str(change_set_id) for change_set_id in request.change_sets.values()}
        for entry in entries:
            payload = entry.payload
            if (
                isinstance(payload, StepOutputPayload)
                and isinstance(payload.output, ChangeSetResult)
                and payload.output.collection == "project_content"
                and payload.output.change_set_id not in own_change_sets
            ):
                raise refusal(RecordingRefusal.CHANGE_SET_NOT_MAPPED, str(entry.number))
        outline = await self._context.outlines.path_outline(entries)
        view = fold_path(entries, outline, first_own_number=1)
        if view.state is ThreadState.LIVE or view.open_turn is not None:
            raise refusal(RecordingRefusal.NOT_SAVED)

    async def _require_resolvable(
        self, request: ThreadImportRequest, entries: tuple[ThreadEntry, ...]
    ) -> None:
        content = self._context.content
        collections = {request.content_version.collection_id}
        if request.corpus_version is not None:
            collections.add(request.corpus_version.collection_id)
        run_versions = await self._run_versions(request, entries)
        named = _caller_named(entries)
        unresolved: list[JsonValue] = []
        for text in sorted(version_references(entries)):
            identifier, version = text.split("@")
            try:
                if any(str(collection) == identifier for collection in collections):
                    reference = CollectionVersionRef.parse(text)
                    await content.collection_versions.resolve_version(
                        reference.collection_id, reference.commit
                    )
                elif not await self._resolves(
                    request.project_id, frozenset() if text in named else run_versions, text
                ):
                    unresolved.append(text)
            except DmwError as error:
                if error.code is not ErrorCode.RESOURCE_NOT_FOUND:
                    raise
                unresolved.append(f"{identifier}@{version}")
        if unresolved:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "The recording names versions this project does not have; load the seed it "
                "was recorded on, and the change sets it names, first.",
                details={
                    "field": "recording",
                    "rule": "versions resolve",
                    "unresolved": unresolved,
                },
            )

    async def _resolves(
        self, project_id: ProjectId, run_versions: frozenset[VersionRef], text: str
    ) -> bool:
        """A version the recorded Workflow's definitions pin, or one the project may
        reference itself. A caller-named version gets no `run_versions`: it passes the
        reference scope even when a definition also pins it."""
        reference = VersionRef.parse(text)
        return reference in run_versions or await self._resolves_as_item(project_id, reference)

    async def _run_versions(
        self, request: ThreadImportRequest, entries: tuple[ThreadEntry, ...]
    ) -> frozenset[VersionRef]:
        """What the recorded Workflow's reviewed definitions pin, resolved as its run did at
        the bound content version (PG-5). The Workflow itself is named by the caller, so it
        passes the reference scope like every other reference."""
        named = started_payload(entries).workflow
        if named is None:
            return frozenset()
        workflow = VersionRef.parse(named)
        try:
            if not await self._resolves_as_item(request.project_id, workflow):
                return frozenset()
            return await self._context.content.process_items.run_versions(
                workflow, request.content_version
            )
        except DmwError as error:
            # Refused below as an unresolved version, like any other.
            if error.code not in {ErrorCode.RESOURCE_NOT_FOUND, ErrorCode.DEFINITION_INVALID}:
                raise
            return frozenset()

    async def _resolves_as_item(self, project_id: ProjectId, reference: VersionRef) -> bool:
        """An item version of the project's content or of a library version it pins (PG-5,
        JD-2), or a document version of its corpora."""
        content = self._context.content
        try:
            await content.project_content.collection_of_item(reference.item_id)
        except DmwError as error:
            if error.code is not ErrorCode.RESOURCE_NOT_FOUND:
                raise
            corpus = await content.corpora.corpus_of_item(reference.item_id)
            await content.corpora.open_document(reference)
            return corpus.project_id == project_id
        await content.project_content.open_item(reference)
        return await content.project_libraries.may_reference(project_id, reference)

    async def _insert(
        self,
        request: ThreadImportRequest,
        thread_id: ThreadId,
        example: ImportedExample,
        entries: tuple[ThreadEntry, ...],
    ) -> ThreadRecord:
        """The import record first: of two imports of one recording at once, one wins."""
        storage = self._context.storage
        now = self._context.now()
        marked = await storage.imports.insert(
            stored_import(
                thread_id,
                project_id=request.project_id,
                imported_by=request.actor,
                imported_at=now,
                example=example,
            )
        )
        if marked is InsertOutcome.DUPLICATE_KEY:
            raise recording_imported()
        started = started_payload(entries)
        await storage.threads.insert(
            StoredThread(
                thread_id=thread_id.value,
                project_id=request.project_id.value,
                title=started.title,
                parent=None,
                parent_thread_id=None,
                first_own_number=1,
                created_at=entries[0].at,
                created_by=request.actor.value,
                creation_key=f"{IMPORT_KEY_PREFIX}{example.recording_sha256}",
                projected_through=0,
                state=ThreadState.SAVED,
                host=request.actor.value,
                attached_connector=None,
                workflow=started.workflow,
                open_turn_id=None,
                open_human_step_entry=None,
                last_turn_failed=False,
                workflow_step_failed=False,
                last_entry_number=0,
                last_entry_at=entries[0].at,
            )
        )
        record = await storage.threads.find(thread_id)
        if record is None:
            raise DmwError(ErrorCode.INTERNAL_ERROR, "An imported Thread's record vanished.")
        return record


def _with_call_line(
    entry: ThreadEntry,
    call_line: Callable[[str, dict[str, JsonValue], dict[str, JsonValue]], ToolCallLine | None],
) -> ThreadEntry:
    """A successful tool call recorded without a line gets its tool's line. The recording's
    digest is taken before, so importing it again stays the same import."""
    payload = entry.payload
    if not isinstance(payload, ToolCallPayload) or payload.summary is not None:
        return entry
    if payload.outcome != "ok":  # a failure shows its problem, not a line
        return entry
    line = call_line(payload.tool, payload.arguments, payload.result_summary)
    if line is None:
        return entry
    return entry.model_copy(update={"payload": payload.model_copy(update={"summary": line})})


def _draft(entry: ThreadEntry) -> EntryDraft:
    payload = entry.payload
    turn_id = getattr(payload, "turn_id", None)
    search_text = (
        payload.title
        if isinstance(payload, ThreadStartedPayload)
        else payload.text
        if isinstance(payload, MessagePayload)
        else None
    )
    return EntryDraft(
        author=entry.author,
        payload=payload,
        idempotency_key=f"{IMPORT_KEY_PREFIX}{entry.number}",
        search_text=search_text,
        turn_id=TurnId.parse(turn_id) if isinstance(turn_id, str) else None,
        recorded_at=entry.at,
    )


def _derived_id(thread_id: ThreadId, recorded: str) -> uuid.UUID:
    """A version 7 UUID that depends only on the Thread and the recorded ID, so an import
    that goes on writes the same entries it began with."""
    digest = hashlib.sha256(f"{thread_id}/{recorded}".encode()).digest()
    value = int.from_bytes(digest[:16])
    value = (value & ~(0xF000 << 64)) | (_UUID_VERSION_BITS << 64)
    value = (value & ~(0xC000 << 48)) | (_VARIANT_BITS << 48)
    return uuid.UUID(int=value)


def _commits_of(recording: RecordedThread, collection_id: str) -> frozenset[str]:
    """The commits of one collection the recorded entries name, as `<collection>@<commit>`."""
    found: set[str] = set()
    for entry in recording.entries:
        for match in VERSION_REFERENCE.finditer(str(entry.payload)):
            if match.group("id") == collection_id:
                found.add(match.group("version"))
    return frozenset(found)


def _recorded_change_set_heads(recording: RecordedThread) -> dict[str, str]:
    """Recorded change set → the head its last step output names."""
    heads: dict[str, str] = {}
    for entry in recording.entries:
        output = entry.payload.get("output")
        if isinstance(output, dict) and output.get("output_kind") == "change_set":
            heads[str(output["change_set_id"])] = str(output["head"])
    return heads


def _caller_named(entries: tuple[ThreadEntry, ...]) -> frozenset[str]:
    """The versions a participant named, each where a live Thread checks it (M-3): the
    Workflow and agent instructions it starts with, agent instructions a settings change
    names, a Workflow attached later, and each ad hoc step (a step turn without a step key)."""
    named: set[str | None] = set()
    for entry in entries:
        match entry.payload:
            case ThreadStartedPayload(workflow=workflow, settings=settings):
                named.update((workflow, settings.agent_instructions))
            case SettingsChangedPayload(settings=settings):
                named.add(settings.agent_instructions)
            case CarriesSettings(settings=CarriedSettings(settings=settings)):
                named.add(settings.agent_instructions)
            case WorkflowEventPayload(workflow=workflow):
                named.add(workflow)
            case TurnRequestedPayload(step_key=None, step=step):
                named.add(step)
            case _:
                pass
    return frozenset(text for text in named if text is not None)
