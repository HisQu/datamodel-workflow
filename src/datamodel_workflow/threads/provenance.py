"""Owner-only audit of one saved modelling draft as deterministic PROV-O RDF."""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from rdflib import Graph, Literal, URIRef
from rdflib.namespace import DCTERMS, PROV, RDF, XSD

from ..content_hash import json_sha256
from ..generation.modelling_checkpoint import ModellingCheckpoint, restore_checkpoint_prefix
from ..generation.modelling_output import DurableStage
from ..generation.prompts import (
    PREPARED_ANNOTATIONS, PREPARED_CQS, parse_prompt_set,
)
from ..generation.pipelines import resolve_installed_pipeline
from ..generation.saved_artifacts import SelectedSavedArtifact, selected_saved_artifact
from ..rdf import RdfInput, canonical_rdf_input
from ..text_references import DocumentRef
from .modelling_drafts import (
    SavedModellingDraft, draft_evidence_documents, load_saved_modelling_audit,
)
from .models import HumanModelEdit, ModellingDraftRef, ThreadScope
from .repository import MongoDocument, ThreadRepository


_URN = "urn:dmw:provenance:"
_REVIEWS = ("model_review", "cq_review", "artifact_review")


@dataclass(frozen=True)
class DraftProvenance:
    drafts: tuple[SavedModellingDraft, ...]  # chosen revision, then human-edit parents
    checkpoints: tuple[MongoDocument, ...]
    reviews: tuple[MongoDocument, ...]
    stage_reviews: tuple[MongoDocument, ...]
    acceptances: tuple[MongoDocument, ...]


def _human_edit(item: MongoDocument) -> HumanModelEdit | None:
    raw = item["body"].get("human_model_edit")
    return HumanModelEdit.model_validate_json(json.dumps(raw)) if raw is not None else None


