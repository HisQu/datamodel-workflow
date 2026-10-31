"""Content annotations into change sets (Q-43, processes.md P-7).

An annotation step whose output contract says `destination: content_change_set` makes
content annotations: what a document contains. When they are due (`content_annotations`:
at the end of the agent's turn, or at the answer of the `review_output` step that reviews
them, or when that step is skipped), the server proposes the set as an artifact
(`dmw-annotation-set/1`) in a change set of project content: author the host, origin the
entry the set was saved from (R-8), `derived_from` the content version, document and label
list versions the agent's turn read. Curators review it like any item. Extraction
annotations keep module D's handoff (K-1).

The artifact and its change set are named after the document's key, its display name.

A failure is a `problem` entry naming the origin entry, never silent (NFR-5). The proposal
is made once per origin entry: its client key (`proposal_key`) names that entry, so a retry
after a crash, or an event delivered again, returns the same change set (E-04).

A batch that groups its items' annotations (workflows.md, As built: batch runs) takes
over the proposal of its child Threads: `ProposalGrouping` says which Threads it collects,
and it builds the same artifacts with `annotation_set_edit`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, Protocol, final

from dmw.content.public.process import (
    ANNOTATION_SET_SCHEMA,
    ArtifactContent,
    ArtifactMediaType,
)
from dmw.content.public.project import CreateItem, fitted_name
from dmw.content.public.services import NO_LIBRARY_PINS
from dmw.content.public.versioning import ChangeSetOrigin
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import UserId
from dmw.kernel.refs import ThreadEntryRef, VersionRef
from dmw.threads.domain.content_annotations import due_at, goes_to_content, may_settle
from dmw.threads.domain.entries import SYSTEM_AUTHOR, ProblemConcern, ProblemPayload
from dmw.threads.domain.path_view import fold_path
from dmw.threads.domain.turn_entries import RecordedProblem, TurnFinishedPayload
from dmw.threads.services.thread_log.log import EntryDraft

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.kernel.ids import ThreadId
    from dmw.threads.domain.content_annotations import ContentAnnotations
    from dmw.threads.domain.turn_entries import AnnotationSet, TurnRequestedPayload
    from dmw.threads.events import ThreadEntryAppended
    from dmw.threads.persistence.thread_records import ThreadRecord
    from dmw.threads.services.dependencies import ServiceContext
    from dmw.threads.services.turns.runner_parts import LoadedThread

PROBLEM_KEY_PREFIX: Final = "content-annotations:"
PROPOSAL_TARGET: Final = "project-content"


def proposal_key(kind: str, owner: str) -> str:
    """A proposal's client key from its kind, the output that owns it and its target. The
    content module reserves it before the change set's branch exists (`propose_change_set`
    with `client_key`)."""
    return f"{kind}:{owner}->{PROPOSAL_TARGET}"


class ProposalGrouping(Protocol):
    """Who proposes a Thread's content annotations instead of the Thread itself."""

    async def collects(self, thread_id: ThreadId) -> bool:
        """Whether another proposer (a batch) groups this Thread's annotation sets."""
        ...


@dataclass(frozen=True, slots=True)
class AnnotationSetEdit:
    """One annotation set as the artifact a change set creates."""

    edit: CreateItem
    name: str


async def annotation_set_edit(
    content: ContentModule, request: TurnRequestedPayload, annotations: AnnotationSet
) -> AnnotationSetEdit:
    """The `dmw-annotation-set/1` artifact of one submitted set, named after its document
    and derived from the versions the turn read."""
    sources = tuple(
        dict.fromkeys(
            reference
            for reference in (
                request.versions_used.content_version,
                *(annotations.documents or (annotations.document,)),
                annotations.label_list,
                request.versions_used.subject,
            )
            if reference is not None
        )
    )
    opened = await content.corpora.open_document(VersionRef.parse(annotations.document))
    name = fitted_name(f"Annotations of {opened.document.key}")
    artifact = ArtifactContent(
        kind="artifact",
        name=name,
        description="Thread annotations anchored to the source document and label list versions.",
        media_type=ArtifactMediaType.JSON,
        schema=ANNOTATION_SET_SCHEMA,
        derived_from=sources,
        content=annotations.model_dump(mode="json", exclude={"output_kind"}),
    )
    return AnnotationSetEdit(edit=CreateItem(content=artifact), name=name)


@final
class ContentAnnotationProposals:
    __slots__ = ("_context", "_grouping")

    def __init__(self, context: ServiceContext, grouping: ProposalGrouping | None = None) -> None:
        self._context = context
        self._grouping = grouping

    async def on_entry_appended(self, event: ThreadEntryAppended) -> None:
        if event.imported_example:
            return
        entries = self._context.storage.entries
        stored = await entries.find(event.thread_id, event.number)
        payload = stored.entry().payload if stored is not None else None
        if payload is None or not may_settle(payload):
            return
        if isinstance(payload, TurnFinishedPayload):
            request = await entries.find(event.thread_id, payload.request_entry)
            if request is None or not goes_to_content(request.entry().payload):
                return
        thread = await self._context.storage.threads.find(event.thread_id)
        if thread is None:
            return
        if self._grouping is not None and await self._grouping.collects(thread.thread_id):
            return
        due: ContentAnnotations | None = None
        try:
            loaded = await self._context.runner.load(thread.thread_id)
            due = due_at(loaded.path, loaded.outline, event.number)
            if due is not None:
                await self._propose(loaded, due)
        except DmwError as error:
            await self._append_problem(
                thread, due.origin_entry if due is not None else event.number, error
            )

    async def _propose(self, loaded: LoadedThread, due: ContentAnnotations) -> None:
        """Propose as the host at the origin entry: a later hand-off neither changes the
        author nor misses the client key, which B keeps per author."""
        thread = loaded.thread
        built = await annotation_set_edit(self._context.content, due.request, due.annotations)
        origin = ThreadEntryRef(thread_id=thread.thread_id, entry_number=due.origin_entry)
        until_origin = [entry for entry in loaded.path if entry.number <= due.origin_entry]
        host = fold_path(until_origin, loaded.outline, first_own_number=thread.first_own_number)
        await self._context.content.project_change_sets.propose_change_set(
            project_id=thread.project_id,
            title=fitted_name(f"{built.name}, from step {due.request.step_key or 'reply'}"),
            edits=(built.edit,),
            actor=UserId.parse(host.host),
            origin=ChangeSetOrigin(thread_entries=(origin,)),
            client_key=proposal_key("annotation-set", str(origin)),
            admit_pins=NO_LIBRARY_PINS,
        )

    async def _append_problem(self, thread: ThreadRecord, number: int, error: DmwError) -> None:
        await self._context.log.append(
            thread,
            EntryDraft(
                author=SYSTEM_AUTHOR,
                payload=ProblemPayload(
                    kind="problem",
                    problem=RecordedProblem.of(error),
                    concerns=ProblemConcern(
                        candidate=f"content_annotations:{number}", step_key=None, thread_id=None
                    ),
                ),
                idempotency_key=f"{PROBLEM_KEY_PREFIX}{thread.thread_id}#{number}",
            ),
            expected_last=None,
        )
