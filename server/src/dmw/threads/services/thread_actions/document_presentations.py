"""A project's presentation of one document (F84 K-07, D-07, D-15; built provisionally,
awaiting acceptance of the slice): a run of the Workflow whose `purpose` is
`present_documents`, its libraries' included, about one document version, bound to the
project's hosted source that holds what the Workflow reads.

Documents starts one ("Render…"; the web app then runs it on the person's own connector, as any
start), and so does a curator's acceptance of instance data, once for each document the result
names, so each document's page shows what was accepted. Those runs are the curator's and run on
their connector that is online; with none online, the run waits for them like any saved Thread.
A project without such a Workflow has no presentation, and an acceptance starts nothing.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Final, final

from dmw.content.public.process import WorkflowPurpose, source_version_selectors
from dmw.content.public.versioning import CollectionKind
from dmw.data import CurationState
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
from dmw.threads.domain.settings import ThreadBindings
from dmw.threads.services.thread_actions.result_acceptances import (
    DECIDE_RESULTS_RESPONSE,
    decided_result,
)

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.data import ResultKey
    from dmw.threads.events import ThreadEntryAppended
    from dmw.threads.ports import ResultDecisions
    from dmw.threads.services.dependencies import ServiceContext
    from dmw.threads.services.thread_actions.thread_control import Hosting
    from dmw.threads.services.thread_actions.thread_starts import ThreadStarts
    from dmw.threads.services.turns.presence import ConnectorPresence

_logger: Final = logging.getLogger(__name__)
MAIN_REFERENCE: Final = "refs/heads/main"
ACCEPT: Final = "accept"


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
        if workflow is None:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "The project's processes have no Workflow that presents its documents.",
                details={"resource_kind": "workflow", "purpose": WorkflowPurpose.PRESENT_DOCUMENTS},
            )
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

    async def on_entry_appended(self, event: ThreadEntryAppended) -> None:
        """A curator's acceptance of instance data starts the presentation of its document,
        rendered with what was accepted. Nothing is started for a reject, an annotation
        result or a project without a presentation; a failed start is logged, and the
        acceptance stands."""
        if event.imported_example:
            return
        stored = await self._context.storage.entries.find(event.thread_id, event.number)
        entry = stored.entry() if stored is not None else None
        if (
            entry is None
            or entry.kind is not EntryKind.HUMAN_INPUT
            or not isinstance(entry.payload, HumanInputPayload)
            or entry.payload.choice != ACCEPT
            or not isinstance(entry.author, UserAuthor)
        ):
            return
        loaded = await self._context.runner.load(event.thread_id)
        request = next(
            (
                item.payload
                for item in loaded.path
                if item.number == entry.payload.answers_entry
                and isinstance(item.payload, HumanStepRequestedPayload)
            ),
            None,
        )
        if request is None or request.response.get("kind") != DECIDE_RESULTS_RESPONSE:
            return
        try:
            await self._present_accepted(
                decided_result(loaded, request), UserId.parse(entry.author.user_id)
            )
        except DmwError as error:
            _logger.warning(
                "No presentation was started for an accepted result.",
                extra=log_fields(thread_id=str(event.thread_id), error_code=error.code.identifier),
            )

    async def _present_accepted(self, source: ResultKey, actor: UserId) -> None:
        """The presentation of each document an accepted instance-data result names, in the
        corpus version its own Thread bound, on the curator's online connector."""
        record = await self._knowledge.view(source)
        facts = record.facts
        if record.state is not CurationState.ACCEPTED or facts.instance_data is None:
            return
        made_in = await self._context.runner.load(ThreadId.parse(facts.thread_id))
        corpus_version = made_in.view.bindings.corpus_version
        if corpus_version is None:
            return
        for document in facts.documents or (facts.document,):
            thread_id = await self.start(
                ProjectId.parse(facts.project_id),
                corpus_version=corpus_version,
                subject=document,
                actor=actor,
                client_key=f"present-{facts.key}-{document}",
            )
            online = self._presence.online_of(actor)
            if online:
                await self._hosting.attach(thread_id, online[0].connector_id, actor)

    async def _hosted_source(self, project_id: ProjectId, paths: tuple[str, ...]) -> str:
        """`<source>@<main>` of the one hosted source of the project whose `main` holds every
        path the Workflow reads."""
        hosting = self._content.hosting
        holding: list[str] = []
        for record in await hosting.list_repositories(project_id, CollectionKind.SOURCE):
            if record.archived_at is not None:
                continue
            head = (await hosting.references(record.collection_id)).get(MAIN_REFERENCE)
            if head is None:
                continue
            version = CollectionVersionRef.parse(f"{record.collection_id}@{head}")
            try:
                await self._content.source_versions.tree(version, paths)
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
