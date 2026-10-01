"""Exact, owner-scoped CQ source snapshots and saved decision lineage."""

from __future__ import annotations

from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    ResourceNotFound,
)

from typing import TYPE_CHECKING
from collections.abc import Iterator

from pydantic import ValidationError

from datamodel_workflow.core.content_hash import json_sha256, utf8_sha256
from ...generation.stages.modelling import CQProposal, PlanProposal
from datamodel_workflow.core.text_references import DocumentRef
from ..modelling_drafts import (
    draft_evidence_documents,
    load_saved_modelling_draft,
    verified_reusable_stage,
)
from ..context_models import (
    CQQuestionCollection,
    CQResolvedSource,
    ResolvedDraftCQSource,
    ResolvedArtifactCQSource,
    ResolvedIntentCQSource,
    ResolvedCatalogueCQSource,
    ResolvedDecisionCQSource,
    ResolvedThreadDecisionCQSource,
)
from datamodel_workflow.threads.models import ModellingDraftRef
from datamodel_workflow.core.scopes import ThreadScope
from ..prepared import CheckFrozenSources
from ..repository import ThreadConflict
from ..records import CQDecisionItem, ThreadRecord
from ..saved_artifacts import load_saved_artifact
from .catalogue import CatalogueReader, PinnedCQCatalogue, catalogue_snapshot
from .contracts import (
    CQSource,
    CQSourceSelection,
    CatalogueCQSource,
    DecisionCQSource,
    DraftCQSource,
    SavedArtifactCQSource,
    IntentCQSource,
    ThreadDecisionCQSource,
)

if TYPE_CHECKING:
    from ..service import ThreadService


def source_selector(snapshot: CQResolvedSource) -> CQSource:
    """Recover only the typed identity used to select an immutable snapshot."""
    if isinstance(snapshot, ResolvedDraftCQSource):
        return DraftCQSource(
            kind="draft",
            item_id=snapshot.item_id,
            revision=snapshot.revision,
            stage_id=snapshot.stage_id,
        )
    if isinstance(snapshot, ResolvedArtifactCQSource):
        return SavedArtifactCQSource(kind="saved_artifact", selector=snapshot.selector)
    if isinstance(snapshot, ResolvedIntentCQSource):
        return IntentCQSource(kind="intent", item_id=snapshot.item_id)
    if isinstance(snapshot, ResolvedCatalogueCQSource):
        return CatalogueCQSource(
            kind="catalogue",
            closure_sha256=snapshot.closure_sha256,
            module_id=snapshot.module_id,
            cq_id=snapshot.cq_id,
        )
    if isinstance(snapshot, ResolvedThreadDecisionCQSource):
        return ThreadDecisionCQSource(
            kind="thread_decision",
            thread_id=snapshot.thread_id,
            item_id=snapshot.item_id,
        )
    return DecisionCQSource(kind="decision", item_id=snapshot.item_id)


def _question_collection(proposal: CQProposal | PlanProposal) -> CQQuestionCollection:
    """Keep question semantics while excluding model plans and executable queries."""
    return CQQuestionCollection(
        questions=proposal.questions, unresolved=proposal.unresolved
    )


