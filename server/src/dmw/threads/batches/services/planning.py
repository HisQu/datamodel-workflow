"""Planning a batch: check what it names, resolve its scope, and write its items
(workflows.md, As built: batch runs).

A batch pins everything at its start, like a Thread (FR-WF-6): the Workflow version, the
content version, the corpus version and the scope's units, whose digest it keeps. Its
items are written with IDs `<batch>#<index>`, so planning again after a crash inserts
only the ones that are missing, and a scope that resolves to other units is refused.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, final

from dmw.content.public.services import RunScope
from dmw.content.public.versioning import CollectionKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import BatchId
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from dmw.threads.batches.domain.identity import BatchItemKey
from dmw.threads.batches.domain.source import (
    BatchSource,
    PlanBatchSource,
    ScopeBatchSource,
    unit_bindings,
)
from dmw.threads.batches.domain.states import BatchItemState, BatchState
from dmw.threads.batches.persistence.batches import StoredBatch, scope_document
from dmw.threads.batches.persistence.items import NO_USAGE, StoredItem
from dmw.threads.batches.services.plan_sources import reviewed_plan
from dmw.threads.capabilities.permission_modes import require_offered_permission_mode
from dmw.threads.domain.settings import ThreadBindings
from dmw.threads.preparation.preamble import check_preamble_method
from dmw.threads.preparation.wiring_facts import entry_types

if TYPE_CHECKING:
    from collections.abc import Mapping

    from pydantic import JsonValue

    from dmw.content.public.corpus import ResolvedScope, SourceScope
    from dmw.content.public.process import GivenType
    from dmw.kernel.config import BatchRunSettings
    from dmw.kernel.ids import ConnectorId, ProjectId, UserId
    from dmw.threads.batches.domain.settings import BatchSettings
    from dmw.threads.batches.persistence.batches import BatchRecord
    from dmw.threads.batches.persistence.storage import BatchStorage
    from dmw.threads.domain.settings import ThreadSettings
    from dmw.threads.frozen_scopes.service import SourceInputs
    from dmw.threads.services.dependencies import ServiceContext
    from dmw.threads.services.run_visibility import RunVisibility
    from dmw.threads.services.thread_actions.thread_starts import ThreadStarts


@dataclass(frozen=True, slots=True, kw_only=True)
class BatchRequest:
    project_id: ProjectId
    title: str
    workflow: VersionRef
    content_version: CollectionVersionRef
    corpus_version: CollectionVersionRef
    scope: SourceScope | None
    settings: BatchSettings
    thread_settings: ThreadSettings
    """The settings every child Thread starts with: route, profile, tools."""
    connector_id: ConnectorId
    """One of the starter's paired connectors; every model call of the batch runs there."""
    actor: UserId
    client_key: str | None
    source: BatchSource | None = None
    pilot: BatchId | None = None
    """The pilot batch that vetted this large batch's Workflow and model (R10)."""
    child_inputs: Mapping[str, JsonValue] = field(default_factory=dict)
    """What every child Run starts with as its Workflow inputs, by name (R4)."""