async def load_draft_provenance(
    repository: ThreadRepository, scope: ThreadScope, reference: ModellingDraftRef,
) -> DraftProvenance:
    """Load immutable owner history without granting its sources to new work."""
    thread_id = reference.model_thread_id
    drafts: list[SavedModellingDraft] = []
    next_id, next_revision = reference.draft_item_id, reference.draft_revision
    expected_parent_hash: str | None = None
    prior_revision: int | None = None
    original_attempt_id: str | None = None
    while True:
        saved = await load_saved_modelling_audit(
            repository, scope, ModellingDraftRef(
                model_thread_id=thread_id, draft_item_id=next_id,
                draft_revision=next_revision,
            ), None,
        )
        item = saved.draft
        if original_attempt_id is None:
            original_attempt_id = saved.attempt["item_id"]
        elif saved.attempt["item_id"] != original_attempt_id:
            raise ValueError("human edit parent belongs to another attempt")
        if (prior_revision is not None and next_revision >= prior_revision
                or expected_parent_hash is not None
                and json_sha256(item["body"]["content"]) != expected_parent_hash):
            raise ValueError("human edit parent differs from saved draft revision or hash")
        drafts.append(saved)
        edit = _human_edit(item)
        if edit is None:
            break
        if (edit.editor_id != scope.owner_id
                or edit.parent_draft_revision >= next_revision):
            raise ValueError("human edit provenance differs from owner or parent revision")
        next_id, next_revision = edit.parent_draft_item_id, edit.parent_draft_revision
        expected_parent_hash = edit.parent_output_sha256
        prior_revision = item["body"]["revision"]

    attempt_ids = {draft.attempt["item_id"] for draft in drafts}
    checkpoints: list[MongoDocument] = []
    for attempt_id in attempt_ids:
        rows = await repository.items.find({
            "thread_id": thread_id, "type": "stage_checkpoint", "body.run_id": attempt_id,
        }).sort("sequence", 1).to_list(length=None)
        leaves = tuple(ModellingCheckpoint.model_validate_json(json.dumps(row["body"]))
                       for row in rows)
        if any(row["item_id"] != f"{attempt_id}:checkpoint:{leaf.ordinal}"
               for row, leaf in zip(rows, leaves, strict=True)):
            raise ValueError("checkpoint item identity differs from frozen stage")
        draft = next(value for value in drafts if value.attempt["item_id"] == attempt_id)
        prompt_set = parse_prompt_set(draft.prepared.prompt_yaml)
        stages = resolve_installed_pipeline(prompt_set, "datamodel")
        await asyncio.to_thread(
            restore_checkpoint_prefix, draft.prepared, prompt_set, stages,
            run_id=attempt_id, leaves=leaves,
        )
        checkpoints.extend(rows)
    checkpoints.sort(key=lambda row: row["sequence"])

    draft_ids = {draft.draft["item_id"]: draft for draft in drafts}
    review_rows = await repository.items.find({
        "thread_id": thread_id, "type": {"$in": [*_REVIEWS, "stage_review", "accepted"]},
    }).sort("sequence", 1).to_list(length=None)
    reviews: list[MongoDocument] = []
    stage_reviews: list[MongoDocument] = []
    acceptances: list[MongoDocument] = []
    checkpoint_ids = {row["item_id"]: row for row in checkpoints}
    for row in review_rows:
        body = row["body"]
        if row["type"] in _REVIEWS and body.get("draft_item_id") in draft_ids:
            draft = draft_ids[body["draft_item_id"]]
            if (body.get("draft_revision") != draft.draft["body"]["revision"]
                    or body.get("input_sha256") != draft.prepared.input_sha256
                    or body.get("prompt_sha256") != draft.prepared.prompt_sha256
                    or body.get("output_sha256") not in {
                        None, json_sha256(draft.draft["body"]["content"]),
                    }
                    or body.get("reviewer_id") != scope.owner_id):
                raise ValueError("review does not bind the exact saved draft")
            reviews.append(row)
        elif row["type"] == "stage_review":
            request = body.get("request", {})
            checkpoint = checkpoint_ids.get(request.get("checkpoint_item_id"))
            if checkpoint is not None:
                if (request.get("checkpoint_sha256") != checkpoint["body"]["checkpoint_sha256"]
                        or request.get("attempt_id") != checkpoint["body"]["run_id"]
                        or body.get("reviewer_id") != scope.owner_id):
                    raise ValueError("stage review differs from its checkpoint")
                stage_reviews.append(row)
        elif row["type"] == "accepted" and body.get("draft_item_id") in draft_ids:
            acceptances.append(row)
    return DraftProvenance(tuple(drafts), tuple(checkpoints), tuple(reviews),
                           tuple(stage_reviews), tuple(acceptances))


def _iri(project_id: str, role: str, identity: Any) -> URIRef:
    return URIRef(f"{_URN}{role}:{json_sha256((project_id, identity))}")


def _entity(
    graph: Graph, project_id: str, role: str, identity: Any,
    label: str | None = None,
) -> URIRef:
    uri = _iri(project_id, f"entity:{role}", identity)
    graph.add((uri, RDF.type, PROV.Entity))
    if label is not None:
        graph.add((uri, DCTERMS.identifier, Literal(label)))
    return uri


def _activity(graph: Graph, project_id: str, role: str, identity: Any) -> URIRef:
    uri = _iri(project_id, f"activity:{role}", identity)
    graph.add((uri, RDF.type, PROV.Activity))
    return uri


def _person(graph: Graph, project_id: str, owner_id: str) -> URIRef:
    uri = _iri(project_id, "agent:person", owner_id)
    graph.add((uri, RDF.type, PROV.Person))
    return uri


def _model_agent(graph: Graph, project_id: str, provider: str, model: str) -> URIRef:
    uri = _iri(project_id, "agent:software", (provider, model))
    graph.add((uri, RDF.type, PROV.SoftwareAgent))
    graph.add((uri, DCTERMS.identifier, Literal(f"{provider}/{model}")))
    return uri


def _persisted_at(graph: Graph, entity: URIRef, item: MongoDocument) -> None:
    at = item.get("created_at")
    if isinstance(at, datetime):
        # ThreadRepository writes UTC; PyMongo may return the same value without tzinfo.
        utc = at.replace(tzinfo=UTC) if at.tzinfo is None else at.astimezone(UTC)
        graph.add((entity, PROV.generatedAtTime,
                   Literal(utc.isoformat().replace("+00:00", "Z"), datatype=XSD.dateTime)))


