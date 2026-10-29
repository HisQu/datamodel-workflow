"""A project's presentation of one document (F84 K-07, D-15; built provisionally, awaiting
acceptance of the slice): a run of the Workflow whose `purpose` is `present_documents`, its
libraries' included, about one document version, bound to the project's hosted source that
holds what the Workflow reads.

A person starts one on request, as an export of the document's hosted HTML page; an acceptance
starts nothing (PC-2, Johannes 28 Oct: "Yes take the recommendation"). Documents shows the
regest live from the accepted data (F94). A project without such a Workflow has no presentation.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, final

from dmw.content.public.process import WorkflowPurpose, source_version_selectors
from dmw.content.public.versioning import CollectionKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from dmw.threads.domain.settings import ThreadBindings

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.public.services import WorkflowListingEntry
    from dmw.kernel.ids import ProjectId, ThreadId, UserId
    from dmw.threads.services.thread_actions.thread_starts import ThreadStarts

MAIN_REFERENCE: Final = "refs/heads/main"

type Presentation = tuple[CollectionVersionRef, WorkflowListingEntry]
"""The latest model version and its Workflow that presents documents."""


@final
class DocumentPresentations:
    __slots__ = ("_content", "_starts")

    def __init__(self, *, content: ContentModule, starts: ThreadStarts) -> None:
        self._content = content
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
        which must still hold it; the same key returns the same Thread. The start owner answers
        for an earlier start of this request, complete or cut off, as it was meant (Sol R3-2, as
        BA16-06); only a missing one reads today's model, corpus and source. The start's key
        names the request, project and document with the client's key, as the acceptance's
        and a batch item's do, so a key reused for another document is another start (R4-1)."""
        key = f"present-{project_id}-{subject}-{client_key}"
        made = await self._starts.resume(actor, key)
        if made is not None:
            return made.thread.thread_id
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
            project_id, presentation, corpus_version, subject, actor=actor, client_key=key
        )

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
