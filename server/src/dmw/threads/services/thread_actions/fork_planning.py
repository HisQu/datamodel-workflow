"""What a fork will be, decided once and shared by the fork and its preview (threads.md
T-10, As built: fork continuation and reruns; D6, D37).

`ForkPlanning.plan` reads the fork point, re-binds onto another corpus version if asked,
checks the bindings and the Workflow, decides the continuation (`plan_continuation`) and
finds the notes on kept steps whose data has changed (`fork_notes`). It first asks whether
the person reads the parent, which a fork hands over to them (`RunVisibility`). `ForkPlan.origin` is
the `fork_origin` entry the fork appends. The preview folds that same entry onto the path
without writing anything, so the preview and the fork cannot differ.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol, final

from dmw.content.public.services import RunScope
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import CollectionVersionRef, ThreadEntryRef, VersionRef
from dmw.threads.domain.entries import ForkOriginPayload, ThreadEntry, user_author
from dmw.threads.domain.fork_continuation import plan_continuation
from dmw.threads.domain.fork_notes import kept_input_changes, recorded_reads
from dmw.threads.domain.lifecycles import StepProgressState
from dmw.threads.domain.path_view import fold_path
from dmw.threads.services.thread_log.guards import thread_not_found

if TYPE_CHECKING:
    from dmw.kernel.ids import ItemId, ProjectId, ThreadId, UserId
    from dmw.threads.domain.entries import CorrectionBase, KeptInputChange
    from dmw.threads.domain.fork_continuation import ForkContinuation
    from dmw.threads.domain.path_types import PathView, WorkflowOutline
    from dmw.threads.domain.settings import ThreadBindings
    from dmw.threads.persistence.thread_records import ThreadRecord
    from dmw.threads.services.dependencies import ServiceContext
    from dmw.threads.services.run_visibility import RunVisibility
    from dmw.threads.services.turns.runner_parts import LoadedThread

_NOT_COMPARABLE = frozenset(
    {ErrorCode.RESOURCE_NOT_FOUND, ErrorCode.INVALID_VERSION_REFERENCE, ErrorCode.INVALID_VALUE}
)
"""A read that is no item of the model at the fork's content version gets no note."""


class ForkChecks(Protocol):
    """The checks a start and a fork share (`ThreadStarts`)."""

    async def check_bindings(
        self, project_id: ProjectId, bindings: ThreadBindings, *, reader: UserId
    ) -> None: ...

    async def check_references(
        self, project_id: ProjectId, *references: VersionRef | None
    ) -> None: ...

    async def check_workflow_lifecycle(
        self, workflow: VersionRef | None, content_version: str, *, scope: RunScope
    ) -> None: ...


@dataclass(frozen=True, slots=True, kw_only=True)
class ForkRequest:
    """What a fork asks for; its preview asks for the same."""

    at_entry: int
    bindings: ThreadBindings | None
    workflow: VersionRef | None
    continue_with_step: str | None
    corpus_version: CollectionVersionRef | None = None


@dataclass(frozen=True, slots=True)
class ForkPoint:
    source: LoadedThread
    view: PathView
    """The path folded up to the fork point."""
    outline: WorkflowOutline | None
    """The Workflow the path followed there."""


@dataclass(frozen=True, slots=True, kw_only=True)
class ForkPlan:
    point: ForkPoint
    at_entry: int
    owner: ThreadId
    """The Thread that owns the fork point's entry: the fork's parent."""
    bindings: ThreadBindings
    workflow: str | None
    outline: WorkflowOutline | None
    continuation: ForkContinuation | None
    kept_input_changes: tuple[KeptInputChange, ...]

    def origin(
        self,
        *,
        title: str,
        by: UserId,
        offer_entry: int | None = None,
        correction_base: CorrectionBase | None = None,
    ) -> ForkOriginPayload:
        """The fork's first own entry, as the fork appends it and the preview folds it."""
        continuation = self.continuation
        return ForkOriginPayload(
            kind="fork_origin",
            project_id=self.point.view.project_id,
            title=title,
            parent=str(ThreadEntryRef(thread_id=self.owner, entry_number=self.at_entry)),
            by=str(by),
            bindings=self.bindings,
            workflow=self.workflow,
            settings=self.point.view.settings,
            continue_with_step=continuation.continue_with if continuation is not None else None,
            retained_steps=continuation.retained if continuation is not None else None,
            kept_input_changes=self.kept_input_changes,
            offer_entry=offer_entry,
            correction_base=correction_base,
        )


@dataclass(frozen=True, slots=True)
class ForkPreview:
    plan: ForkPlan
    view: PathView
    """The path as the fork would start it: the fork point and the fork's first entry."""