def _document(graph: Graph, project_id: str, reference: DocumentRef) -> URIRef:
    identity = reference.model_dump(mode="json")
    return _entity(graph, project_id, "document", identity,
                   f"{reference.project_id}/{reference.corpus_id}/{reference.document_id}"
                   f"@{reference.revision}#{reference.text_sha256}")


def _saved_artifact(
    graph: Graph, project_id: str, selected: SelectedSavedArtifact,
) -> URIRef:
    """Identify reused content by its recorded origin, independent of a new alias."""
    origin = selected.origin
    identity = origin.model_dump(mode="json")
    artifact = _entity(graph, project_id, "saved-artifact", identity,
                       f"{origin.thread_id}/{origin.item_id}/{origin.stage_id}#{origin.sha256}")
    record = _entity(graph, project_id, "saved-record",
                     (origin.thread_id, origin.item_id, origin.draft_revision), origin.item_id)
    graph.add((artifact, PROV.wasDerivedFrom, record))
    graph.add((record, DCTERMS.isPartOf, _activity(
        graph, project_id, "attempt", (origin.thread_id, origin.attempt_id),
    )))
    if origin.created_at is not None:
        _persisted_at(graph, record, {"created_at": datetime.fromisoformat(origin.created_at)})
    for reference in selected.evidence_documents:
        graph.add((artifact, PROV.wasDerivedFrom, _document(graph, project_id, reference)))
    return artifact


def _attempt_inputs(graph: Graph, project_id: str, saved: SavedModellingDraft) -> URIRef:
    attempt = _activity(graph, project_id, "attempt",
                        (saved.draft["thread_id"], saved.attempt["item_id"]))
    inputs = saved.prepared.inputs
    source = saved.prepared.prompt_source
    prompt = _entity(graph, project_id, "prompt", (source.model_dump(mode="json"),
                                                   saved.prepared.prompt_sha256),
                     f"{source.repository}/{source.path}@{source.commit_sha}#"
                     f"{saved.prepared.prompt_sha256}")
    snapshot = _entity(graph, project_id, "snapshot", inputs.snapshot.model_dump(mode="json"),
                       inputs.snapshot.closure_sha256)
    graph.add((attempt, PROV.used, prompt))
    graph.add((attempt, PROV.used, snapshot))
    for reference in draft_evidence_documents(saved.prepared, saved.output):
        graph.add((attempt, PROV.used, _document(graph, project_id, reference)))
    if inputs.selected_cqs is not None:
        chosen = _entity(graph, project_id, "selected-cqs",
                         inputs.selected_cqs.model_dump(mode="json"),
                         inputs.selected_cqs.result_sha256)
        graph.add((attempt, PROV.used, chosen))
    for annotation in inputs.selected_annotations:
        chosen_annotation = _entity(graph, project_id, "accepted-annotation",
                         annotation.model_dump(mode="json"), annotation.content_sha256)
        graph.add((attempt, PROV.used, chosen_annotation))
        graph.add((chosen_annotation, PROV.wasDerivedFrom,
                   _document(graph, project_id, annotation.document)))
    for selected in inputs.selected_artifacts:
        graph.add((attempt, PROV.used, _saved_artifact(graph, project_id, selected)))
    return attempt


def _draft_revision(
    graph: Graph, project_id: str, saved: SavedModellingDraft, attempt: URIRef,
    draft_entities: dict[str, URIRef],
) -> None:
    item = saved.draft
    body = item["body"]
    content_hash = json_sha256(body["content"])
    draft = _entity(graph, project_id, "draft", (item["thread_id"], item["item_id"],
                                                  body["revision"], content_hash),
                    f"{item['thread_id']}/{item['item_id']}#{body['revision']}:{content_hash}")
    draft_entities[item["item_id"]] = draft
    _persisted_at(graph, draft, item)
    edit = _human_edit(item)
    if edit is None:
        graph.add((draft, PROV.wasGeneratedBy, attempt))
        return
    parent = draft_entities[edit.parent_draft_item_id]
    activity = _activity(graph, project_id, "human-edit",
                         (item["thread_id"], item["item_id"], body["revision"], content_hash))
    graph.add((activity, PROV.used, parent))
    graph.add((activity, PROV.wasAssociatedWith,
               _person(graph, project_id, edit.editor_id)))
    graph.add((activity, DCTERMS.description, Literal(", ".join(edit.changed_fields))))
    for reference in edit.evidence_documents:
        graph.add((activity, PROV.used, _document(graph, project_id, reference)))
    graph.add((draft, PROV.wasGeneratedBy, activity))
    graph.add((draft, PROV.wasRevisionOf, parent))


