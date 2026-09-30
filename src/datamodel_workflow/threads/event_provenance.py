"""Read recorded annotation, extraction and CQ facts through their existing owners."""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel, ConfigDict
from rdflib import Graph, URIRef
from rdflib.namespace import PROV, RDF

from ..assertion_provenance import RecordedAssertionArtifact, emit_assertion_provenance
from ..content_hash import json_sha256, utf8_sha256
from ..connections.receipts import SubmissionReceipt
from ..corpus.mapping import MappingRecipe
from ..datamodel_snapshots.models import PinnedSource, git_blob_sha
from ..errors import IntegrityViolation, InvalidRequest, ResourceNotFound, stored_data_errors
from ..extraction.candidate import extraction_candidate_sha256, mapping_candidate_sha256
from ..extraction.models import ExtractionProposal
from ..extraction.prepared import extraction_input_sha256
from ..generation.context import AnnotationDraft, CompletionSelection, GenerationTurn, SourceSection, _require_sections
from ..generation.prompts import PromptSource
from ..generation.saved_artifacts import SavedArtifactOrigin
from ..generation.stages.modelling import SourceDocument, parse_proposal
from ..projects.context import DatamodelSnapshotRef
from ..provenance import (
    RecordedEvent, associate_plan, document, emit_recorded_event, entity, requested_model,
    emit_submission_receipts, person, software_agent,
)
from ..rdf import RdfInput, canonical_rdf_input
from ..text_references import DocumentRef, TextSha256
from .cq.catalogue import CatalogueReader
from .cq.decisions import LoadedCQDecision, load_cq_decision_item
from .models import Draft, ModellingDraftRef, ThreadScope
from .prepared import CheckFrozenSources
from .provenance import saved_artifact_entity
from .records import ThreadItemRecord, ThreadRecord, stored_item
from .repository import ThreadRepository

if TYPE_CHECKING:
    from .service import ThreadService