@final
class BatchPlanning:
    __slots__ = ("_context", "_policy", "_source_inputs", "_starts", "_storage", "_visibility")

    def __init__(  # noqa: PLR0913 - the services a plan is checked with, by keyword
        self,
        context: ServiceContext,
        starts: ThreadStarts,
        storage: BatchStorage,
        policy: BatchRunSettings,
        *,
        source_inputs: SourceInputs,
        visibility: RunVisibility,
    ) -> None:
        self._context = context
        self._starts = starts
        self._storage = storage
        self._policy = policy
        self._source_inputs = source_inputs
        self._visibility = visibility

    async def preview(
        self, project_id: ProjectId, corpus_version: CollectionVersionRef, scope: SourceScope
    ) -> ResolvedScope:
        """What a batch over `scope` would run on, without writing anything."""
        corpus = await self._context.content.corpora.corpus(corpus_version.collection_id)
        if corpus.project_id != project_id or corpus.kind is not CollectionKind.CORPUS:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "The corpus version is not of a corpus of this project.",
                details={"field": "corpus_version"},
            )
        return await self._resolve(corpus_version, scope)

    async def takes_units(  # noqa: PLR0913 - one scope's facts, then who asks
        self,
        project_id: ProjectId,
        workflow: VersionRef,
        content_version: CollectionVersionRef,
        corpus_version: CollectionVersionRef,
        resolved: ResolvedScope,
        *,
        reader: UserId,
    ) -> bool:
        """Whether the Workflow takes each unit as the subject its child Run is bound to
        (`unit_bindings`), as a Run's start on that entry is prepared (`prepare_start`, F101):
        asked once per kind of unit. A Workflow that binds no subject takes any."""
        asked: set[tuple[GivenType, ...]] = set()
        for unit in resolved.units:
            bindings = unit_bindings(str(content_version), str(corpus_version), unit.reference)
            kind = entry_types(bindings)
            if kind in asked:
                continue
            asked.add(kind)
            prepared = await self._starts.prepare_start(
                project_id, workflow, bindings, {}, reader=reader
            )
            if prepared.readiness.lacks_subject:
                return False
        return True

    async def create(self, request: BatchRequest) -> BatchRecord:
        """A planned batch with one pending item per unit; idempotent by client key."""
        await self._storage.ensure_ready()
        await self._check(request)
        source = request.source
        scope = source.scope if isinstance(source, ScopeBatchSource) else request.scope
        plan = (
            await reviewed_plan(
                self._context,
                self._starts,
                request,
                source,
                source_inputs=self._source_inputs,
                visibility=self._visibility,
            )
            if isinstance(source, PlanBatchSource)
            else None
        )
        if plan is not None and len(plan.units) > self._policy.maximum_items_per_batch:
            raise DmwError(ErrorCode.INVALID_VALUE, "The plan has too many units.")
        if plan is None and scope is None:
            raise DmwError(ErrorCode.INVALID_VALUE, "Choose a scope or plan source.")
        resolved = (
            await self._resolve(request.corpus_version, scope)
            if scope is not None and plan is None
            else None
        )
        if resolved is not None and not resolved.units:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "The scope names no document or segment.",
                details={"field": "scope"},
            )
        if resolved is not None and not await self.takes_units(
            request.project_id,
            request.workflow,
            request.content_version,
            request.corpus_version,
            resolved,
            reader=request.actor,
        ):
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "The Workflow can't take each of the scope's units as its Run's subject.",
                details={"field": "scope"},
            )
        now = self._context.now()
        batch = await self._storage.batches.insert(
            StoredBatch(
                batch_id=BatchId.generate().value,
                project_id=request.project_id.value,
                title=request.title,
                created_by=request.actor.value,
                creation_key=request.client_key,
                created_at=now,
                connector_id=request.connector_id.value,
                workflow=str(request.workflow),
                content_version=str(request.content_version),
                corpus_version=str(request.corpus_version),
                scope=scope_document(scope) if scope is not None and plan is None else None,
                plan_source=source if isinstance(source, PlanBatchSource) else None,
                plan=plan,
                pilot=request.pilot.value if request.pilot is not None else None,
                child_inputs=dict(request.child_inputs),
                scope_digest=plan.scope_digest if plan else resolved.digest if resolved else "",
                unit_count=len(plan.units) if plan else len(resolved.units) if resolved else 0,
                settings=request.settings.model_dump(mode="json"),
                thread_settings=request.thread_settings.model_dump(mode="json"),
                state=BatchState.PLANNED,
                pause_reason=None,
                held_until=None,
                revision=1,
                started_at=None,
                finished_at=None,
                updated_at=now,
            )
        )
        await self.ensure_items(batch, resolved)
        return batch

    async def ensure_items(self, batch: BatchRecord, resolved: ResolvedScope | None = None) -> None:
        """Write the items a crash left unwritten; the scope must still resolve the same."""
        if await self._storage.items.count(batch.batch_id) >= batch.unit_count:
            return
        if batch.plan is not None:
            await self._plan_items(batch)
            return
        if resolved is None:
            if batch.scope is None:
                raise DmwError(ErrorCode.INTERNAL_ERROR, "A scope batch has no scope.")
            resolved = await self._resolve(
                CollectionVersionRef.parse(batch.corpus_version), batch.scope
            )
        if resolved.digest != batch.scope_digest:
            raise DmwError(
                ErrorCode.INTERNAL_ERROR,
                "A batch's scope resolves to other units than when it was planned.",
                details={"batch_id": str(batch.batch_id)},
            )
        now = self._context.now()
        for index, unit in enumerate(resolved.units):
            await self._storage.items.insert(
                StoredItem(
                    record_id=BatchItemKey(batch_id=batch.batch_id, index=index).record_id,
                    batch_id=batch.batch_id.value,
                    index=index,
                    unit=unit.reference,
                    document_key=unit.document_key,
                    segment_path=unit.segment_path,
                    state=BatchItemState.PENDING,
                    attempt=1,
                    thread_id=None,
                    earlier_attempts=[],
                    problem=None,
                    turns=[],
                    usage=NO_USAGE,
                    earlier_usage=NO_USAGE,
                    automatic_requeues=0,
                    chunk=None,
                    started_at=None,
                    finished_at=None,
                    revision=1,
                    updated_at=now,
                )
            )

    async def _plan_items(self, batch: BatchRecord) -> None:
        plan = batch.plan
        if plan is None:
            raise DmwError(ErrorCode.INTERNAL_ERROR, "A plan unit has no plan.")
        now = self._context.now()
        for index, unit in enumerate(plan.units):
            heads = tuple(vita.head for vita in unit.vitae)
            await self._storage.items.insert(
                StoredItem(
                    record_id=BatchItemKey(batch_id=batch.batch_id, index=index).record_id,
                    batch_id=batch.batch_id.value,
                    index=index,
                    unit=heads[0],
                    plan_unit=unit,
                    plan_digest=plan.plan_digest,
                    heads=heads,
                    document_key=unit.unit,
                    segment_path=None,
                    state=BatchItemState.PENDING,
                    attempt=1,
                    thread_id=None,
                    earlier_attempts=[],
                    problem=None,
                    turns=[],
                    usage=NO_USAGE,
                    earlier_usage=NO_USAGE,
                    automatic_requeues=0,
                    chunk=None,
                    started_at=None,
                    finished_at=None,
                    revision=1,
                    updated_at=now,
                )
            )

    async def check_startable(self, batch: BatchRecord) -> None:
        """Starting a planned batch is new work: `item_retired` or `item_withdrawn` if its
        Workflow runs such an item. Once started, the batch runs as one job, so a later
        retirement lets its remaining items run (PG-6, Q-99 decided (c)). Its starter must
        still hold what its Workflow needs, as at its plan."""
        workflow = VersionRef.parse(batch.workflow)
        await self._starts.check_workflow_lifecycle(
            workflow, batch.content_version, scope=RunScope.NEW_WORK
        )
        outline = await self._context.outlines.outline(str(workflow), batch.content_version)
        await self._starts.admission.require_start(batch.project_id, outline, batch.created_by)

    async def _check(self, request: BatchRequest) -> None:
        starts = self._starts
        await starts.check_bindings(
            request.project_id,
            ThreadBindings(
                content_version=str(request.content_version),
                corpus_version=str(request.corpus_version),
                subject=None,
            ),
            reader=request.actor,
        )
        await starts.check_references(
            request.project_id, request.workflow, settings=request.thread_settings
        )
        content_version = str(request.content_version)
        await starts.check_workflow_lifecycle(
            request.workflow, content_version, scope=RunScope.NEW_WORK
        )
        outline = await self._context.outlines.outline(str(request.workflow), content_version)
        # Its items run as its starter, so the batch is refused as one of them would be.
        await starts.admission.require_start(request.project_id, outline, request.actor)
        if outline is None:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "A batch runs a Workflow.",
                details={"field": "workflow"},
            )
        check_preamble_method(request.thread_settings.history_preamble)
        if not request.thread_settings.routes_for(None) and not request.thread_settings.step_routes:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "Choose the route the batch's agent steps run on.",
                details={"field": "thread_settings.route"},
            )
        report = await self._context.storage.reports.find(request.connector_id)
        if report is None or report.user_id != request.actor.value:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "A batch runs on one of your connectors that has reported to this server.",
                details={"resource_kind": "connector", "connector_id": str(request.connector_id)},
            )
        # Its turns are refused on a PC without the profile (`sessions.py`), so the batch is.
        profile = request.thread_settings.permission_profile
        profiles = report.capability_report().permission_profiles
        if all(reported.name != profile for reported in profiles):
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "The chosen PC has no permission profile of this name.",
                details={"field": "thread_settings.permission_profile"},
            )
        require_offered_permission_mode(None, request.thread_settings, report.capability_report())

    async def _resolve(
        self, corpus_version: CollectionVersionRef, scope: SourceScope
    ) -> ResolvedScope:
        return await self._context.content.source_scopes.resolve(
            corpus_version, scope, maximum_units=self._policy.maximum_items_per_batch
        )
