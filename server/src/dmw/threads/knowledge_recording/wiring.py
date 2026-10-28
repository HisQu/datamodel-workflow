"""What Threads give module D and ask of it, built once: outputs that are data are recorded
(K-2), each result is decided in its acceptance step (ADR-0026 slice 3a), and an accepted
result's document is presented again with it (F84 D-07)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.threads.events import ThreadEntryAppended
from dmw.threads.knowledge_recording.acceptance_threads import AcceptanceThreads
from dmw.threads.knowledge_recording.service import KnowledgeHandoff
from dmw.threads.services.thread_actions.document_presentations import DocumentPresentations
from dmw.threads.services.thread_actions.result_acceptances import ResultAcceptances

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.kernel.events import EventBus
    from dmw.threads.knowledge_recording.service import KnowledgeDataIntake
    from dmw.threads.ports import ResultCuration
    from dmw.threads.services.dependencies import ServiceContext
    from dmw.threads.services.thread_actions.thread_control import Hosting
    from dmw.threads.services.thread_actions.thread_starts import ThreadStarts
    from dmw.threads.services.thread_reads.reads import ThreadReads
    from dmw.threads.services.turns.presence import ConnectorPresence


@dataclass(frozen=True, slots=True)
class KnowledgeRecording:
    handoff: KnowledgeHandoff
    acceptances: ResultAcceptances
    """The answers of acceptance steps, for the Thread's conversation."""
    acceptance_threads: AcceptanceThreads
    presentations: DocumentPresentations
    """A project's presentation of a document, started from Documents or by an acceptance."""


def build_knowledge_recording(  # noqa: PLR0913 - the parts, by keyword
    *,
    context: ServiceContext,
    content: ContentModule,
    reads: ThreadReads,
    knowledge: KnowledgeDataIntake,
    curation: ResultCuration | None,
    starts: ThreadStarts,
    hosting: Hosting,
    presence: ConnectorPresence,
    events: EventBus,
) -> KnowledgeRecording:
    handoff = KnowledgeHandoff(context, reads, knowledge)
    events.subscribe(ThreadEntryAppended, handoff.on_entry_appended)
    acceptances = ResultAcceptances(context, knowledge, curation)
    events.subscribe(ThreadEntryAppended, acceptances.on_entry_appended)
    presentations = DocumentPresentations(
        context=context,
        content=content,
        knowledge=knowledge,
        starts=starts,
        hosting=hosting,
        presence=presence,
    )
    events.subscribe(ThreadEntryAppended, presentations.on_entry_appended)
    return KnowledgeRecording(
        handoff=handoff,
        acceptances=acceptances,
        acceptance_threads=AcceptanceThreads(
            content=content,
            knowledge=knowledge,
            acceptances=acceptances,
            starts=starts,
        ),
        presentations=presentations,
    )
