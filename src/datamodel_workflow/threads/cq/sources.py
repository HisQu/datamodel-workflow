"""Exact, owner-scoped CQ source snapshots and saved decision lineage."""

from __future__ import annotations

from ...errors import IntegrityViolation, InvalidRequest, ResourceNotFound, stored_data_errors

from typing import TYPE_CHECKING, Any, Iterator

from pydantic import ValidationError

from ...content_hash import json_sha256, utf8_sha256
from ...generation.stages.modelling import CQProposal, PlanProposal
from ...text_references import DocumentRef
from ..modelling_drafts import draft_evidence_documents, load_saved_modelling_draft, verified_reusable_stage
from ..models import ModellingDraftRef, ThreadScope
from ..prepared import CheckFrozenSources
from ..repository import ThreadConflict
from ..records import ThreadItemRecord, ThreadRecord
from ..saved_artifacts import load_saved_artifact
from .catalogue import CatalogueReader, PinnedCQCatalogue, catalogue_snapshot
from .contracts import (
    CQSource, CQSourceSelection, CatalogueCQSource, recorded_decision_request,
    DecisionCQSource, DraftCQSource, SavedArtifactCQSource, IntentCQSource, ThreadDecisionCQSource,
    decision_sources,
)

if TYPE_CHECKING:
    from ..service import ThreadService


def _selector_fields(snapshot: dict[str, Any], *fields: str) -> dict[str, Any]:
    try:
        return {field: snapshot[field] for field in fields}
    except KeyError as error:
        raise IntegrityViolation("saved CQ decision source identity is incomplete") from error


def _question_collection(proposal: CQProposal | PlanProposal) -> dict[str, Any]:
    """Keep question semantics while excluding model plans and executable queries."""
    return {
        "questions": [question.model_dump(mode="json") for question in proposal.questions],
        "unresolved": list(proposal.unresolved),
    }