@final
class ForkPlanning:
    __slots__ = ("_checks", "_context", "_visibility")

    def __init__(
        self, context: ServiceContext, checks: ForkChecks, visibility: RunVisibility
    ) -> None:
        self._context = context
        self._checks = checks
        self._visibility = visibility

    async def fork_point(self, thread_id: ThreadId, at_entry: int) -> ForkPoint:
        """The Thread as it was at entry `at_entry`, where a fork of it starts: the
        bindings, Workflow and progress a fork inherits (T-10). `invalid_fork_point` for an
        entry outside the path or inside an open turn."""
        context = self._context
        source = await context.runner.load(thread_id)
        if not 1 <= at_entry <= source.view.last_number:
            raise invalid_fork_point(at_entry, "The fork point is not an entry of this Thread.")
        prefix = source.path[:at_entry]
        outline = await context.outlines.path_outline(prefix)
        view = fold_path(prefix, outline, first_own_number=source.thread.first_own_number)
        if view.open_turn is not None:
            raise invalid_fork_point(
                at_entry, "The fork point lies inside an open turn; fork at a message or an output."
            )
        return ForkPoint(source=source, view=view, outline=outline)

    async def plan(
        self, reader: UserId, project_id: ProjectId, thread_id: ThreadId, request: ForkRequest
    ) -> ForkPlan:
        """`reader`: who forks or previews the fork; a Run they do not read in this project
        answers as one that never was. `corpus_version`: fork onto another version of the
        Thread's corpus; the subject and selection follow their documents into it (D6)."""
        parent = await self._context.storage.threads.find(thread_id)
        if not await self._visibility.sees_in(reader, project_id, parent):
            raise thread_not_found(thread_id)
        point = await self.fork_point(thread_id, request.at_entry)
        view = point.view
        bindings = request.bindings or view.bindings
        if request.corpus_version is not None:
            bindings = await self._onto_corpus_version(bindings, request.corpus_version)
        await self._checks.check_bindings(project_id, bindings, reader=reader)
        await self._checks.check_references(project_id, request.workflow)
        workflow = str(request.workflow) if request.workflow is not None else view.workflow
        await self._checks.check_workflow_lifecycle(
            VersionRef.parse(workflow) if workflow is not None else None,
            bindings.content_version,
            scope=RunScope.NEW_WORK,
        )
        outline = await self._context.outlines.outline(workflow, bindings.content_version)
        continuation = plan_continuation(
            view, point.outline, outline, bindings, request.continue_with_step
        )
        kept = (
            [
                step.step_key
                for step in continuation.retained
                if step.state is StepProgressState.DONE
            ]
            if continuation is not None
            else [
                key
                for key, progress in view.step_progress.items()
                if progress.state is StepProgressState.DONE
            ]
        )
        return ForkPlan(
            point=point,
            at_entry=request.at_entry,
            owner=await self._owner_of(point.source.thread, request.at_entry),
            bindings=bindings,
            workflow=workflow,
            outline=outline,
            continuation=continuation,
            kept_input_changes=await self._kept_input_changes(point, kept, bindings),
        )

    async def preview(
        self, project_id: ProjectId, thread_id: ThreadId, request: ForkRequest, actor: UserId
    ) -> ForkPreview:
        """The fork as it would start, written nowhere (D37)."""
        plan = await self.plan(actor, project_id, thread_id, request)
        origin = ThreadEntry(
            thread_id=str(thread_id),
            number=request.at_entry + 1,
            at=self._context.now(),
            author=user_author(actor),
            payload=plan.origin(title="Fork preview", by=actor),
        )
        prefix = plan.point.source.path[: request.at_entry]
        view = fold_path([*prefix, origin], plan.outline, first_own_number=request.at_entry + 1)
        return ForkPreview(plan=plan, view=view)

    async def _kept_input_changes(
        self, point: ForkPoint, kept: list[str], bindings: ThreadBindings
    ) -> tuple[KeptInputChange, ...]:
        """For each kept step, the reads whose items have another version at the fork's
        content version, resolved through module B; a read it cannot resolve is left out."""
        path = point.source.path[: point.view.last_number]
        content_version = CollectionVersionRef.parse(bindings.content_version)
        current: dict[str, str | None] = {}
        changes: list[KeptInputChange] = []
        for key in kept:
            reads = recorded_reads(path, key)
            if reads is None:
                continue
            for _, reference in reads.reads:
                if reference not in current:
                    current[reference] = await self._item_now(content_version, reference)
            changes.extend(kept_input_changes(reads, current))
        return tuple(changes)

    async def _item_now(self, content_version: CollectionVersionRef, reference: str) -> str | None:
        if "#" in reference:
            return None  # a segment of a document, not an item of the model
        try:
            item_id = VersionRef.parse(reference).item_id
            found = await self._context.content.process_items.find_item(content_version, item_id)
        except DmwError as error:
            if error.code not in _NOT_COMPARABLE:
                raise
            return None
        return str(found)

    async def _onto_corpus_version(
        self, bindings: ThreadBindings, corpus_version: CollectionVersionRef
    ) -> ThreadBindings:
        """The bindings on another version of their corpus: each bound document is its
        version in `corpus_version`, and a segment keeps its path (D6). The bindings
        check then checks the result like any other."""
        bound = (
            CollectionVersionRef.parse(bindings.corpus_version)
            if bindings.corpus_version is not None
            else None
        )
        if bound is None or bound.collection_id != corpus_version.collection_id:
            raise invalid_binding(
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
                raise invalid_binding(
                    field="subject", rule="is not a document of that corpus version"
                ) from error
            documents[document.item_id] = moved.reference
        return bindings.onto_documents(str(corpus_version), documents)

    async def _owner_of(self, thread: ThreadRecord, number: int) -> ThreadId:
        for segment in reversed(await self._context.log.path_segments(thread)):
            if number >= segment.first_own_number:
                return segment.thread_id
        return thread.thread_id


def invalid_fork_point(at_entry: int, message: str) -> DmwError:
    return DmwError(ErrorCode.INVALID_FORK_POINT, message, details={"entry_number": at_entry})


def invalid_binding(*, field: str, rule: str) -> DmwError:
    return DmwError(
        ErrorCode.INVALID_VALUE,
        f"The binding {field} {rule}.",
        details={"field": f"bindings.{field}", "rule": rule},
    )
