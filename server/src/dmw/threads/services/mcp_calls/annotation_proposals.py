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
and it builds the same artifacts with `annotation_set_edit` (`tool_turns/annotation_set_edits.py`,
the one conversion).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, Protocol, final

from dmw.content.public.project import fitted_name
from dmw.content.public.services import NO_LIBRARY_PINS
from dmw.content.public.versioning import ChangeSetOrigin
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import UserId
from dmw.kernel.refs import ThreadEntryRef
from dmw.threads.domain.content_annotations import due_at, goes_to_content, may_settle
from dmw.threads.domain.entries import SYSTEM_AUTHOR, ProblemConcern, ProblemPayload
from dmw.threads.domain.path_view import fold_path
from dmw.threads.domain.turn_entries import RecordedProblem, TurnFinishedPayload
from dmw.threads.services.thread_log.log import EntryDraft
from dmw.threads.services.tool_turns.annotation_set_edits import annotation_set_edit

if TYPE_CHECKING:
    from dmw.kernel.ids import ThreadId
    from dmw.threads.domain.content_annotations import ContentAnnotations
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
        built = await annotation_set_edit(
            self._context.content,
            due.annotations,
            content_version=due.request.versions_used.content_version,
            subject=due.request.versions_used.subject,
        )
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
