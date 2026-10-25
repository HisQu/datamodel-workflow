"""Content annotations into change sets (Q-43, processes.md P-7).

An annotation step whose output contract says `destination: content_change_set` makes
content annotations: what a document contains. When its turn completes with a submitted
annotation set, the server proposes that set as an artifact (`dmw-annotation-set/1`) in a
change set of project content: author the host, origin the `step_output` entry (R-8),
`derived_from` the content version, document and label list versions it was made with.
Curators review it like any item. Extraction annotations keep module D's handoff (K-1).

The artifact and its change set are named after the document's key, its display name.

A failure is a `problem` entry naming the output, never silent (NFR-5). The proposal is
made once per output entry: the problem or the change set's origin says it happened.

A batch that groups its items' annotations (workflows.md, As built: batch runs) takes
over the proposal of its child Threads: `ProposalGrouping` says which Threads it collects,
and it builds the same artifacts with `annotation_set_edit`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, Protocol, final

from dmw.content.public.process import (
    ANNOTATION_SET_SCHEMA,
    AnnotationDestination,
    ArtifactContent,
    ArtifactMediaType,
)
from dmw.content.public.project import CreateItem, fitted_name
from dmw.content.public.versioning import ChangeSetOrigin
from dmw.kernel.errors import DmwError
from dmw.kernel.refs import ThreadEntryRef, VersionRef
from dmw.threads.domain.entries import SYSTEM_AUTHOR, ProblemConcern, ProblemPayload
from dmw.threads.domain.turn_entries import (
    AnnotationSet,
    RecordedProblem,
    StepOutputPayload,
    TurnFinishedPayload,
    TurnRequestedPayload,
)
from dmw.threads.protocol.turns import TurnOutcome
from dmw.threads.services.thread_log.log import EntryDraft

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.kernel.ids import ThreadId
    from dmw.threads.events import ThreadEntryAppended
    from dmw.threads.persistence.threads import ThreadRecord
    from dmw.threads.services.dependencies import ServiceContext

PROBLEM_KEY_PREFIX: Final = "content-annotations:"


class ProposalGrouping(Protocol):
    """Who proposes a Thread's content annotations instead of the Thread itself."""

    async def collects(self, thread_id: ThreadId) -> bool:
        """Whether another proposer (a batch) groups this Thread's annotation sets."""
        ...


def completed_output(finished: TurnFinishedPayload) -> int | None:
    """The output entry of a completed turn, if it has one."""
    if finished.outcome is not TurnOutcome.COMPLETED:
        return None
    return finished.output_entry


def content_annotation_set(
    request: object, output: object
) -> tuple[TurnRequestedPayload, AnnotationSet] | None:
    """The request and annotation set of a turn whose output goes to project content, or
    `None`: the one rule for which outputs become content annotation proposals."""
    if (
        isinstance(request, TurnRequestedPayload)
        and request.expected_output.destination is AnnotationDestination.CONTENT_CHANGE_SET
        and isinstance(output, StepOutputPayload)
        and isinstance(output.output, AnnotationSet)
    ):
        return request, output.output
    return None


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
        finished = stored.entry().payload if stored is not None else None
        number = completed_output(finished) if isinstance(finished, TurnFinishedPayload) else None
        if not isinstance(finished, TurnFinishedPayload) or number is None:
            return
        request_entry = await entries.find(event.thread_id, finished.request_entry)
        output_entry = await entries.find(event.thread_id, number)
        found = content_annotation_set(
            request_entry.entry().payload if request_entry is not None else None,
            output_entry.entry().payload if output_entry is not None else None,
        )
        if found is None:
            return
        request, annotations = found
        thread = await self._context.storage.threads.find(event.thread_id)
        if thread is None:
            return
        if self._grouping is not None and await self._grouping.collects(thread.thread_id):
            return
        try:
            await self._propose(thread, request, annotations, number)
        except DmwError as error:
            await self._append_problem(thread, number, error)

    async def _propose(
        self,
        thread: ThreadRecord,
        request: TurnRequestedPayload,
        annotations: AnnotationSet,
        output_number: int,
    ) -> None:
        built = await annotation_set_edit(self._context.content, request, annotations)
        await self._context.content.project_change_sets.propose_change_set(
            project_id=thread.project_id,
            title=fitted_name(f"{built.name}, from step {request.step_key or 'reply'}"),
            edits=(built.edit,),
            actor=thread.host,
            origin=ChangeSetOrigin(
                thread_entries=(
                    ThreadEntryRef(thread_id=thread.thread_id, entry_number=output_number),
                )
            ),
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
