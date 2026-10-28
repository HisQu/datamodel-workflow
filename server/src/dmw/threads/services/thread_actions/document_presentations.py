"""A project's presentation of one document (F84 K-07, D-07, D-15; built provisionally,
awaiting acceptance of the slice): a run of the Workflow whose `purpose` is
`present_documents`, its libraries' included, about one document version, bound to the
project's hosted source that holds what the Workflow reads.

Documents starts one ("Render…"; the web app then runs it on the person's own connector, as any
start), and so does a curator's acceptance of instance data, once for each document the result
names, so each document's page shows what was accepted. Those runs are the curator's and run on
their connector that is online; with none online, the run waits for them like any saved Thread.
A project without such a Workflow has no presentation, and an acceptance starts nothing.

An acceptance's runs are due from the moment module D accepts: `ResultAcceptances` notes them
in `threads_presentations_due` before the answer is appended (BA15C-02, the outbox of
`ReviewOutcomes`). The appended answer is the fast path; startup and every maintenance round
deliver what is still due, whether its Thread is open or closed. A record goes once a run of each
document the result names exists; runs are keyed by result and document, so delivering again
starts nothing twice. Each document is delivered on its own. Whether a document's run exists
is `ThreadStarts`' answer (`resume`): a complete run as it was started, one cut off before its
first entry completed as it was meant (BA15D-01); a record goes only once each run loads. A
run still saved is attached.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Final, final

from dmw.content.public.process import WorkflowPurpose, source_version_selectors
from dmw.content.public.versioning import CollectionKind
from dmw.data import CurationState, ResultKey
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, ThreadId, UserId
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from dmw.kernel.structured_logging import log_fields
from dmw.threads.domain.entries import (
    EntryKind,
    HumanInputPayload,
    HumanStepRequestedPayload,
    UserAuthor,
)
from dmw.threads.domain.lifecycles import ThreadState
from dmw.threads.domain.settings import ThreadBindings
from dmw.threads.services.thread_actions.result_acceptances import (
    DECIDE_RESULTS_RESPONSE,
    decided_result,
)

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.public.services import WorkflowListingEntry
    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.events import ThreadEntryAppended
    from dmw.threads.persistence.presentations_due import PresentationDue
    from dmw.threads.ports import ResultDecisions
    from dmw.threads.services.dependencies import ServiceContext
    from dmw.threads.services.thread_actions.thread_control import Hosting
    from dmw.threads.services.thread_actions.thread_starts import ThreadStarts
    from dmw.threads.services.turns.presence import ConnectorPresence
    from dmw.threads.services.turns.runner_parts import LoadedThread

_logger: Final = logging.getLogger(__name__)
DUE_PAGE: Final = 50
"""Due records read at once by a round."""
MAIN_REFERENCE: Final = "refs/heads/main"
ACCEPT: Final = "accept"

type Presentation = tuple[CollectionVersionRef, WorkflowListingEntry]
"""The latest model version and its Workflow that presents documents."""


@final
class DocumentPresentations:
    __slots__ = ("_content", "_context", "_hosting", "_knowledge", "_presence", "_starts")

    def __init__(  # noqa: PLR0913 - the parts, by keyword
        self,
        *,
        context: ServiceContext,
        content: ContentModule,
        knowledge: ResultDecisions,
        starts: ThreadStarts,
        hosting: Hosting,
        presence: ConnectorPresence,
    ) -> None:
        self._context = context
        self._hosting = hosting
        self._presence = presence
        self._content = content
        self._knowledge = knowledge
        self._starts = starts

    async def start(
        self,
        project_id: ProjectId,
        *,
        corpus_version: str | None,
        subject: str,
        actor: UserId,
        client_key: str,
    ) -> ThreadId:
        """A run of the project's presentation Workflow at its latest model version about
        `subject`, a document version of `corpus_version`, or of its corpus's latest version,
        which must still hold it; the same key returns the same Thread."""
        if corpus_version is None:
            latest = await self._content.corpora.latest_document_version(
                VersionRef.parse(subject).item_id
            )
            if str(latest.reference) != subject:
                raise DmwError(
                    ErrorCode.ILLEGAL_STATE_TRANSITION,
                    "The corpus holds a newer version of this document; present that one.",
                    details={"subject": subject, "latest": str(latest.reference)},
                )
            corpus_version = str(latest.corpus_version)
        presentation = await self._presentation(project_id)
        if presentation is None:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "The project's processes have no Workflow that presents its documents.",
                details={"resource_kind": "workflow", "purpose": WorkflowPurpose.PRESENT_DOCUMENTS},
            )
        return await self._run(
            project_id, presentation, corpus_version, subject, actor=actor, client_key=client_key
        )

    async def on_entry_appended(self, event: ThreadEntryAppended) -> None:
        """The fast path: a curator's acceptance of instance data starts the presentation of
        each document the result names, rendered with what was accepted. Nothing is started
        for a reject, an annotation result or a project without a presentation; the
        acceptance stands whatever happens here."""
        if event.imported_example:
            return
        stored = await self._context.storage.entries.find(event.thread_id, event.number)
        entry = stored.entry() if stored is not None else None
        if entry is None or not _accepts(entry):
            return
        loaded = await self._context.runner.load(event.thread_id)
        request = _request_answered(loaded, entry)
        if request is None:
            return
        try:
            source = decided_result(loaded, request)
        except DmwError:
            return
        due = await self._context.storage.presentations_due.find(str(source))
        if due is not None:
            await self._deliver(due)

    async def sweep(self) -> None:
        """At startup and each maintenance round: every presentation still due, oldest first;
        one that stays due does not hold up the others."""
        due_records = self._context.storage.presentations_due
        after: PresentationDue | None = None
        while page := await due_records.page(after, DUE_PAGE):
            for due in page:
                await self._deliver(due)
            after = page[-1]

    async def _deliver(self, due: PresentationDue) -> None:
        """The runs one accepted result is due; its record goes once they all exist."""
        try:
            if await self._present_accepted(ResultKey.parse(due.result), due.curator):
                await self._context.storage.presentations_due.delivered(due.result)
        except DmwError as error:
            _not_started(due.result, error)

    async def _present_accepted(self, source: ResultKey, actor: UserId) -> bool:
        """The presentation of each document an accepted instance-data result names, in the
        corpus version its own Thread bound, on the curator's online connector; whether every
        run is there."""
        record = await self._knowledge.view(source)
        facts = record.facts
        if record.state is not CurationState.ACCEPTED or facts.instance_data is None:
            return True
        made_in = await self._context.runner.load(ThreadId.parse(facts.thread_id))
        corpus_version = made_in.view.bindings.corpus_version
        project_id = ProjectId.parse(facts.project_id)
        presentation = await self._presentation(project_id)
        if corpus_version is None or presentation is None:
            return True
        delivered = True
        for document in facts.documents or (facts.document,):
            key = f"present-{facts.key}-{document}"
            try:
                # The start owner answers for a run made earlier: complete, it keeps the
                # bindings it was started with (Sol F1); cut off, it is completed as meant
                # (BA15D-01). Only a missing one starts at today's model and source.
                made = await self._starts.resume(actor, key)
                thread_id = (
                    made.thread.thread_id
                    if made is not None
                    else await self._run(
                        project_id,
                        presentation,
                        corpus_version,
                        document,
                        actor=actor,
                        client_key=key,
                    )
                )
                await self._on_curators_connector(thread_id, actor)
            except DmwError as error:
                delivered = False
                _not_started(str(facts.key), error)
        return delivered

    async def _presentation(self, project_id: ProjectId) -> Presentation | None:
        """The latest model version and its Workflow that presents documents, if any."""
        version = await self._content.project_content.latest_version(project_id)
        listing = await self._content.process_contracts.list_workflows(version, text_filter=None)
        workflow = next(
            (
                entry
                for entry in listing.workflows
                if entry.purpose is WorkflowPurpose.PRESENT_DOCUMENTS
            ),
            None,
        )
        return None if workflow is None else (version, workflow)

    async def _run(  # noqa: PLR0913 - the run's project, Workflow, bindings and key
        self,
        project_id: ProjectId,
        presentation: Presentation,
        corpus_version: str,
        subject: str,
        *,
        actor: UserId,
        client_key: str,
    ) -> ThreadId:
        version, workflow = presentation
        paths = tuple(
            dict.fromkeys(
                path
                for step in (workflow.flat.steps if workflow.flat is not None else ())
                for selector in source_version_selectors(step.definition)
                for path in selector.paths
            )
        )
        source_version = (
            await self._hosted_source(project_id, paths) if workflow.reads_source_version else None
        )
        loaded = await self._starts.start(
            project_id=project_id,
            title=workflow.name,
            workflow=workflow.reference,
            bindings=ThreadBindings(
                content_version=str(version),
                corpus_version=corpus_version,
                subject=subject,
                source_version=source_version,
            ),
            settings=None,
            actor=actor,
            client_key=client_key,
        )
        return loaded.thread.thread_id

    async def _on_curators_connector(self, thread_id: ThreadId, actor: UserId) -> None:
        """A run still saved goes live on the curator's online connector, if one is."""
        online = self._presence.online_of(actor)
        if not online:
            return
        loaded = await self._context.runner.load(thread_id)
        if loaded.view.state is ThreadState.SAVED and not loaded.view.workflow_completed:
            await self._hosting.attach(thread_id, online[0].connector_id, actor)

    async def _hosted_source(self, project_id: ProjectId, paths: tuple[str, ...]) -> str:
        """`<source>@<main>` of the one hosted source of the project whose `main` holds every
        path the Workflow reads: each path names something there, as B's reader checks a
        selection, and together they stay within its bound (BA15C-03)."""
        hosting = self._content.hosting
        reads = self._content.source_versions
        holding: list[str] = []
        for record in await hosting.list_repositories(project_id, CollectionKind.SOURCE):
            if record.archived_at is not None:
                continue
            head = (await hosting.references(record.collection_id)).get(MAIN_REFERENCE)
            if head is None:
                continue
            version = CollectionVersionRef.parse(f"{record.collection_id}@{head}")
            try:
                for path in paths:
                    await reads.tree(version, (path,))
                await reads.tree(version, paths)
            except DmwError:
                continue
            holding.append(str(version))
        if len(holding) != 1:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND if not holding else ErrorCode.DEFINITION_INVALID,
                "No hosted source of the project holds what its presentation reads."
                if not holding
                else "Several hosted sources of the project hold what its presentation reads.",
                details={"resource_kind": "source_version", "paths": list(paths)},
            )
        return holding[0]


def _accepts(entry: ThreadEntry) -> bool:
    """A person's "accept" answer, which may answer an acceptance step."""
    return (
        entry.kind is EntryKind.HUMAN_INPUT
        and isinstance(entry.payload, HumanInputPayload)
        and entry.payload.choice == ACCEPT
        and isinstance(entry.author, UserAuthor)
    )


def _request_answered(
    loaded: LoadedThread, answer: ThreadEntry
) -> HumanStepRequestedPayload | None:
    """The acceptance step `answer` answers, if it answers one."""
    payload = answer.payload
    if not isinstance(payload, HumanInputPayload):
        return None
    request = next(
        (
            item.payload
            for item in loaded.path
            if item.number == payload.answers_entry
            and isinstance(item.payload, HumanStepRequestedPayload)
        ),
        None,
    )
    if request is None or request.response.get("kind") != DECIDE_RESULTS_RESPONSE:
        return None
    return request


def _not_started(result: str, error: DmwError) -> None:
    _logger.warning(
        "A presentation of an accepted result was not started; the next round tries again.",
        extra=log_fields(result=result, error_code=error.code.identifier),
    )