def _stage_inputs(
    graph: Graph, project_id: str, stage: URIRef, producers: tuple[str, ...],
    saved: SavedModellingDraft, prior: dict[str, list[URIRef]],
) -> None:
    for producer in producers:
        if producer.startswith("external."):
            saved_input = selected_saved_artifact(saved.prepared.inputs.selected_artifacts, producer)
            graph.add((stage, PROV.used, _saved_artifact(graph, project_id, saved_input)))
        elif producer == PREPARED_CQS:
            selected = saved.prepared.inputs.selected_cqs
            if selected is None:
                raise ValueError("saved stage lacks its selected CQ input")
            graph.add((stage, PROV.used, _entity(
                graph, project_id, "selected-cqs", selected.model_dump(mode="json"),
                selected.result_sha256,
            )))
        elif producer == PREPARED_ANNOTATIONS:
            if not saved.prepared.inputs.selected_annotations:
                raise ValueError("saved stage lacks its selected annotation inputs")
            for annotation in saved.prepared.inputs.selected_annotations:
                graph.add((stage, PROV.used, _entity(
                    graph, project_id, "accepted-annotation",
                    annotation.model_dump(mode="json"), annotation.content_sha256,
                )))
        else:
            if producer not in prior:
                raise ValueError("saved stage lacks its declared upstream result")
            # One annotation producer can have one saved output per source.
            for upstream in prior[producer]:
                graph.add((stage, PROV.used, upstream))


type CheckpointIndex = dict[
    tuple[str, str, str | None], tuple[MongoDocument, ModellingCheckpoint],
]


def _attach_checkpoint(
    graph: Graph, project_id: str, artifact: URIRef, outcome: DurableStage,
    key: tuple[str, str, str | None], checkpoints: CheckpointIndex,
    matched: set[str],
) -> None:
    entry = checkpoints.get(key)
    if entry is None:
        return
    item, leaf = entry
    if leaf.stage.model_dump(mode="json") != outcome.model_dump(mode="json"):
        raise ValueError("checkpoint stage differs from saved original draft")
    checkpoint = _entity(graph, project_id, "checkpoint",
                         (item["thread_id"], item["item_id"], leaf.checkpoint_sha256),
                         f"{outcome.stage_id}:{outcome.source_id or ''}#"
                         f"{leaf.checkpoint_sha256}")
    graph.add((checkpoint, PROV.wasDerivedFrom, artifact))
    _persisted_at(graph, checkpoint, item)
    matched.add(item["item_id"])


def _stages(
    graph: Graph, project_id: str, saved: SavedModellingDraft,
    attempt: URIRef, draft: URIRef, checkpoints: CheckpointIndex,
    matched: set[str],
) -> None:
    configured = {item.id: item for item in parse_prompt_set(saved.prepared.prompt_yaml).stages}
    previous: dict[str, list[URIRef]] = {}
    attempt_id = saved.attempt["item_id"]
    thread_id = saved.draft["thread_id"]
    for index, outcome in enumerate(saved.output.stages):
        stage_hash = json_sha256(outcome.model_dump(mode="json"))
        identity = (thread_id, attempt_id, index, outcome.stage_id,
                    outcome.source_id, stage_hash)
        activity = _activity(graph, project_id, "stage", identity)
        artifact = _entity(graph, project_id, "stage-output", identity,
                           f"{outcome.stage_id}:{outcome.source_id or ''}#{stage_hash}")
        graph.add((activity, DCTERMS.isPartOf, attempt))
        graph.add((artifact, PROV.wasGeneratedBy, activity))
        graph.add((draft, PROV.wasDerivedFrom, artifact))
        stage_config = configured[outcome.stage_id]
        _stage_inputs(graph, project_id, activity,
                      tuple(stage_config.inputs.values()) or stage_config.depends_on,
                      saved, previous)
        previous.setdefault(outcome.stage_id, []).append(artifact)
        if outcome.proposal_kind != "verification" and outcome.usage_by_call:
            summary = next((message for message in saved.output.assistant_messages
                            if (message.stage_id, message.source_id) ==
                            (outcome.stage_id, outcome.source_id)), None)
            if summary is not None and (
                summary.provider, summary.model
            ) == (saved.prepared.inputs.selection.provider, saved.prepared.inputs.selection.model):
                graph.add((activity, PROV.wasAssociatedWith,
                           _model_agent(graph, project_id, summary.provider, summary.model)))
        _attach_checkpoint(
            graph, project_id, artifact, outcome,
            (attempt_id, outcome.stage_id, outcome.source_id), checkpoints, matched,
        )


