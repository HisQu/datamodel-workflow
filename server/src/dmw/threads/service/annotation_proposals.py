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
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, final

from dmw.content import (
    AnnotationDestination,
    ArtifactContent,
    ArtifactMediaType,
    ChangeSetOrigin,
    CreateItem,
    fitted_name,
)
from dmw.kernel.errors import DmwError
from dmw.kernel.refs import ThreadEntryRef, VersionRef
from dmw.threads.connector_hub.protocol.turns import TurnOutcome
from dmw.threads.domain.entries import SYSTEM_AUTHOR, ProblemConcern, ProblemPayload
from dmw.threads.domain.turn_entries import (
    AnnotationSet,
    RecordedProblem,
    StepOutputPayload,
    TurnFinishedPayload,
    TurnRequestedPayload,
)
from dmw.threads.service.log import EntryDraft
from dmw.threads.service.tool_proposals import ANNOTATION_SET_SCHEMA

if TYPE_CHECKING:
    from dmw.threads.events import ThreadEntryAppended
    from dmw.threads.persistence.threads import ThreadRecord
    from dmw.threads.service.context import ServiceContext

PROBLEM_KEY_PREFIX: Final = "content-annotations:"


@final
class ContentAnnotationProposals:
    __slots__ = ("_context",)

    def __init__(self, context: ServiceContext) -> None:
        self._context = context

    async def on_entry_appended(self, event: ThreadEntryAppended) -> None:
        if event.imported_example:
            return
        entries = self._context.storage.entries
        stored = await entries.find(event.thread_id, event.number)
        finished = stored.entry().payload if stored is not None else None
        if (
            not isinstance(finished, TurnFinishedPayload)
            or finished.outcome is not TurnOutcome.COMPLETED
            or finished.output_entry is None
        ):
            return
        request_entry = await entries.find(event.thread_id, finished.request_entry)
        request = request_entry.entry().payload if request_entry is not None else None
        if (
            not isinstance(request, TurnRequestedPayload)
            or request.expected_output.destination is not AnnotationDestination.CONTENT_CHANGE_SET
        ):
            return
        output_entry = await entries.find(event.thread_id, finished.output_entry)
        output = output_entry.entry().payload if output_entry is not None else None
        if not isinstance(output, StepOutputPayload) or not isinstance(
            output.output, AnnotationSet
        ):
            return
        thread = await self._context.storage.threads.find(event.thread_id)
        if thread is None:
            return
        try:
            await self._propose(thread, request, output.output, finished.output_entry)
        except DmwError as error:
            await self._append_problem(thread, finished.output_entry, error)

    async def _propose(
        self,
        thread: ThreadRecord,
        request: TurnRequestedPayload,
        annotations: AnnotationSet,
        output_number: int,
    ) -> None:
        sources = tuple(
            dict.fromkeys(
                reference
                for reference in (
                    request.versions_used.content_version,
                    annotations.document,
                    annotations.label_list,
                    request.versions_used.subject,
                )
                if reference is not None
            )
        )
        opened = await self._context.content.corpora.open_document(
            VersionRef.parse(annotations.document)
        )
        name = fitted_name(f"Annotations of {opened.document.key}")
        artifact = ArtifactContent(
            kind="artifact",
            name=name,
            media_type=ArtifactMediaType.JSON,
            schema=ANNOTATION_SET_SCHEMA,
            derived_from=sources,
            content=annotations.model_dump(mode="json", exclude={"output_kind"}),
        )
        await self._context.content.project_change_sets.propose_change_set(
            project_id=thread.project_id,
            title=fitted_name(f"{name}, from step {request.step_key or 'reply'}"),
            edits=(CreateItem(content=artifact),),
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
