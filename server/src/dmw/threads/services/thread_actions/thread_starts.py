"""Starting a Thread and forking one (threads.md T-3, T-10).

A start writes the Thread record, then entry 1 (`thread_started`) with the frozen
Workflow version, bindings and settings, and the values it gives the Workflow's step inputs
as module B resolved them, by destination (ADR-0032 D7; built provisionally, awaiting
acceptance). A fork at entry `n` refers to its parent instead of copying it: its own
numbers continue at `n + 1`, its host is the forker, it starts saved, and nothing runs at
a fork. Both are idempotent by the client's key. Both decide their first step within the
call, and a built-in tool it requests (an import, a check) runs after the answer, woken
(`RunnerWakes`, F162 D2; #281 F1): a start answers however long that tool runs.

The record and entry 1 are two writes. A start's record keeps what entry 1 is to say (its
start intent), so this owner alone decides whether a keyed start is complete and completes
one cut off between the two, as it was meant (`resume`, BA15D-01): callers ask it, never
the record.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, final

from dmw.content.public.process import WorkflowPurpose, offered_each
from dmw.content.public.services import PrepareIntent, RunScope
from dmw.content.public.versioning import CollectionKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId, ProjectId, ThreadId
from dmw.kernel.json_forms.rfc8785 import jcs_digest
from dmw.kernel.persistence.documents import InsertOutcome
from dmw.kernel.refs import CollectionVersionRef, ThreadEntryRef, VersionRef
from dmw.threads.domain.edited_items import parse_edited_item
from dmw.threads.domain.entries import ThreadStartedPayload, user_author
from dmw.threads.domain.lifecycles import ThreadState
from dmw.threads.persistence.thread_records import StoredThread
from dmw.threads.preparation.preamble import check_preamble_method
from dmw.threads.preparation.wiring_facts import available_types, entry_types
from dmw.threads.services.thread_actions.fork_planning import (
    ForkPlanning,
    ForkRequest,
    invalid_binding,
)
from dmw.threads.services.thread_actions.run_admission import RunAdmission
from dmw.threads.services.thread_actions.start_settings import (
    default_settings,
    with_agent_step_stop,
)
from dmw.threads.services.thread_actions.start_values import (
    checked_start_values,
    read_builtin_inputs,
)
from dmw.threads.services.thread_log.log import EntryDraft

if TYPE_CHECKING:
    from collections.abc import Mapping

    from pydantic import JsonValue

    from dmw.content.public.services import PreparedWorkflow
    from dmw.kernel.ids import UserId
    from dmw.threads.domain.entries import CorrectionBase
    from dmw.threads.domain.settings import StartRoutes, ThreadBindings, ThreadSettings
    from dmw.threads.persistence.thread_records import ThreadRecord
    from dmw.threads.ports import RunPermission
    from dmw.threads.services.dependencies import ServiceContext
    from dmw.threads.services.run_visibility import RunVisibility
    from dmw.threads.services.thread_actions.fork_planning import ForkPoint, ForkPreview
    from dmw.threads.services.turns.runner_parts import LoadedThread

STARTED_KEY: Final = "thread-started"
FORK_ORIGIN_KEY: Final = "fork-origin"


@final
class ThreadStarts:
    __slots__ = ("_context", "_planning", "_visibility", "admission")

    def __init__(self, context: ServiceContext, visibility: RunVisibility) -> None:
        self._context = context
        self._visibility = visibility
        self._planning = ForkPlanning(context, self)
        self.admission = RunAdmission(context.run_permissions)

    def default_settings(self) -> ThreadSettings:
        return default_settings(self._context.policy)

    def start_settings(
        self, settings: ThreadSettings | None, routes: StartRoutes | None
    ) -> ThreadSettings:
        """What a start runs with: its settings or the defaults, with the LLM routes it chose
        over them (F106) and its permission mode where it names one (TA-3), for a Thread, a
        batch's children and the questions asked before."""
        chosen = settings or self.default_settings()
        return chosen if routes is None else routes.applied_to(chosen)

    async def purpose_of(self, project: ProjectId, workflow: VersionRef) -> WorkflowPurpose | None:
        """The job this project's Workflow does for the web app's entry points (ADR-0031 D3)."""
        await self.check_references(project, workflow)
        return (await self._context.content.process_items.open_workflow(workflow)).purpose

    async def needs_of(
        self, project_id: ProjectId, workflow: VersionRef, content_version: str
    ) -> frozenset[RunPermission]:
        """What a Run of this project's Workflow needs beyond starting (`WorkflowOutline.needs`)."""
        await self.check_references(project_id, workflow)
        await self.check_content_version(project_id, content_version)
        outline = await self._context.outlines.outline(str(workflow), content_version)
        return frozenset() if outline is None else outline.needs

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
        input_values: Mapping[str, JsonValue] | None = None,
        routes: StartRoutes | None = None,
    ) -> LoadedThread:
        """`continuing_job` for an item of a batch already started: it is part of running
        work, so a retired item lets it run, and only a withdrawn one refuses it (PG-6).
        `input_values`: by the Workflow's exposed input name, or by destination for a step
        input the start asks for (Johannes, 27 Oct, point 8). `routes`: the LLM routes the
        start chose, over `settings` or the defaults, so the first agent step runs on them
        (F106)."""
        context = self._context
        edited_item = await self._edited_item(project_id, workflow, bindings, input_values or {})
        edited = parse_edited_item(edited_item) if edited_item is not None else None

        async def edited_items() -> frozenset[ItemId]:
            # The item an edit names: the item, or a term's module (`edited_items.py`).
            return frozenset() if edited is None else frozenset({edited.item.item_id})

        # A project held for the DMW process ontology 1.0.0 runs nothing but its repair (V21).
        await context.content.process_ontology.require_runnable(project_id, edited_items)
        chosen = await with_agent_step_stop(
            context.content,
            self.start_settings(settings, routes),
            workflow,
            continuing_job=continuing_job,
        )
        check_preamble_method(chosen.history_preamble)
        await self.check_bindings(project_id, bindings, reader=actor)
        await self.check_references(project_id, workflow, settings=chosen)
        await self.check_workflow_lifecycle(
            workflow,
            bindings.content_version,
            scope=RunScope.RUNNING_WORK if continuing_job else RunScope.NEW_WORK,
        )
        outline = await context.outlines.outline(
            str(workflow) if workflow is not None else None, bindings.content_version
        )
        await self.admission.require_start(project_id, outline, actor)
        start_values = await checked_start_values(
            context.content, workflow, bindings, input_values or {}
        )
        read_builtin_inputs(outline, start_values)
        started = ThreadStartedPayload(
            kind="thread_started",
            project_id=str(project_id),
            title=title,
            host=str(actor),
            bindings=bindings,
            workflow=str(workflow) if workflow is not None else None,
            settings=chosen,
            input_values=dict(start_values),
        )
        thread_id = ThreadId.generate()
        record = await self._insert(
            thread_id=thread_id,
            project_id=project_id,
            title=title,
            parent=None,
            first_own_number=1,
            actor=actor,
            client_key=client_key,
            workflow=started.workflow,
            start_intent=started,
            edited_item=edited_item,
        )
        reused = record.thread_id != thread_id
        intent = await context.storage.threads.start_intent(record.thread_id) if reused else None
        if intent is not None and jcs_digest(intent) != jcs_digest(started.model_dump(mode="json")):
            # The key's earlier start was meant otherwise, whether or not its entry 1 is in;
            # compared as the log compares entries, so JSON's `true` is not `1` (Sol F1).
            raise DmwError(
                ErrorCode.IDEMPOTENCY_KEY_CONFLICT,
                "This idempotency key was used before with other content.",
                details={"thread_id": str(record.thread_id)},
            )
        return await self._complete(record, started)

    async def made_by(self, actor: UserId, client_key: str) -> ThreadId | None:
        """The Thread the actor's start with this key made, complete or cut off, if any."""
        record = await self._context.storage.threads.find_by_creation_key(actor, client_key)
        return None if record is None else record.thread_id

    async def resume(self, actor: UserId, client_key: str) -> LoadedThread | None:
        """The run the actor's start with this key made, loadable: a complete start as it was
        made, whatever its source or model did since; one cut off between its record and its
        first entry completed as it was meant (BA15D-01). `None` when no start used the key,
        or for a record this cannot complete (a fork's, or one from before starts kept their
        intent), which a start with the key completes."""
        storage = self._context.storage
        record = await storage.threads.find_by_creation_key(actor, client_key)
        if record is None:
            return None
        if await storage.entries.find(record.thread_id, record.first_own_number) is not None:
            return await self._context.runner.load(record.thread_id)
        intent = await storage.threads.start_intent(record.thread_id)
        if record.parent is not None or intent is None:
            return None
        return await self._complete(record, ThreadStartedPayload.model_validate(intent))

    async def _complete(self, record: ThreadRecord, started: ThreadStartedPayload) -> LoadedThread:
        """Entry 1 of a started Thread, then its first step: a repeat finds it written."""
        context = self._context
        await context.log.append(
            record,
            EntryDraft(
                author=user_author(record.created_by),
                payload=started,
                idempotency_key=STARTED_KEY,
                search_text=started.title,
            ),
            expected_last=0,
        )
        await context.runner.advance(record.thread_id, run_builtins=False)
        context.wakes.wake(record.thread_id)
        return await context.runner.load(record.thread_id)

    async def prepare_start(
        self,
        project_id: ProjectId,
        workflow: VersionRef,
        bindings: ThreadBindings,
        values: Mapping[str, JsonValue],
        *,
        reader: UserId,
    ) -> PreparedWorkflow:
        """What a start in the project on these bindings with these values gives the
        Workflow and each of its steps, as module B prepares it (ADR-0032 D7; Johannes,
        27 Oct, point 8): the start form, each step's plan and what the start asks for.
        The bindings must be the project's, as a start's. Writes nothing."""
        await self.check_bindings(project_id, bindings, reader=reader)
        preparation = await self._context.content.process_contracts.prepare(
            PrepareIntent(
                version=CollectionVersionRef.parse(bindings.content_version),
                available=available_types(bindings),
                wanted_output=None,
                workflow=workflow,
                values=values,
            )
        )
        (prepared,) = preparation.workflows
        return prepared

    async def start_workflows(
        self, project_id: ProjectId, bindings: ThreadBindings, *, reader: UserId
    ) -> tuple[VersionRef, ...]:
        """The Workflows a start in the project on these bindings can follow, as module B
        decides it (`eligible_workflows`, F28, F123): what the bindings put at hand fills
        their required context inputs, and started from entries, they take one of them.
        The bindings must be the project's, as a start's. Writes nothing."""
        await self.check_bindings(project_id, bindings, reader=reader)
        eligible = await self._context.content.process_contracts.eligible_workflows(
            CollectionVersionRef.parse(bindings.content_version),
            available_types(bindings),
            None,
            begins_with=offered_each(entry_types(bindings)),
        )
        return tuple(entry.reference for entry in eligible)

    async def _edited_item(
        self,
        project_id: ProjectId,
        workflow: VersionRef | None,
        bindings: ThreadBindings,
        values: Mapping[str, JsonValue],
    ) -> str | None:
        """What an "Edit an item" Thread edits, as its start values name it: the edit step's
        `item`; `None` for any other Thread (ADR-0031 D2)."""
        if workflow is None or not values:
            return None
        if await self.purpose_of(project_id, workflow) is not WorkflowPurpose.EDIT_ITEM:
            return None
        named = await checked_start_values(self._context.content, workflow, bindings, values)
        return next((value for value in named.values() if isinstance(value, str)), None)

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
        plan = await self._planning.plan(
            actor,
            thread_id,
            ForkRequest(
                at_entry=at_entry,
                bindings=bindings,
                workflow=workflow,
                continue_with_step=continue_with_step,
                corpus_version=corpus_version,
            ),
        )
        project_id = ProjectId.parse(plan.point.view.project_id)
        await self.admission.require_fork(project_id, plan.outline, actor)
        # A fork of an edit Thread that keeps its Workflow edits the same item (ADR-0031 D2).
        parent = await context.storage.threads.find(plan.owner)
        record = await self._insert(
            thread_id=ThreadId.generate(),
            project_id=project_id,
            title=title,
            parent=ThreadEntryRef(thread_id=plan.owner, entry_number=at_entry),
            first_own_number=at_entry + 1,
            actor=actor,
            client_key=client_key,
            workflow=plan.workflow,
            start_intent=None,
            edited_item=(
                parent.edited_item
                if parent is not None and parent.workflow == plan.workflow
                else None
            ),
        )
        await context.log.append(
            record,
            EntryDraft(
                author=user_author(actor),
                payload=plan.origin(
                    title=title,
                    by=actor,
                    offer_entry=offer_entry,
                    correction_base=correction_base,
                ),
                idempotency_key=FORK_ORIGIN_KEY,
                search_text=title,
            ),
            expected_last=at_entry,
        )
        await context.runner.advance(record.thread_id, run_builtins=False)
        context.wakes.wake(record.thread_id)
        return await context.runner.load(record.thread_id)

    async def fork_point(self, thread_id: ThreadId, at_entry: int) -> ForkPoint:
        """The Thread as it was at an entry, which a fork there inherits (`ForkPlanning`)."""
        return await self._planning.fork_point(thread_id, at_entry)

    async def preview_fork(
        self, thread_id: ThreadId, request: ForkRequest, actor: UserId
    ) -> ForkPreview:
        """The fork a request would make, written nowhere: the same plan as `fork` (D37)."""
        return await self._planning.preview(thread_id, request, actor)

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
        self, workflow: VersionRef | None, content_version: str, *, scope: RunScope
    ) -> None:
        """`item_retired` or `item_withdrawn` if the Workflow, its pins resolved at the bound
        `content_version`, runs an item that may not start this work (PG-6, Q-99 decided (c))."""
        if workflow is not None:
            await self._context.content.process_lifecycles.require_workflow_startable(
                workflow, CollectionVersionRef.parse(content_version), scope=scope
            )

    async def check_content_version(self, project_id: ProjectId, content_version: str) -> None:
        """`content_version` is a version of this project's own content."""
        content = await self._context.content.project_content.project_content(project_id)
        if content.collection_id != CollectionVersionRef.parse(content_version).collection_id:
            raise invalid_binding(field="content_version", rule="is not this project's content")

    async def check_bindings(
        self, project_id: ProjectId, bindings: ThreadBindings, *, reader: UserId
    ) -> None:
        """Bindings name this project's exact versions and outputs of Runs the reader reads."""
        content = self._context.content
        await self.check_content_version(project_id, bindings.content_version)
        if bindings.corpus_version is not None:
            corpus_version = CollectionVersionRef.parse(bindings.corpus_version)
            corpus = await content.corpora.corpus(corpus_version.collection_id)
            if corpus.project_id != project_id or corpus.kind is not CollectionKind.CORPUS:
                raise invalid_binding(
                    field="corpus_version", rule="is not a corpus of this project"
                )
        for document, segment in bindings.bound_entries:
            if bindings.corpus_version is None:
                raise invalid_binding(field="subject", rule="needs a corpus version")
            in_version = await content.corpora.open_document_in_version(
                CollectionVersionRef.parse(bindings.corpus_version), document.item_id
            )
            if in_version.reference != document:
                raise invalid_binding(
                    field="subject", rule="is not the document's version in the corpus"
                )
            if segment is not None:
                await content.corpora.open_segment(segment)
        if bindings.source_version is not None:
            source_version = CollectionVersionRef.parse(bindings.source_version)
            source = await content.hosting.describe(source_version.collection_id)
            if source.project_id != project_id or source.kind is not CollectionKind.SOURCE:
                raise invalid_binding(
                    field="source_version", rule="is not a hosted source of this project"
                )
            await content.source_versions.tree(source_version, ())
        for reference in bindings.context_outputs:
            ref = ThreadEntryRef.parse(reference)
            thread = await self._context.storage.threads.find(ref.thread_id)
            if not await self._visibility.sees_in(reader, project_id, thread):
                raise invalid_binding(field="context_outputs", rule="is not of this project")
            loaded = await self._context.runner.load(ref.thread_id)
            if not any(
                output.entry == ref.entry_number and output.kind.value == "instance_data"
                for output in loaded.view.outputs.values()
            ):
                raise invalid_binding(field="context_outputs", rule="is not a final checked output")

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
        start_intent: ThreadStartedPayload | None,
        edited_item: str | None,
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
            start_intent=start_intent.model_dump(mode="json") if start_intent is not None else None,
            edited_item=edited_item,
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