class _SourceResolver:
    def __init__(
        self,
        service: ThreadService,
        thread_id: str,
        scope: ThreadScope,
        branch: str,
        check_frozen_sources: CheckFrozenSources | None,
        catalogue_reader: CatalogueReader | None,
    ) -> None:
        self.service = service
        self.thread_id = thread_id
        self.scope = scope
        self.branch = branch
        self.check_frozen_sources = check_frozen_sources
        self.catalogue_reader = catalogue_reader
        self.authorized: dict[str, ThreadRecord] = {}
        self.items: dict[tuple[str, str], CQDecisionItem] = {}
        self.leaves: dict[
            tuple[
                str,
                DraftCQSource
                | SavedArtifactCQSource
                | IntentCQSource
                | CatalogueCQSource,
            ],
            tuple[CQResolvedSource, tuple[DocumentRef, ...]],
        ] = {}
        self.catalogues: dict[tuple[str, str], PinnedCQCatalogue] = {}
        self.verified: set[tuple[str, str]] = set()
        self.references: dict[DocumentRef, None] = {}

    async def authorized_thread(self, thread_id: str) -> ThreadRecord:
        if thread_id in self.authorized:
            return self.authorized[thread_id]
        if thread_id != self.thread_id:
            await self.service.repository.recover_item(thread_id, self.scope)
        thread = await self.service.repository.get(thread_id, self.scope)
        if thread.task != "datamodel" or thread.branch != self.branch:
            raise ThreadConflict(
                "selected CQ source differs from task or branch", thread
            )
        self.authorized[thread_id] = thread
        return thread

    @staticmethod
    def decision_identity(
        source: DecisionCQSource | ThreadDecisionCQSource,
        child_thread_id: str,
    ) -> tuple[str, str]:
        if isinstance(source, ThreadDecisionCQSource):
            if source.thread_id == child_thread_id:
                raise InvalidRequest(
                    "use the local decision source for this thread",
                    code="cq.source.local_decision_required",
                )
            return source.thread_id, source.item_id
        return child_thread_id, source.item_id

    async def decision(self, thread_id: str, item_id: str) -> CQDecisionItem:
        thread = await self.authorized_thread(thread_id)
        identity = (thread_id, item_id)
        if identity not in self.items:
            item = await self.service.repository.item_for(thread, item_id)
            if item is None or item.type != "cq_decision":
                raise ResourceNotFound("selected CQ decision not found in its thread")
            if item.thread_id != thread_id:
                raise IntegrityViolation(
                    "saved CQ decision is outside the selected thread"
                )
            self.items[identity] = item
        return self.items[identity]

    def add_references(self, references: tuple[DocumentRef, ...]) -> None:
        self.references.update(dict.fromkeys(references))

    async def draft(
        self,
        source: DraftCQSource,
        thread_id: str,
    ) -> tuple[CQResolvedSource, tuple[DocumentRef, ...]]:
        key = (thread_id, source)
        if key in self.leaves:
            return self.leaves[key]
        await self.authorized_thread(thread_id)
        loaded = await load_saved_modelling_draft(
            self.service.repository,
            self.scope,
            ModellingDraftRef(
                model_thread_id=thread_id,
                draft_item_id=source.item_id,
                draft_revision=source.revision,
            ),
            self.branch,
            check_frozen_sources=self.check_frozen_sources,
        )
        prepared, output = loaded.prepared, loaded.output
        stage = verified_reusable_stage(
            prepared, output, source.stage_id, expected_kinds={"cq", "plan"}
        ).stage
        if not isinstance(stage.proposal, (CQProposal, PlanProposal)):
            raise InvalidRequest(
                "select a valid CQ or plan stage from this saved draft",
                code="cq.source.stage_invalid",
            )
        proposal = stage.proposal
        collection = _question_collection(proposal)
        if stage.proposal_kind not in {"cq", "plan"}:
            raise IntegrityViolation("verified question stage has an unexpected kind")
        snapshot = ResolvedDraftCQSource(
            kind="draft",
            item_id=source.item_id,
            revision=source.revision,
            stage_id=source.stage_id,
            collection=collection,
            source_sha256=json_sha256(collection.model_dump(mode="json")),
            attempt_item_id=loaded.draft.body.attempt_id,
            input_sha256=output.input_sha256,
            prompt_sha256=output.prompt_sha256,
            proposal_kind=stage.proposal_kind,
        )
        result = (snapshot, draft_evidence_documents(prepared, output))
        self.leaves[key] = result
        return result

    async def artifact(
        self,
        source: SavedArtifactCQSource,
    ) -> tuple[CQResolvedSource, tuple[DocumentRef, ...]]:
        """Project questions from the shared verified producer without inheriting approval."""
        key = (source.selector.thread_id, source)
        if key in self.leaves:
            return self.leaves[key]
        await self.authorized_thread(source.selector.thread_id)
        loaded = await load_saved_artifact(
            self.service.repository,
            self.scope,
            branch=self.branch,
            selector=source.selector,
            expected_kinds=frozenset({"cqs", "plan"}),
            check_frozen_sources=self.check_frozen_sources,
        )
        proposal = loaded.proposal
        if not isinstance(proposal, (CQProposal, PlanProposal)):
            raise IntegrityViolation(
                "verified question artifact has an unexpected proposal type"
            )
        collection = _question_collection(proposal)
        if loaded.kind not in {"cqs", "plan"}:
            raise IntegrityViolation(
                "verified question artifact has an unexpected kind"
            )
        snapshot = ResolvedArtifactCQSource(
            kind="saved_artifact",
            selector=source.selector,
            collection=collection,
            source_sha256=json_sha256(collection.model_dump(mode="json")),
            origin=loaded.origin,
            input_sha256=loaded.prepared.input_sha256,
            prompt_sha256=loaded.prepared.prompt_sha256,
            proposal_kind=loaded.kind,
        )
        result = (snapshot, loaded.evidence_documents)
        self.leaves[key] = result
        return result

    async def intent(
        self,
        source: IntentCQSource,
        thread_id: str,
    ) -> tuple[CQResolvedSource, tuple[DocumentRef, ...]]:
        key = (thread_id, source)
        if key in self.leaves:
            return self.leaves[key]
        thread = await self.authorized_thread(thread_id)
        if source.item_id != f"{thread_id}:initial":
            raise InvalidRequest(
                "select the saved initial intent", code="cq.source.intent_invalid"
            )
        item = await self.service.repository.item_for(thread, source.item_id)
        if item is None or item.type != "user_message":
            raise ResourceNotFound("saved initial intent not found in this thread")
        text = item.body.text
        snapshot = ResolvedIntentCQSource(
            kind="intent",
            item_id=source.item_id,
            collection=CQQuestionCollection(),
            source_sha256=utf8_sha256(text),
            intent_text=text,
            intent_sequence=item.sequence,
        )
        result: tuple[CQResolvedSource, tuple[DocumentRef, ...]] = (snapshot, ())
        self.leaves[key] = result
        return result

    async def catalogue(
        self,
        source: CatalogueCQSource,
    ) -> tuple[CQResolvedSource, tuple[DocumentRef, ...]]:
        key = (self.thread_id, source)
        if key in self.leaves:
            return self.leaves[key]
        if self.catalogue_reader is None:
            raise RuntimeError("pinned CQ catalogue reader is unavailable")
        catalogue_key = (source.closure_sha256, source.module_id)
        if catalogue_key not in self.catalogues:
            self.catalogues[catalogue_key] = await self.catalogue_reader(
                source.closure_sha256,
                (source.module_id,),
            )
        result: tuple[CQResolvedSource, tuple[DocumentRef, ...]] = (
            catalogue_snapshot(self.catalogues[catalogue_key], source),
            (),
        )
        self.leaves[key] = result
        return result

    async def selected(
        self,
        source: CQSource,
    ) -> CQResolvedSource:
        if isinstance(source, DraftCQSource):
            snapshot, references = await self.draft(source, self.thread_id)
            self.add_references(references)
            return snapshot
        if isinstance(source, SavedArtifactCQSource):
            snapshot, references = await self.artifact(source)
            self.add_references(references)
            return snapshot
        if isinstance(source, IntentCQSource):
            snapshot, _ = await self.intent(source, self.thread_id)
            return snapshot
        if isinstance(source, CatalogueCQSource):
            snapshot, _ = await self.catalogue(source)
            return snapshot
        source_thread_id, item_id = self.decision_identity(source, self.thread_id)
        item = await self.decision(source_thread_id, item_id)
        await self.lineage(item)
        return self._decision_snapshot(source, item)

    @staticmethod
    def _decision_snapshot(
        source: DecisionCQSource | ThreadDecisionCQSource,
        item: CQDecisionItem,
    ) -> ResolvedDecisionCQSource | ResolvedThreadDecisionCQSource:
        collection = item.body.result
        digest = json_sha256(collection.model_dump(mode="json"))
        if isinstance(source, ThreadDecisionCQSource):
            return ResolvedThreadDecisionCQSource(
                kind="thread_decision",
                thread_id=source.thread_id,
                item_id=source.item_id,
                collection=collection,
                source_sha256=digest,
                source_decision_sha256=item.body.result_sha256,
            )
        return ResolvedDecisionCQSource(
            kind="decision",
            item_id=source.item_id,
            collection=collection,
            source_sha256=digest,
            source_decision_sha256=item.body.result_sha256,
        )

    async def _check_snapshot(
        self,
        snapshot: CQResolvedSource,
        child: CQDecisionItem,
    ) -> CQDecisionItem | None:
        try:
            source = source_selector(snapshot)
            child_thread_id = child.thread_id
            parent = None
            expected: CQResolvedSource
            if isinstance(source, (DecisionCQSource, ThreadDecisionCQSource)):
                source_thread_id, item_id = self.decision_identity(
                    source, child_thread_id
                )
                parent = await self.decision(source_thread_id, item_id)
                if (
                    source_thread_id == child_thread_id
                    and parent.sequence >= child.sequence
                ):
                    raise IntegrityViolation(
                        "saved CQ decision source must predate its decision"
                    )
                expected = self._decision_snapshot(source, parent)
            elif isinstance(source, DraftCQSource):
                expected, references = await self.draft(source, child_thread_id)
                self.add_references(references)
            elif isinstance(source, SavedArtifactCQSource):
                expected, references = await self.artifact(source)
                self.add_references(references)
            elif isinstance(source, IntentCQSource):
                expected, _ = await self.intent(source, child_thread_id)
            else:
                expected, _ = await self.catalogue(source)
            if snapshot != expected:
                raise IntegrityViolation(
                    "saved CQ decision source differs from its lineage"
                )
            return parent
        except (ValidationError, InvalidRequest, ResourceNotFound):
            raise IntegrityViolation(
                "saved CQ decision source could not be verified"
            ) from None

    @staticmethod
    def _node_sources(item: CQDecisionItem) -> tuple[CQResolvedSource, ...]:
        """Validate one saved node; each incoming edge is checked separately."""
        body = item.body
        if json_sha256(body.result.model_dump(mode="json")) != body.result_sha256:
            raise IntegrityViolation("saved CQ decision result differs from its hash")
        sources = body.sources
        request = body.request
        if len(sources) != len(request.source_selections) or any(
            source_selector(snapshot) != selection.source
            for snapshot, selection in zip(
                sources, request.source_selections, strict=True
            )
        ):
            raise IntegrityViolation(
                "saved CQ decision sources differ from its recorded request"
            )
        return sources

    async def lineage(self, item: CQDecisionItem) -> None:
        """Check every edge and traverse each immutable node once, detecting cycles."""
        identity = (item.thread_id, item.item_id)
        if identity in self.verified:
            return
        active = {identity}
        stack: list[tuple[CQDecisionItem, Iterator[CQResolvedSource]]] = [
            (item, iter(self._node_sources(item))),
        ]
        while stack:
            child, sources = stack[-1]
            try:
                snapshot = next(sources)
            except StopIteration:
                completed = stack.pop()[0]
                completed_identity = (completed.thread_id, completed.item_id)
                active.remove(completed_identity)
                self.verified.add(completed_identity)
                continue
            parent = await self._check_snapshot(snapshot, child)
            if parent is None:
                continue
            parent_identity = (parent.thread_id, parent.item_id)
            if parent_identity in active:
                raise IntegrityViolation("saved CQ decision lineage contains a cycle")
            if parent_identity in self.verified:
                continue
            active.add(parent_identity)
            stack.append((parent, iter(self._node_sources(parent))))


