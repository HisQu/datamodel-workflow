"""Starting a Thread and forking one (threads.md T-3, T-10).

A start writes the Thread record, then entry 1 (`thread_started`) with the frozen
Workflow version, bindings and settings. A fork at entry `n` refers to its parent instead
of copying it: its own numbers continue at `n + 1`, its host is the forker, it starts
saved, and nothing runs at a fork. Both are idempotent by the client's key.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

from dmw.content.public.services import RunScope
from dmw.content.public.versioning import CollectionKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, ThreadId
from dmw.kernel.persistence.documents import InsertOutcome
from dmw.kernel.refs import CollectionVersionRef, ThreadEntryRef, VersionRef
from dmw.threads.domain.entries import ForkOriginPayload, ThreadStartedPayload, user_author
from dmw.threads.domain.fork_continuation import plan_continuation
from dmw.threads.domain.lifecycles import ThreadState
from dmw.threads.domain.path_view import fold_path
from dmw.threads.domain.settings import ThreadBindings, ThreadSettings
from dmw.threads.persistence.threads import StoredThread
from dmw.threads.preparation.preamble import check_preamble_method
from dmw.threads.protocol.turns import TurnTools
from dmw.threads.services.thread_log.log import EntryDraft
from dmw.threads.services.turns.outlines import current_workflow

if TYPE_CHECKING:
    from dmw.kernel.ids import ItemId, UserId
    from dmw.threads.domain.entries import CorrectionBase
    from dmw.threads.domain.path_types import PathView, WorkflowOutline
    from dmw.threads.persistence.threads import ThreadRecord
    from dmw.threads.services.dependencies import ServiceContext
    from dmw.threads.services.turns.runner_parts import LoadedThread

DEFAULT_PERMISSION_PROFILE: Final = "dmw_tools_only"
"""The connector's built-in profile: DMW's tools only (Q-46 proposal (1))."""
STARTED_KEY: Final = "thread-started"
FORK_ORIGIN_KEY: Final = "fork-origin"


@dataclass(frozen=True, slots=True)
class ForkPoint:
    source: LoadedThread
    view: PathView
    """The path folded up to the fork point."""
    outline: WorkflowOutline | None
    """The Workflow the path followed there."""


@final
class ThreadStarts:
    __slots__ = ("_context",)

    def __init__(self, context: ServiceContext) -> None:
        self._context = context

    def default_settings(self) -> ThreadSettings:
        policy = self._context.policy
        return ThreadSettings(
            answering_policy=policy.default_answering_policy,
            route=None,
            step_routes={},
            permission_profile=DEFAULT_PERMISSION_PROFILE,
            reply_tools=TurnTools(
                dmw=list(policy.default_reply_tools), skill_servers=[], agent_skills=[]
            ),
            reply_item_kinds=(),
            agent_instructions=None,
            history_preamble=policy.default_history_preamble,
        )

    async def start(  # noqa: PLR0913 - keyword-only facts of one start
        self,
        *,
        project_id: ProjectId,
        title: str,
        workflow: VersionRef | None,
        bindings: ThreadBindings,
        settings: ThreadSettings | None,
        actor: UserId,
        client_key: str | None,
        continuing_job: bool = False,
    ) -> LoadedThread:
        """`continuing_job` for an item of a batch already started: it is part of running
        work, so a retired item lets it run, and only a withdrawn one refuses it (PG-6)."""
        context = self._context
        chosen = settings or self.default_settings()
        check_preamble_method(chosen.history_preamble)
        await self.check_bindings(project_id, bindings)
        await self.check_references(project_id, workflow, settings=chosen)
        await self.check_workflow_lifecycle(
            workflow, scope=RunScope.RUNNING_WORK if continuing_job else RunScope.NEW_WORK
        )
        await context.outlines.outline(str(workflow) if workflow is not None else None)
        thread_id = ThreadId.generate()
        record = await self._insert(
            thread_id=thread_id,
            project_id=project_id,
            title=title,
            parent=None,
            first_own_number=1,
            actor=actor,
            client_key=client_key,
            workflow=str(workflow) if workflow is not None else None,
        )
        # A retry with the same key writes the same first entry, or finds it written.
        await context.log.append(
            record,
            EntryDraft(
                author=user_author(actor),
                payload=ThreadStartedPayload(
                    kind="thread_started",
                    project_id=str(project_id),
                    title=title,
                    host=str(actor),
                    bindings=bindings,
                    workflow=str(workflow) if workflow is not None else None,
                    settings=chosen,
                ),
                idempotency_key=STARTED_KEY,
                search_text=title,
            ),
            expected_last=0,
        )
        await context.runner.advance(record.thread_id)
        return await context.runner.load(record.thread_id)

    async def fork(  # noqa: PLR0913 - keyword-only facts of one fork
        self,
        thread_id: ThreadId,
        *,
        at_entry: int,
        title: str,
        bindings: ThreadBindings | None,
        workflow: VersionRef | None,
        continue_with_step: str | None,
        actor: UserId,
        client_key: str | None,
        offer_entry: int | None = None,
        correction_base: CorrectionBase | None = None,
        corpus_version: CollectionVersionRef | None = None,
    ) -> LoadedThread:
        """`corpus_version`: fork onto another version of the Thread's corpus; the subject
        and selection follow their documents into it (D6). The continuation, which steps
        the fork keeps and which one is due, is decided here once (`plan_continuation`)."""
        context = self._context
        at = await self.fork_point(thread_id, at_entry)
        source, point, point_outline = at.source, at.view, at.outline
        owner = await self._owner_of(source.thread, at_entry)
        chosen_bindings = bindings or point.bindings
        if corpus_version is not None:
            chosen_bindings = await self._onto_corpus_version(chosen_bindings, corpus_version)
        project_id = ProjectId.parse(point.project_id)
        await self.check_bindings(project_id, chosen_bindings)
        await self.check_references(project_id, workflow)
        chosen_workflow = str(workflow) if workflow is not None else point.workflow
        await self.check_workflow_lifecycle(
            VersionRef.parse(chosen_workflow) if chosen_workflow is not None else None,
            scope=RunScope.NEW_WORK,
        )
        continuation = plan_continuation(
            point,
            point_outline,
            await context.outlines.outline(chosen_workflow),
            chosen_bindings,
            continue_with_step,
        )
        new_id = ThreadId.generate()
        record = await self._insert(
            thread_id=new_id,
            project_id=project_id,
            title=title,
            parent=ThreadEntryRef(thread_id=owner, entry_number=at_entry),
            first_own_number=at_entry + 1,
            actor=actor,
            client_key=client_key,
            workflow=chosen_workflow,
        )
        await context.log.append(
            record,
            EntryDraft(
                author=user_author(actor),
                payload=ForkOriginPayload(
                    kind="fork_origin",
                    project_id=point.project_id,
                    title=title,
                    parent=str(ThreadEntryRef(thread_id=owner, entry_number=at_entry)),
                    by=str(actor),
                    bindings=chosen_bindings,
                    workflow=chosen_workflow,
                    settings=point.settings,
                    continue_with_step=(
                        continuation.continue_with if continuation is not None else None
                    ),
                    retained_steps=continuation.retained if continuation is not None else None,
                    offer_entry=offer_entry,
                    correction_base=correction_base,
                ),
                idempotency_key=FORK_ORIGIN_KEY,
                search_text=title,
            ),
            expected_last=at_entry,
        )
        await context.runner.advance(record.thread_id)
        return await context.runner.load(record.thread_id)

    async def fork_point(self, thread_id: ThreadId, at_entry: int) -> ForkPoint:
        """The Thread as it was at entry `at_entry`, where a fork of it starts: the
        bindings, Workflow and progress a fork inherits (T-10). `invalid_fork_point` for an
        entry outside the path or inside an open turn."""
        context = self._context
        source = await context.runner.load(thread_id)
        if not 1 <= at_entry <= source.view.last_number:
            raise _invalid_fork_point(at_entry, "The fork point is not an entry of this Thread.")
        prefix = source.path[:at_entry]
        outline = await context.outlines.outline(current_workflow(prefix))
        view = fold_path(prefix, outline, first_own_number=source.thread.first_own_number)
        if view.open_turn is not None:
            raise _invalid_fork_point(
                at_entry, "The fork point lies inside an open turn; fork at a message or an output."
            )
        return ForkPoint(source=source, view=view, outline=outline)

    async def check_references(
        self,
        project_id: ProjectId,
        *references: VersionRef | None,
        settings: ThreadSettings | None = None,
    ) -> None:
        """A Workflow, step or agent instructions a caller names belong to this project
        (security review M-3); `RESOURCE_NOT_FOUND` otherwise."""
        named = [reference for reference in references if reference is not None]
        if settings is not None and settings.agent_instructions is not None:
            named.append(VersionRef.parse(settings.agent_instructions))
        for reference in named:
            await self._context.content.collection_versions.require_in_project(
                project_id, reference
            )

    async def check_workflow_lifecycle(
        self, workflow: VersionRef | None, *, scope: RunScope
    ) -> None:
        """`item_retired` or `item_withdrawn` if the Workflow runs an item that may not
        start this work (PG-6, Q-99 decided (c))."""
        if workflow is not None:
            await self._context.content.process_lifecycles.require_workflow_startable(
                workflow, scope=scope
            )

    async def check_bindings(self, project_id: ProjectId, bindings: ThreadBindings) -> None:
        """Bindings name exact versions of this project's content and corpora."""
        content = self._context.content
        content_version = CollectionVersionRef.parse(bindings.content_version)
        project_content = await content.project_content.project_content(project_id)
        if project_content.collection_id != content_version.collection_id:
            raise _invalid_binding(field="content_version", rule="is not this project's content")
        if bindings.corpus_version is not None:
            corpus_version = CollectionVersionRef.parse(bindings.corpus_version)
            corpus = await content.corpora.corpus(corpus_version.collection_id)
            if corpus.project_id != project_id or corpus.kind is not CollectionKind.CORPUS:
                raise _invalid_binding(
                    field="corpus_version", rule="is not a corpus of this project"
                )
        for document, segment in bindings.bound_entries:
            if bindings.corpus_version is None:
                raise _invalid_binding(field="subject", rule="needs a corpus version")
            in_version = await content.corpora.open_document_in_version(
                CollectionVersionRef.parse(bindings.corpus_version), document.item_id
            )
            if in_version.reference != document:
                raise _invalid_binding(
                    field="subject", rule="is not the document's version in the corpus"
                )
            if segment is not None:
                await content.corpora.open_segment(segment)
        if bindings.source_version is not None:
            source_version = CollectionVersionRef.parse(bindings.source_version)
            source = await content.hosting.describe(source_version.collection_id)
            if source.project_id != project_id or source.kind is not CollectionKind.SOURCE:
                raise _invalid_binding(
                    field="source_version", rule="is not a hosted source of this project"
                )
            await content.source_versions.tree(source_version, ())

        for reference in bindings.context_outputs:
            ref = ThreadEntryRef.parse(reference)
            thread = await self._context.storage.threads.find(ref.thread_id)
            if thread is None or thread.project_id != project_id:
                raise _invalid_binding(field="context_outputs", rule="is not of this project")
            loaded = await self._context.runner.load(ref.thread_id)
            if not any(
                output.entry == ref.entry_number and output.kind.value == "instance_data"
                for output in loaded.view.outputs.values()
            ):
                raise _invalid_binding(
                    field="context_outputs", rule="is not a final checked output"
                )

    async def _onto_corpus_version(
        self, bindings: ThreadBindings, corpus_version: CollectionVersionRef
    ) -> ThreadBindings:
        """The bindings on another version of their corpus: each bound document is its
        version in `corpus_version`, and a segment keeps its path (D6). `check_bindings`
        then checks the result like any other."""
        bound = (
            CollectionVersionRef.parse(bindings.corpus_version)
            if bindings.corpus_version is not None
            else None
        )
        if bound is None or bound.collection_id != corpus_version.collection_id:
            raise _invalid_binding(
                field="corpus_version", rule="is not a version of the Thread's corpus"
            )
        corpora = self._context.content.corpora
        documents: dict[ItemId, VersionRef] = {}
        for document, _ in bindings.bound_entries:
            if document.item_id in documents:
                continue  # several segments of one document
            try:
                moved = await corpora.open_document_in_version(corpus_version, document.item_id)
            except DmwError as error:
                if error.code is not ErrorCode.RESOURCE_NOT_FOUND:
                    raise
                raise _invalid_binding(
                    field="subject", rule="is not a document of that corpus version"
                ) from error
            documents[document.item_id] = moved.reference
        return bindings.onto_documents(str(corpus_version), documents)

    async def _owner_of(self, thread: ThreadRecord, number: int) -> ThreadId:
        for segment in reversed(await self._context.log.path_segments(thread)):
            if number >= segment.first_own_number:
                return segment.thread_id
        return thread.thread_id

    async def _insert(  # noqa: PLR0913 - keyword-only fields of one record
        self,
        *,
        thread_id: ThreadId,
        project_id: ProjectId,
        title: str,
        parent: ThreadEntryRef | None,
        first_own_number: int,
        actor: UserId,
        client_key: str | None,
        workflow: str | None,
    ) -> ThreadRecord:
        """Insert the record; with a client key used before, the record made then."""
        now = self._context.now()
        stored = StoredThread(
            thread_id=thread_id.value,
            project_id=project_id.value,
            title=title,
            parent=str(parent) if parent is not None else None,
            parent_thread_id=parent.thread_id.value if parent is not None else None,
            first_own_number=first_own_number,
            created_at=now,
            created_by=actor.value,
            creation_key=client_key,
            projected_through=first_own_number - 1,
            state=ThreadState.SAVED,
            host=actor.value,
            attached_connector=None,
            workflow=workflow,
            open_turn_id=None,
            open_human_step_entry=None,
            last_turn_failed=False,
            workflow_step_failed=False,
            last_entry_number=first_own_number - 1,
            last_entry_at=now,
        )
        storage = self._context.storage
        if await storage.threads.insert(stored) is InsertOutcome.DUPLICATE_KEY:
            existing = (
                await storage.threads.find_by_creation_key(actor, client_key)
                if client_key is not None
                else None
            )
            if existing is None:
                raise DmwError(ErrorCode.INTERNAL_ERROR, "A new Thread's ID was taken.")
            return existing
        record = await storage.threads.find(thread_id)
        if record is None:
            raise DmwError(ErrorCode.INTERNAL_ERROR, "A new Thread record vanished.")
        return record


def _invalid_fork_point(at_entry: int, message: str) -> DmwError:
    return DmwError(ErrorCode.INVALID_FORK_POINT, message, details={"entry_number": at_entry})


def _invalid_binding(*, field: str, rule: str) -> DmwError:
    return DmwError(
        ErrorCode.INVALID_VALUE,
        f"The binding {field} {rule}.",
        details={"field": f"bindings.{field}", "rule": rule},
    )