class _SourceResolver:
    def __init__(
        self, service: ThreadService, thread_id: str, scope: ThreadScope, branch: str,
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
        self.items: dict[tuple[str, str], ThreadItemRecord] = {}
        self.leaves: dict[
            tuple[str, DraftCQSource | SavedArtifactCQSource | IntentCQSource | CatalogueCQSource],
            tuple[dict[str, Any], tuple[DocumentRef, ...]],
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
            raise ThreadConflict("selected CQ source differs from task or branch", thread)
        self.authorized[thread_id] = thread
        return thread

    @staticmethod
    def decision_identity(
        source: DecisionCQSource | ThreadDecisionCQSource, child_thread_id: str,
    ) -> tuple[str, str]:
        if isinstance(source, ThreadDecisionCQSource):
            if source.thread_id == child_thread_id:
                raise InvalidRequest("use the local decision source for this thread", code="cq.source.local_decision_required")
            return source.thread_id, source.item_id
        return child_thread_id, source.item_id

    async def decision(self, thread_id: str, item_id: str) -> ThreadItemRecord:
        thread = await self.authorized_thread(thread_id)
        identity = (thread_id, item_id)
        if identity not in self.items:
            item = await self.service.repository.item_for(thread, item_id)
            if item is None or item.type != "cq_decision":
                raise ResourceNotFound("selected CQ decision not found in its thread")
            if item.thread_id != thread_id:
                raise IntegrityViolation("saved CQ decision is outside the selected thread")
            self.items[identity] = item
        return self.items[identity]

    def add_references(self, references: tuple[DocumentRef, ...]) -> None:
        self.references.update(dict.fromkeys(references))

    async def draft(
        self, source: DraftCQSource, thread_id: str,
    ) -> tuple[dict[str, Any], tuple[DocumentRef, ...]]:
        key = (thread_id, source)
        if key in self.leaves:
            return self.leaves[key]
        await self.authorized_thread(thread_id)
        loaded = await load_saved_modelling_draft(
            self.service.repository, self.scope, ModellingDraftRef(
                model_thread_id=thread_id, draft_item_id=source.item_id,
                draft_revision=source.revision,
            ), self.branch, check_frozen_sources=self.check_frozen_sources,
        )
        prepared, output = loaded.prepared, loaded.output
        stage = verified_reusable_stage(prepared, output, source.stage_id, expected_kinds={"cq", "plan"}).stage
        if not isinstance(stage.proposal, (CQProposal, PlanProposal)):
            raise InvalidRequest("select a valid CQ or plan stage from this saved draft", code="cq.source.stage_invalid")
        proposal = stage.proposal
        collection = _question_collection(proposal)
        snapshot = {
            **source.model_dump(mode="json"), "collection": collection,
            "source_sha256": json_sha256(collection),
            "attempt_item_id": loaded.draft.body["attempt_id"],
            "input_sha256": output.input_sha256,
            "prompt_sha256": output.prompt_sha256,
            "proposal_kind": stage.proposal_kind,
        }
        result = (snapshot, draft_evidence_documents(prepared, output))
        self.leaves[key] = result
        return result

    async def artifact(
        self, source: SavedArtifactCQSource,
    ) -> tuple[dict[str, Any], tuple[DocumentRef, ...]]:
        """Project questions from the shared verified producer without inheriting approval."""
        key = (source.selector.thread_id, source)
        if key in self.leaves:
            return self.leaves[key]
        await self.authorized_thread(source.selector.thread_id)
        loaded = await load_saved_artifact(
            self.service.repository, self.scope, branch=self.branch,
            selector=source.selector, expected_kinds=frozenset({"cqs", "plan"}),
            check_frozen_sources=self.check_frozen_sources,
        )
        proposal = loaded.proposal
        if not isinstance(proposal, (CQProposal, PlanProposal)):
            raise IntegrityViolation("verified question artifact has an unexpected proposal type")
        collection = _question_collection(proposal)
        result = ({
            **source.model_dump(mode="json"), "collection": collection,
            "source_sha256": json_sha256(collection),
            "origin": loaded.origin.model_dump(mode="json"),
            "input_sha256": loaded.prepared.input_sha256,
            "prompt_sha256": loaded.prepared.prompt_sha256,
            "proposal_kind": loaded.kind,
        }, loaded.evidence_documents)
        self.leaves[key] = result
        return result

    async def intent(
        self, source: IntentCQSource, thread_id: str,
    ) -> tuple[dict[str, Any], tuple[DocumentRef, ...]]:
        key = (thread_id, source)
        if key in self.leaves:
            return self.leaves[key]
        thread = await self.authorized_thread(thread_id)
        if source.item_id != f"{thread_id}:initial":
            raise InvalidRequest("select the saved initial intent", code="cq.source.intent_invalid")
        item = await self.service.repository.item_for(thread, source.item_id)
        if item is None or item.type != "user_message":
            raise ResourceNotFound("saved initial intent not found in this thread")
        text = item.body["text"]
        snapshot = {
            **source.model_dump(mode="json"),
            "collection": {"questions": [], "unresolved": []},
            "source_sha256": utf8_sha256(text),
            "intent_text": text, "intent_sequence": item.sequence,
        }
        result: tuple[dict[str, Any], tuple[DocumentRef, ...]] = (snapshot, ())
        self.leaves[key] = result
        return result

    async def catalogue(
        self, source: CatalogueCQSource,
    ) -> tuple[dict[str, Any], tuple[DocumentRef, ...]]:
        key = (self.thread_id, source)
        if key in self.leaves:
            return self.leaves[key]
        if self.catalogue_reader is None:
            raise RuntimeError("pinned CQ catalogue reader is unavailable")
        catalogue_key = (source.closure_sha256, source.module_id)
        if catalogue_key not in self.catalogues:
            self.catalogues[catalogue_key] = await self.catalogue_reader(
                source.closure_sha256, (source.module_id,),
            )
        result: tuple[dict[str, Any], tuple[DocumentRef, ...]] = (
            catalogue_snapshot(self.catalogues[catalogue_key], source), (),
        )
        self.leaves[key] = result
        return result

    async def selected(
        self, source: CQSource,
    ) -> dict[str, Any]:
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
        collection = item.body["result"]
        return {
            **source.model_dump(mode="json"), "collection": collection,
            "source_sha256": json_sha256(collection),
            "source_decision_sha256": item.body["result_sha256"],
        }

    async def _check_snapshot(
        self, snapshot: dict[str, Any], child: ThreadItemRecord,
    ) -> ThreadItemRecord | None:
        try:
            kind = snapshot.get("kind")
            child_thread_id = child.thread_id
            if kind in {"decision", "thread_decision"}:
                decision_source = (
                    DecisionCQSource.model_validate(_selector_fields(
                        snapshot, "kind", "item_id",
                    )) if kind == "decision" else
                    ThreadDecisionCQSource.model_validate(_selector_fields(
                        snapshot, "kind", "thread_id", "item_id",
                    ))
                )
                source_thread_id, item_id = self.decision_identity(
                    decision_source, child_thread_id,
                )
                parent = await self.decision(source_thread_id, item_id)
                if source_thread_id == child_thread_id and parent.sequence >= child.sequence:
                    raise IntegrityViolation("saved CQ decision source must predate its decision")
                collection = parent.body["result"]
                expected = {
                    **decision_source.model_dump(mode="json"), "collection": collection,
                    "source_sha256": json_sha256(collection),
                    "source_decision_sha256": parent.body["result_sha256"],
                }
            elif kind == "draft":
                draft_source = DraftCQSource.model_validate(_selector_fields(
                    snapshot, "kind", "item_id", "revision", "stage_id",
                ))
                expected, references = await self.draft(draft_source, child_thread_id)
                self.add_references(references)
                parent = None
            elif kind == "saved_artifact":
                artifact_source = SavedArtifactCQSource.model_validate(_selector_fields(
                    snapshot, "kind", "selector",
                ))
                expected, references = await self.artifact(artifact_source)
                self.add_references(references)
                parent = None
            elif kind == "intent":
                intent_source = IntentCQSource.model_validate(_selector_fields(
                    snapshot, "kind", "item_id",
                ))
                expected, _ = await self.intent(intent_source, child_thread_id)
                parent = None
            elif kind == "catalogue":
                catalogue_source = CatalogueCQSource.model_validate(_selector_fields(
                    snapshot, "kind", "closure_sha256", "module_id", "cq_id",
                ))
                expected, _ = await self.catalogue(catalogue_source)
                parent = None
            else:
                raise IntegrityViolation("saved CQ decision source has an unknown kind")
            if snapshot != expected:
                raise IntegrityViolation("saved CQ decision source differs from its lineage")
            return parent
        except (ValidationError, InvalidRequest, ResourceNotFound):
            raise IntegrityViolation("saved CQ decision source could not be verified") from None

    @staticmethod
    def _node_sources(item: ThreadItemRecord) -> tuple[dict[str, Any], ...]:
        """Validate one saved node; each incoming edge is checked separately."""
        with stored_data_errors():
            body = item.body
            if json_sha256(body["result"]) != body["result_sha256"]:
                raise IntegrityViolation("saved CQ decision result differs from its hash")
            sources = decision_sources(body)
            request = recorded_decision_request(body["request"])
            if (len(sources) != len(request.source_selections) or any(
                any(snapshot.get(key) != value for key, value in
                    selection.source.model_dump(mode="json").items())
                for snapshot, selection in zip(sources, request.source_selections)
            )):
                raise IntegrityViolation("saved CQ decision sources differ from its recorded request")
            return sources

    async def lineage(self, item: ThreadItemRecord) -> None:
        """Check every edge and traverse each immutable node once, detecting cycles."""
        identity = (item.thread_id, item.item_id)
        if identity in self.verified:
            return
        active = {identity}
        stack: list[tuple[ThreadItemRecord, Iterator[dict[str, Any]]]] = [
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
    service: ThreadService, thread_id: str, scope: ThreadScope, branch: str,
    selections: tuple[CQSourceSelection, ...],
    check_frozen_sources: CheckFrozenSources | None,
    catalogue_reader: CatalogueReader | None = None,
) -> tuple[dict[str, Any], ...]:
    """Resolve ordered new-decision sources and recheck their shared ancestry."""
    resolver = _SourceResolver(
        service, thread_id, scope, branch, check_frozen_sources, catalogue_reader,
    )
    await resolver.authorized_thread(thread_id)
    snapshots: list[dict[str, Any]] = []
    for selection in selections:
        snapshots.append(await resolver.selected(selection.source))
    return tuple(snapshots)


async def require_cq_decision_lineage(
    service: ThreadService, thread_id: str, scope: ThreadScope, branch: str,
    item: ThreadItemRecord, check_frozen_sources: CheckFrozenSources | None,
    catalogue_reader: CatalogueReader | None = None,
) -> tuple[DocumentRef, ...]:
    """Recheck each exact source reachable from a saved decision before reuse."""
    resolver = _SourceResolver(
        service, thread_id, scope, branch, check_frozen_sources, catalogue_reader,
    )
    await resolver.authorized_thread(thread_id)
    if item.thread_id != thread_id or item.type != "cq_decision":
        raise IntegrityViolation("saved CQ decision is outside the selected thread")
    await resolver.lineage(item)
    return tuple(resolver.references)