def _review(
    graph: Graph, project_id: str, item: MongoDocument,
    draft_entities: dict[str, URIRef],
) -> None:
    body = item["body"]
    activity = _activity(graph, project_id, "review", (item["thread_id"], item["item_id"]))
    receipt = _entity(graph, project_id, "review",
                      (item["thread_id"], item["item_id"], json_sha256(body)), item["item_id"])
    graph.add((receipt, PROV.wasGeneratedBy, activity))
    graph.add((activity, PROV.wasAssociatedWith,
               _person(graph, project_id, body["reviewer_id"])))
    _persisted_at(graph, receipt, item)
    if item["type"] in _REVIEWS:
        target = draft_entities[body["draft_item_id"]]
        decision = body["decision"]
    else:
        request = body["request"]
        target = _iri(project_id, "entity:checkpoint", (item["thread_id"],
                          request["checkpoint_item_id"], request["checkpoint_sha256"]))
        decision = request["decision"]
    graph.add((activity, PROV.used, target))
    graph.add((receipt, PROV.value, Literal(decision)))


def draft_provenance_graph(history: DraftProvenance) -> Graph:
    """Map verified audit facts to PROV-O without model-authored RDF or private text."""
    graph = Graph()
    project_id = history.drafts[0].prepared.inputs.project_id
    draft_entities: dict[str, URIRef] = {}
    attempts: dict[str, URIRef] = {}
    checkpoints: CheckpointIndex = {}
    matched: set[str] = set()
    for item in history.checkpoints:
        leaf = ModellingCheckpoint.model_validate_json(json.dumps(item["body"]))
        key = (leaf.run_id, leaf.stage.stage_id, leaf.stage.source_id)
        if key in checkpoints:
            raise ValueError("duplicate checkpoint stage identity")
        checkpoints[key] = (item, leaf)
    for saved in reversed(history.drafts):
        attempt_id = saved.attempt["item_id"]
        if attempt_id not in attempts:
            attempts[attempt_id] = _attempt_inputs(graph, project_id, saved)
        _draft_revision(graph, project_id, saved, attempts[attempt_id], draft_entities)
        if saved.draft["body"].get("human_model_edit") is None:
            _stages(graph, project_id, saved, attempts[attempt_id],
                    draft_entities[saved.draft["item_id"]], checkpoints, matched)
    if matched != {item["item_id"] for item in history.checkpoints}:
        raise ValueError("checkpoint has no matching saved original stage")
    for item in (*history.reviews, *history.stage_reviews):
        _review(graph, project_id, item, draft_entities)
    for item in history.acceptances:
        activity = _activity(graph, project_id, "acceptance",
                             (item["thread_id"], item["item_id"]))
        receipt = _entity(graph, project_id, "acceptance",
                          (item["thread_id"], item["item_id"], json_sha256(item["body"])),
                          item["item_id"])
        graph.add((activity, PROV.used, draft_entities[item["body"]["draft_item_id"]]))
        # The thread audit records the operation ID, not the acting person.
        graph.add((receipt, PROV.wasGeneratedBy, activity))
        _persisted_at(graph, receipt, item)
    return graph


def draft_provenance_input(history: DraftProvenance) -> RdfInput:
    return canonical_rdf_input("provenance.nt", draft_provenance_graph(history), format="nt")