async def resolve_cq_sources(
    service: ThreadService,
    thread_id: str,
    scope: ThreadScope,
    branch: str,
    selections: tuple[CQSourceSelection, ...],
    check_frozen_sources: CheckFrozenSources | None,
    catalogue_reader: CatalogueReader | None = None,
) -> tuple[CQResolvedSource, ...]:
    """Resolve ordered new-decision sources and recheck their shared ancestry."""
    resolver = _SourceResolver(
        service,
        thread_id,
        scope,
        branch,
        check_frozen_sources,
        catalogue_reader,
    )
    await resolver.authorized_thread(thread_id)
    snapshots: list[CQResolvedSource] = []
    for selection in selections:
        snapshots.append(await resolver.selected(selection.source))
    return tuple(snapshots)


async def require_cq_decision_lineage(
    service: ThreadService,
    thread_id: str,
    scope: ThreadScope,
    branch: str,
    item: CQDecisionItem,
    check_frozen_sources: CheckFrozenSources | None,
    catalogue_reader: CatalogueReader | None = None,
) -> tuple[DocumentRef, ...]:
    """Recheck each exact source reachable from a saved decision before reuse."""
    resolver = _SourceResolver(
        service,
        thread_id,
        scope,
        branch,
        check_frozen_sources,
        catalogue_reader,
    )
    await resolver.authorized_thread(thread_id)
    if item.thread_id != thread_id or item.type != "cq_decision":
        raise IntegrityViolation("saved CQ decision is outside the selected thread")
    await resolver.lineage(item)
    return tuple(resolver.references)
