"""What Threads give module D and ask of it, built once: outputs that are data are recorded
(K-2), each result is decided in its acceptance step (ADR-0026 slice 3a), and a document's
presentation runs on request (PC-2)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.threads.events import ThreadEntryAppended
from dmw.threads.knowledge_recording.acceptance_threads import AcceptanceThreads
from dmw.threads.knowledge_recording.bulk_acceptances import BulkAcceptances
from dmw.threads.knowledge_recording.service import KnowledgeHandoff
from dmw.threads.services.thread_actions.document_presentations import DocumentPresentations
from dmw.threads.services.thread_actions.result_acceptances import ResultAcceptances

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.kernel.events import EventBus
    from dmw.threads.knowledge_recording.service import KnowledgeDataIntake
    from dmw.threads.ports import ResultCuration
    from dmw.threads.services.dependencies import ServiceContext
    from dmw.threads.services.thread_actions.thread_starts import ThreadStarts
    from dmw.threads.services.thread_reads.reads import ThreadReads


@dataclass(frozen=True, slots=True)
class KnowledgeRecording:
    handoff: KnowledgeHandoff
    acceptances: ResultAcceptances
    """The answers of acceptance steps, for the Thread's conversation."""
    acceptance_threads: AcceptanceThreads
    bulk_acceptances: BulkAcceptances
    """Which results waiting at their acceptance steps may be decided together (#100)."""
    presentations: DocumentPresentations
    """A project's presentation of a document, started on request (PC-2)."""


def build_knowledge_recording(  # noqa: PLR0913 - the parts, by keyword
    *,
    context: ServiceContext,
    content: ContentModule,
    reads: ThreadReads,
    knowledge: KnowledgeDataIntake,
    curation: ResultCuration | None,
    starts: ThreadStarts,
    events: EventBus,
) -> KnowledgeRecording:
    handoff = KnowledgeHandoff(context, reads, knowledge)
    events.subscribe(ThreadEntryAppended, handoff.on_entry_appended)
    acceptances = ResultAcceptances(context, knowledge, curation)
    events.subscribe(ThreadEntryAppended, acceptances.on_entry_appended)
    return KnowledgeRecording(
        handoff=handoff,
        acceptances=acceptances,
        acceptance_threads=AcceptanceThreads(
            content=content,
            knowledge=knowledge,
            acceptances=acceptances,
            starts=starts,
        ),
        bulk_acceptances=BulkAcceptances(context, knowledge, acceptances),
        presentations=DocumentPresentations(content=content, starts=starts),
    )