class RecordedFacts(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore")


class RecordedAnnotationRun(RecordedFacts):
    document: DocumentRef
    header: SourceSection
    subentries: tuple[SourceSection, ...]
    snapshot: DatamodelSnapshotRef
    selection: CompletionSelection
    prompt_source: PromptSource
    prompt_sha256: TextSha256
    prompt_id: str


class RecordedExtractionCandidate(RecordedFacts):
    authority: Literal["draft"]
    prompt_source: PromptSource
    prompt_text: str
    prompt_sha256: TextSha256
    contract_sha256: TextSha256
    candidate_sha256: TextSha256
    resolved_prompt_sha256: TextSha256 | None = None
    model_draft: ModellingDraftRef | None = None


class RecordedExtractionRun(RecordedFacts):
    kind: Literal["extraction"]
    candidate: RecordedExtractionCandidate
    source: SourceDocument
    selection: CompletionSelection


class RecordedMappingCandidate(RecordedFacts):
    kind: Literal["mapping"]
    authority: Literal["draft"]
    contract_sha256: TextSha256
    recipe_sha256: TextSha256
    candidate_sha256: TextSha256
    recipe_source: PinnedSource | None = None


class RecordedMappingRun(RecordedFacts):
    kind: Literal["extraction"]
    candidate: RecordedMappingCandidate
    source: SourceDocument
    selection: None = None
    mapping_recipe: MappingRecipe


class RecordedAnnotationOutput(RecordedFacts):
    draft: AnnotationDraft | None
    turns: tuple[GenerationTurn, ...] = ()


class RecordedExtractionOutput(RecordedFacts):
    kind: Literal["extraction"]
    candidate_sha256: TextSha256
    run_input_sha256: TextSha256
    turns: tuple[GenerationTurn, ...]


class RecordedExtractionReview(RecordedFacts):
    draft_item_id: str
    draft_revision: int
    candidate_sha256: TextSha256
    run_input_sha256: TextSha256
    reviewer_id: str
    decision: Literal["reviewed", "changes_requested"]
    authority: Literal["draft"]
    release_authorized: Literal[False]


@dataclass(frozen=True)
class ThreadDraftEvents:
    thread: ThreadRecord
    drafts: tuple[ThreadItemRecord, ...]  # chosen revision, then explicit edit parents
    attempt: ThreadItemRecord
    reviews: tuple[ThreadItemRecord, ...] = ()
    submissions: tuple[SubmissionReceipt, ...] = ()


async def load_thread_draft_events(
    repository: ThreadRepository, scope: ThreadScope, thread_id: str,
    draft_item_id: str, revision: int,
) -> ThreadDraftEvents:
    await repository.recover_item(thread_id, scope)
    thread = await repository.get(thread_id, scope)
    if thread.task not in {"annotation", "extraction"}:
        raise InvalidRequest("select an annotation or extraction draft", code="thread.provenance.draft_kind")
    item = await repository.item_for(thread, draft_item_id)
    if item is None or item.type != "draft" or item.body["revision"] != revision:
        raise ResourceNotFound("selected draft not found")
    drafts: list[ThreadItemRecord] = []
    attempt_id = item.body["attempt_id"]
    while True:
        drafts.append(item)
        with stored_data_errors():
            draft = Draft.model_validate_json(json.dumps(item.body))
        edit = draft.human_annotation_edit
        if edit is None:
            break
        if thread.task != "annotation" or edit.editor_id != scope.owner_id:
            raise IntegrityViolation("annotation edit differs from its recorded owner or task")
        parent = await repository.item_for(thread, edit.parent_draft_item_id)
        if (parent is None or parent.type != "draft"
                or parent.body["attempt_id"] != attempt_id
                or parent.body["revision"] != edit.parent_draft_revision
                or edit.parent_draft_revision >= draft.revision
                or json_sha256(parent.body["content"]) != edit.parent_output_sha256):
            raise IntegrityViolation("annotation edit differs from its exact parent")
        item = parent
    attempt = await repository.item_for(thread, attempt_id)
    if attempt is None or attempt.type != "attempt":
        raise IntegrityViolation("selected draft has no recorded attempt")
    reviews = await repository.items.find({
        "thread_id": thread_id, "type": "extraction_review",
        "body.draft_item_id": draft_item_id, "body.draft_revision": revision,
    }).sort("sequence", 1).to_list(length=None) if thread.task == "extraction" else []
    submissions = await repository.submission_receipts(thread_id, scope, attempt_id)
    return ThreadDraftEvents(thread, tuple(drafts), attempt, tuple(stored_item(row) for row in reviews), submissions)


def _annotation_facts(history: ThreadDraftEvents) -> tuple[RecordedAnnotationRun, tuple[GenerationTurn, ...]]:
    raw = history.attempt.body["prepared"]
    if raw.get("kind", "annotation") != "annotation":
        raise IntegrityViolation("annotation draft refers to another workflow kind")
    prepared = RecordedAnnotationRun.model_validate_json(json.dumps(raw))
    _require_sections(prepared.document, "\n".join(
        section.text for section in (prepared.header, *prepared.subentries)
    ), (prepared.header, *prepared.subentries))
    original = history.drafts[-1]
    output = RecordedAnnotationOutput.model_validate_json(json.dumps(original.body["content"]))
    return prepared, output.turns


def _extraction_facts(
    history: ThreadDraftEvents,
) -> tuple[RecordedExtractionRun | RecordedMappingRun, tuple[GenerationTurn, ...]]:
    raw = history.attempt.body["prepared"]
    output = RecordedExtractionOutput.model_validate_json(json.dumps(history.drafts[-1].body["content"]))
    if raw["candidate"].get("kind") == "mapping":
        mapped = RecordedMappingRun.model_validate_json(json.dumps(raw))
        candidate = mapped.candidate
        if (candidate.recipe_sha256 != mapped.mapping_recipe.sha256
                or candidate.candidate_sha256 != mapping_candidate_sha256(candidate.contract_sha256, candidate.recipe_sha256,
                    recipe_source=candidate.recipe_source.model_dump(mode="json") if candidate.recipe_source else None)
                or output.candidate_sha256 != candidate.candidate_sha256
                or output.run_input_sha256 != extraction_input_sha256(raw, candidate.candidate_sha256)
                or output.turns):
            raise IntegrityViolation("mapped extraction differs from its recorded recipe or inputs")
        pinned = candidate.recipe_source
        if pinned is not None and (
            MappingRecipe.model_validate_json(pinned.content).sha256 != candidate.recipe_sha256
            or pinned.expected_blob_sha is not None and git_blob_sha(pinned.content) != pinned.expected_blob_sha
        ):
            raise IntegrityViolation("mapped extraction differs from its pinned recipe bytes")
        return mapped, ()
    prepared = RecordedExtractionRun.model_validate_json(json.dumps(raw))
    provider_candidate = prepared.candidate
    # These are the original content identities, not today's checker or recipe.
    expected = extraction_candidate_sha256(
        provider_candidate.prompt_source.model_dump(mode="json"), provider_candidate.prompt_sha256, provider_candidate.contract_sha256,
        model_draft=provider_candidate.model_draft.model_dump(mode="json") if provider_candidate.model_draft else None,
        resolved_prompt_sha256=provider_candidate.resolved_prompt_sha256,
    )
    if (provider_candidate.resolved_prompt_sha256 is not None
            and json_sha256(raw["candidate"]["prompt_set"]) != provider_candidate.resolved_prompt_sha256):
        raise IntegrityViolation("extraction prompt differs from its recorded resolved identity")
    if (utf8_sha256(provider_candidate.prompt_text) != provider_candidate.prompt_sha256
            or expected != provider_candidate.candidate_sha256
            or output.candidate_sha256 != provider_candidate.candidate_sha256
            or output.run_input_sha256 != extraction_input_sha256(raw, provider_candidate.candidate_sha256)):
        raise IntegrityViolation("extraction draft differs from its recorded input identities")
    return prepared, output.turns


@dataclass(frozen=True)
class _ProducerIdentity:
    source: DocumentRef
    model_id: str | None
    connection_id: str | None
    recipe_id: str | None
    recipe_sha256: str
    plan_identity: object
    actor: tuple[str, str] | str | None
    extraction_source: SourceDocument | None = None
    mapping_revision: dict[str, str] | None = None
    mapping_source: PinnedSource | None = None


def _producer_identity(history: ThreadDraftEvents) -> _ProducerIdentity:
    if history.thread.task == "annotation":
        annotation, turns = _annotation_facts(history)
        if history.attempt.body["snapshot"] != annotation.snapshot.model_dump(mode="json"):
            raise IntegrityViolation("annotation snapshot differs from its recorded attempt")
        selection = annotation.selection
        return _ProducerIdentity(annotation.document, selection.model, selection.connection_id,
            annotation.prompt_id, annotation.prompt_sha256,
            (annotation.prompt_source.model_dump(mode="json"), annotation.prompt_sha256),
            (selection.provider, selection.model) if turns else None)
    extraction, turns = _extraction_facts(history)
    if len(history.drafts) != 1 or history.drafts[0].body["revision"] != 1:
        raise IntegrityViolation("extraction draft has unrecorded edit ancestry")
    if isinstance(extraction, RecordedMappingRun):
        return _ProducerIdentity(extraction.source.document, None, None,
            None, extraction.candidate.recipe_sha256,
            ("mapping", extraction.candidate.recipe_sha256), "mapping-v1", extraction.source,
            {"artifact_id": extraction.mapping_recipe.recipe_id, "revision": extraction.mapping_recipe.sha256},
            extraction.candidate.recipe_source)
    provider_candidate = extraction.candidate
    return _ProducerIdentity(extraction.source.document, extraction.selection.model, extraction.selection.connection_id,
        provider_candidate.prompt_source.path, provider_candidate.prompt_sha256,
        (provider_candidate.prompt_source.model_dump(mode="json"), provider_candidate.prompt_sha256),
        (extraction.selection.provider, extraction.selection.model) if turns else None, extraction.source)


def thread_draft_events_input(history: ThreadDraftEvents) -> RdfInput:
    with stored_data_errors():
        graph = Graph()
        project_id = history.thread.project_id
        producer = _producer_identity(history)
        source = producer.source
        attempt = history.attempt
        documents = tuple(DocumentRef.model_validate(value) for value in attempt.body["documents"])
        if (source.project_id != project_id or documents != (source,)
                or attempt.body.get("model_id") != producer.model_id
                or attempt.body.get("connection_id") != producer.connection_id
                or attempt.body.get("prompt") != (
                    {"artifact_id": producer.recipe_id, "revision": producer.recipe_sha256}
                    if producer.recipe_id is not None else None
                ) or attempt.body.get("mapping_recipe") != producer.mapping_revision):
            raise IntegrityViolation("draft inputs differ from their recorded attempt or project")
        source_entity = document(graph, project_id, source)
        raw = attempt.body["prepared"]
        # The extraction candidate binds its authored prompt hash and source,
        # not the stored interpreter's prompt_set. Do not claim a resolved plan
        # from data that the original run identity does not authenticate.
        plan = entity(graph, project_id, "recipe", producer.plan_identity, producer.recipe_sha256)
        graph.add((plan, RDF.type, PROV.Plan))
        if producer.mapping_source is not None:
            pinned = producer.mapping_source
            graph.add((plan, PROV.wasDerivedFrom, entity(graph, project_id, "mapping-recipe-source",
                (pinned.repository, pinned.commit_sha, pinned.path, producer.recipe_sha256),
                f"{pinned.repository}/{pinned.path}@{pinned.commit_sha}#{producer.recipe_sha256}")))
        input_identity = (extraction_input_sha256(raw, raw["candidate"]["candidate_sha256"])
                          if history.thread.task == "extraction" else json_sha256(raw))
        graph.add((plan, PROV.wasDerivedFrom, entity(graph, project_id, "prepared-input", input_identity)))
        outputs: dict[str, URIRef] = {}
        for item in reversed(history.drafts):
            body = Draft.model_validate_json(json.dumps(item.body))
            output = entity(graph, project_id, "draft", (
                item.thread_id, item.item_id, body.revision, json_sha256(body.content),
            ), f"{item.thread_id}/{item.item_id}#{body.revision}:{json_sha256(body.content)}")
            outputs[item.item_id] = output
            edit = body.human_annotation_edit
            generated = body.revision == 1 and edit is None
            inputs = [source_entity]
            actor: URIRef | None = None
            if edit is not None:
                if edit.evidence_documents != (source,):
                    raise IntegrityViolation("annotation edit evidence differs from its recorded source")
                parent = outputs[edit.parent_draft_item_id]
                inputs.append(parent)
                graph.add((output, PROV.wasRevisionOf, parent))
                actor = person(graph, project_id, edit.editor_id)
            elif generated and producer.actor is not None:
                actor = (software_agent(graph, project_id, producer.actor, producer.actor)
                         if isinstance(producer.actor, str) else None)
                if isinstance(producer.actor, tuple):
                    inputs.append(requested_model(graph, project_id, *producer.actor))
                inputs.append(plan)
            action = emit_recorded_event(graph, RecordedEvent(
                kind=("annotation_draft" if history.thread.task == "annotation" else "extraction_draft")
                     if generated else "annotation_edit",
                project_id=project_id, identity=(item.thread_id, attempt.item_id) if generated
                     else (item.thread_id, item.item_id, body.revision),
                output=output, inputs=tuple(inputs), actor=actor, created_at=item.created_at,
            ))
            if generated and actor is not None:
                associate_plan(graph, project_id, action, actor, plan)
            if generated:
                emit_submission_receipts(graph, project_id, action, history.submissions)
            if history.thread.task == "extraction":
                assert producer.extraction_source is not None
                _extraction_assertions(graph, history, producer.extraction_source, output, action)
        _extraction_reviews(graph, history, outputs)
        return canonical_rdf_input("provenance.nt", graph, format="nt")


def _extraction_assertions(
    graph: Graph, history: ThreadDraftEvents, source: SourceDocument,
    output: URIRef, action: URIRef,
) -> None:
    """Missing or malformed old proposals keep event audit without invented proof."""
    raw = history.drafts[0].body["content"].get("proposal")
    if raw is None:
        return
    proposal, _issues = parse_proposal(json.dumps(raw), "extraction", ExtractionProposal)
    if proposal is not None:
        emit_assertion_provenance(graph, RecordedAssertionArtifact(
            project_id=history.thread.project_id, output=output, action=action,
            abox=proposal.abox, evidence=proposal.evidence, sources=(source,),
        ))


def _extraction_reviews(
    graph: Graph, history: ThreadDraftEvents, outputs: dict[str, URIRef],
) -> None:
    project_id = history.thread.project_id
    for item in history.reviews:
        review = RecordedExtractionReview.model_validate_json(json.dumps(item.body))
        output_body = history.drafts[0].body["content"]
        if (review.draft_item_id != history.drafts[0].item_id
                or review.draft_revision != history.drafts[0].body["revision"]
                or review.candidate_sha256 != output_body["candidate_sha256"]
                or review.run_input_sha256 != output_body["run_input_sha256"]
                or review.reviewer_id != history.thread.owner_id):
            raise IntegrityViolation("extraction review differs from its exact recorded draft")
        receipt = entity(graph, project_id, "review", (item.thread_id, item.item_id, json_sha256(item.body)))
        emit_recorded_event(graph, RecordedEvent(
            kind="extraction_review", project_id=project_id, identity=(item.thread_id, item.item_id),
            output=receipt, inputs=(outputs[review.draft_item_id],),
            actor=person(graph, project_id, review.reviewer_id), created_at=item.created_at,
            value=review.decision,
        ))


async def cq_decision_events_input(
    service: ThreadService, thread: ThreadRecord, scope: ThreadScope, item_id: str,
    check_frozen_sources: CheckFrozenSources | None, catalogue_reader: CatalogueReader | None,
) -> RdfInput:
    loaded = await load_cq_decision_item(
        service, thread.thread_id, scope, item_id, branch=thread.branch,
        check_frozen_sources=check_frozen_sources, catalogue_reader=catalogue_reader,
    )
    return await asyncio.to_thread(_cq_event_input, loaded, scope)


def _cq_event_input(loaded: LoadedCQDecision, scope: ThreadScope) -> RdfInput:
    with stored_data_errors():
        item = loaded.item
        body = item.body
        if body["actor_id"] != scope.owner_id:
            raise IntegrityViolation("CQ decision actor differs from its recorded owner")
        graph = Graph()
        inputs = [document(graph, scope.project_id, reference) for reference in loaded.evidence_documents]
        for source in body.get("sources", (body.get("source"),)):
            if source is not None:
                source_entity = entity(graph, scope.project_id, "cq-source", json_sha256(source), source["source_sha256"])
                inputs.append(source_entity)
                if source["kind"] == "saved_artifact":
                    origin = SavedArtifactOrigin.model_validate(source["origin"])
                    graph.add((source_entity, PROV.wasDerivedFrom, saved_artifact_entity(
                        graph, scope.project_id, origin, (),
                    )))
        output = entity(graph, scope.project_id, "cq-decision", (
            item.thread_id, item.item_id, body["result_sha256"],
        ), body["result_sha256"])
        emit_recorded_event(graph, RecordedEvent(
            kind="cq_decision", project_id=scope.project_id,
            identity=(item.thread_id, item.item_id), output=output, inputs=tuple(inputs),
            actor=person(graph, scope.project_id, body["actor_id"]), created_at=item.created_at,
            value=body["request"]["action"],
        ))
        return canonical_rdf_input("provenance.nt", graph, format="nt")
