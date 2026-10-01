"""Owner-only audit of one saved modelling draft as deterministic PROV-O RDF."""

from __future__ import annotations

from datamodel_workflow.core.errors import (
    IntegrityViolation,
    ResourceNotFound,
    stored_data_errors,
)

from dataclasses import dataclass
from datetime import datetime

from rdflib import Graph, Literal, URIRef
from rdflib.namespace import DCTERMS, PROV, RDF

from ..assertion_provenance import RecordedAssertionArtifact, emit_assertion_provenance
from datamodel_workflow.core.content_hash import json_sha256
from ..connections.receipts import SubmissionReceipt
from ..generation.modelling_checkpoint import ModellingCheckpoint
from ..generation.modelling_inputs import evidence_sources
from ..generation.modelling_output import DurableStage, discovered_sources
from datamodel_workflow.core.result_kinds import PREPARED_ANNOTATIONS, PREPARED_CQS
from datamodel_workflow.core.artifacts import SavedArtifactOrigin
from datamodel_workflow.generation.saved_artifacts import selected_saved_artifact
from ..generation.stages.artifacts import ABoxProposal
from ..generation.stages.modelling import ModelProposal
from ..rdf import RdfInput, canonical_rdf_input
from datamodel_workflow.core.text_references import DocumentRef
from ..provenance import (
    PROVENANCE_NAMESPACE as _URN,
    RecordedEvent,
    activity as _activity,
    document as _document,
    emit_recorded_event,
    entity as _entity,
    identity_iri as _iri,
    requested_model,
    emit_submission_receipts,
    person as _person,
    persisted_at,
)
from .modelling_drafts import (
    SavedModellingDraft,
    draft_evidence_documents,
    load_saved_modelling_audit,
)
from datamodel_workflow.threads.models import HumanModelEdit, ModellingDraftRef
from datamodel_workflow.core.scopes import ThreadScope
from .repository import ThreadRepository
from .records import (
    AcceptedItem,
    ArtifactReviewItem,
    CQReviewItem,
    DraftItem,
    ModelReviewItem,
    StageCheckpointItem,
    StageReviewItem,
)


PROVENANCE_PROJECTOR_VERSION = 4
_REVIEWS = ("model_review", "cq_review", "artifact_review")


@dataclass(frozen=True)
class DraftProvenance:
    drafts: tuple[SavedModellingDraft, ...]  # chosen revision, then human-edit parents
    checkpoints: tuple[StageCheckpointItem, ...]
    reviews: tuple[ModelReviewItem | CQReviewItem | ArtifactReviewItem, ...]
    stage_reviews: tuple[StageReviewItem, ...]
    acceptances: tuple[AcceptedItem, ...]
    submissions: tuple[SubmissionReceipt, ...] = ()


def _human_edit(item: DraftItem) -> HumanModelEdit | None:
    return item.body.human_model_edit


async def load_draft_provenance(
    repository: ThreadRepository,
    scope: ThreadScope,
    reference: ModellingDraftRef,
) -> DraftProvenance:
    """Load immutable owner history without granting its sources to new work."""
    thread_id = reference.model_thread_id
    drafts: list[SavedModellingDraft] = []
    next_id, next_revision = reference.draft_item_id, reference.draft_revision
    expected_parent_hash: str | None = None
    prior_revision: int | None = None
    original_attempt_id: str | None = None
    while True:
        try:
            saved = await load_saved_modelling_audit(
                repository,
                scope,
                ModellingDraftRef(
                    model_thread_id=thread_id,
                    draft_item_id=next_id,
                    draft_revision=next_revision,
                ),
                None,
            )
        except ResourceNotFound:
            if drafts:
                raise IntegrityViolation("human edit parent draft is missing") from None
            raise
        item = saved.draft
        if original_attempt_id is None:
            original_attempt_id = saved.attempt.item_id
        elif saved.attempt.item_id != original_attempt_id:
            raise IntegrityViolation("human edit parent belongs to another attempt")
        if (prior_revision is not None and next_revision >= prior_revision) or (
            expected_parent_hash is not None
            and json_sha256(
                item.body.content.model_dump(mode="json", exclude_unset=True)
            )
            != expected_parent_hash
        ):
            raise IntegrityViolation(
                "human edit parent differs from saved draft revision or hash"
            )
        drafts.append(saved)
        edit = _human_edit(item)
        if edit is None:
            break
        if (
            edit.editor_id != scope.owner_id
            or edit.parent_draft_revision >= next_revision
            or edit.evidence_documents
            != draft_evidence_documents(saved.prepared, saved.output)
        ):
            raise IntegrityViolation(
                "human edit provenance differs from owner or parent revision"
            )
        next_id, next_revision = edit.parent_draft_item_id, edit.parent_draft_revision
        expected_parent_hash = edit.parent_output_sha256
        prior_revision = item.body.revision

    checkpoints = await _recorded_checkpoints(repository, drafts[-1])

    reviews, stage_reviews, acceptances = await _recorded_reviews(
        repository, scope, drafts, checkpoints
    )
    submissions = await repository.submission_receipts(
        thread_id, scope, drafts[-1].attempt.item_id
    )
    return DraftProvenance(
        tuple(drafts), checkpoints, reviews, stage_reviews, acceptances, submissions
    )


async def _recorded_reviews(
    repository: ThreadRepository,
    scope: ThreadScope,
    drafts: list[SavedModellingDraft],
    checkpoints: tuple[StageCheckpointItem, ...],
) -> tuple[
    tuple[ModelReviewItem | CQReviewItem | ArtifactReviewItem, ...],
    tuple[StageReviewItem, ...],
    tuple[AcceptedItem, ...],
]:
    thread_id = drafts[0].thread.thread_id
    draft_ids = {draft.draft.item_id: draft for draft in drafts}
    review_rows = (
        await repository.items.find(
            {
                "thread_id": thread_id,
                "type": {"$in": [*_REVIEWS, "stage_review", "accepted"]},
            }
        )
        .sort("sequence", 1)
        .to_list(length=None)
    )
    reviews: list[ModelReviewItem | CQReviewItem | ArtifactReviewItem] = []
    stage_reviews: list[StageReviewItem] = []
    acceptances: list[AcceptedItem] = []
    checkpoint_ids = {row.item_id: row for row in checkpoints}
    for raw_row in review_rows:
        row = await repository.decode_item(raw_row)
        if row.type in {"model_review", "cq_review", "artifact_review"}:
            body = row.body
            if body.draft_item_id not in draft_ids:
                continue
            draft = draft_ids[body.draft_item_id]
            if (
                body.draft_revision != draft.draft.body.revision
                or body.input_sha256 != draft.prepared.input_sha256
                or body.prompt_sha256 != draft.prepared.prompt_sha256
                or body.output_sha256
                != json_sha256(
                    draft.draft.body.content.model_dump(mode="json", exclude_unset=True)
                )
                or body.reviewer_id != scope.owner_id
            ):
                raise IntegrityViolation("review does not bind the exact saved draft")
            reviews.append(row)
        elif row.type == "stage_review":
            request = row.body.request
            checkpoint = checkpoint_ids.get(request.checkpoint_item_id)
            if checkpoint is not None:
                if (
                    request.checkpoint_sha256 != checkpoint.body.checkpoint_sha256
                    or request.attempt_id != checkpoint.body.run_id
                    or row.body.reviewer_id != scope.owner_id
                ):
                    raise IntegrityViolation("stage review differs from its checkpoint")
                stage_reviews.append(row)
        elif row.type == "accepted" and row.body.draft_item_id in draft_ids:
            acceptances.append(row)
    return tuple(reviews), tuple(stage_reviews), tuple(acceptances)


async def _recorded_checkpoints(
    repository: ThreadRepository,
    draft: SavedModellingDraft,
) -> tuple[StageCheckpointItem, ...]:
    attempt_id = draft.attempt.item_id
    rows = tuple(await repository.checkpoint_items(draft.thread, attempt_id))
    with stored_data_errors():
        leaves = tuple(row.body for row in rows)
        if any(
            row.item_id != f"{attempt_id}:checkpoint:{leaf.ordinal}"
            for row, leaf in zip(rows, leaves, strict=True)
        ):
            raise IntegrityViolation(
                "checkpoint item identity differs from frozen stage"
            )
        previous_hash: str | None = None
        for ordinal, leaf in enumerate(leaves):
            if (
                leaf.run_id != attempt_id
                or leaf.ordinal != ordinal
                or leaf.previous_checkpoint_sha256 != previous_hash
                or leaf.input_sha256 != draft.prepared.input_sha256
                or leaf.prompt_sha256 != draft.prepared.prompt_sha256
                or leaf.prompt_source_sha256
                != json_sha256(draft.prepared.prompt_source.model_dump(mode="json"))
                or ordinal >= len(draft.output.stages)
                or leaf.stage != draft.output.stages[ordinal]
                or not leaf.stage.report.valid
                or leaf.stage.proposal is None
            ):
                raise IntegrityViolation(
                    "checkpoint differs from its recorded attempt or output"
                )
            previous_hash = leaf.checkpoint_sha256
        # A historical audit verifies recorded leaves and their exact output,
        # rather than replaying today's renderer, tools or execution budget.
    return rows


def saved_artifact_entity(
    graph: Graph,
    project_id: str,
    origin: SavedArtifactOrigin,
    evidence_documents: tuple[DocumentRef, ...],
) -> URIRef:
    """Identify reused content by its recorded origin, independent of a new alias."""
    identity = origin.model_dump(mode="json")
    artifact = _entity(
        graph,
        project_id,
        "saved-artifact",
        identity,
        f"{origin.thread_id}/{origin.item_id}/{origin.stage_id}#{origin.sha256}",
    )
    record = _entity(
        graph,
        project_id,
        "saved-record",
        (origin.thread_id, origin.item_id, origin.draft_revision),
        origin.item_id,
    )
    graph.add((artifact, PROV.wasDerivedFrom, record))
    graph.add(
        (
            record,
            DCTERMS.isPartOf,
            _activity(
                graph,
                project_id,
                "attempt",
                (origin.thread_id, origin.attempt_id),
            ),
        )
    )
    if origin.created_at is not None:
        persisted_at(graph, record, datetime.fromisoformat(origin.created_at))
    for reference in evidence_documents:
        graph.add(
            (artifact, PROV.wasDerivedFrom, _document(graph, project_id, reference))
        )
    return artifact


def _attempt_inputs(
    graph: Graph, project_id: str, saved: SavedModellingDraft
) -> URIRef:
    attempt = _activity(
        graph, project_id, "attempt", (saved.draft.thread_id, saved.attempt.item_id)
    )
    inputs = saved.prepared.inputs
    source = saved.prepared.prompt_source
    prompt = _entity(
        graph,
        project_id,
        "prompt",
        (source.model_dump(mode="json"), saved.prepared.prompt_sha256),
        f"{source.repository}/{source.path}@{source.commit_sha}#"
        f"{saved.prepared.prompt_sha256}",
    )
    snapshot = _entity(
        graph,
        project_id,
        "snapshot",
        inputs.scope.snapshot.model_dump(mode="json"),
        inputs.scope.snapshot.closure_sha256,
    )
    graph.add((attempt, PROV.used, prompt))
    graph.add((attempt, PROV.used, snapshot))
    for reference in draft_evidence_documents(saved.prepared, saved.output):
        graph.add((attempt, PROV.used, _document(graph, project_id, reference)))
    if inputs.reuse.selected_cqs is not None:
        chosen = _entity(
            graph,
            project_id,
            "selected-cqs",
            inputs.reuse.selected_cqs.model_dump(mode="json"),
            inputs.reuse.selected_cqs.result_sha256,
        )
        graph.add((attempt, PROV.used, chosen))
    for annotation in inputs.reuse.selected_annotations:
        chosen_annotation = _entity(
            graph,
            project_id,
            "accepted-annotation",
            annotation.model_dump(mode="json"),
            annotation.content_sha256,
        )
        graph.add((attempt, PROV.used, chosen_annotation))
        graph.add(
            (
                chosen_annotation,
                PROV.wasDerivedFrom,
                _document(graph, project_id, annotation.document),
            )
        )
    for selected in inputs.reuse.selected_artifacts:
        graph.add(
            (
                attempt,
                PROV.used,
                saved_artifact_entity(
                    graph,
                    project_id,
                    selected.origin,
                    selected.evidence_documents,
                ),
            )
        )
    return attempt


def _recipe_plan(graph: Graph, project_id: str, saved: SavedModellingDraft) -> URIRef:
    source = saved.prepared.prompt_source
    plan = _entity(
        graph,
        project_id,
        "recipe",
        (
            source.model_dump(mode="json"),
            saved.prepared.prompt_sha256,
            saved.prepared.resolved_workflow_sha256,
        ),
        saved.prepared.prompt_sha256,
    )
    graph.add((plan, RDF.type, PROV.Plan))
    return plan


def _draft_revision(
    graph: Graph,
    project_id: str,
    saved: SavedModellingDraft,
    attempt: URIRef,
    draft_entities: dict[str, URIRef],
) -> None:
    item = saved.draft
    body = item.body
    content_hash = json_sha256(body.content.model_dump(mode="json", exclude_unset=True))
    draft = _entity(
        graph,
        project_id,
        "draft",
        (item.thread_id, item.item_id, body.revision, content_hash),
        f"{item.thread_id}/{item.item_id}#{body.revision}:{content_hash}",
    )
    draft_entities[item.item_id] = draft
    persisted_at(graph, draft, item.created_at)
    edit = _human_edit(item)
    if edit is None:
        graph.add((draft, PROV.wasGeneratedBy, attempt))
        return
    parent = draft_entities[edit.parent_draft_item_id]
    activity = _activity(
        graph,
        project_id,
        "human-edit",
        (item.thread_id, item.item_id, body.revision, content_hash),
    )
    graph.add((activity, PROV.used, parent))
    graph.add(
        (activity, PROV.wasAssociatedWith, _person(graph, project_id, edit.editor_id))
    )
    graph.add((activity, DCTERMS.description, Literal(", ".join(edit.changed_fields))))
    for reference in edit.evidence_documents:
        graph.add((activity, PROV.used, _document(graph, project_id, reference)))
    graph.add((draft, PROV.wasGeneratedBy, activity))
    graph.add((draft, PROV.wasRevisionOf, parent))
    if saved.output.stages:
        _stage_assertions(
            graph, project_id, saved, len(saved.output.stages) - 1, draft, activity
        )


def _stage_assertions(
    graph: Graph,
    project_id: str,
    saved: SavedModellingDraft,
    index: int,
    output: URIRef,
    action: URIRef,
) -> None:
    """Use only exact source receipts available through this recorded producer."""
    proposal = saved.output.stages[index].proposal
    if not isinstance(proposal, (ModelProposal, ABoxProposal)) or not proposal.evidence:
        return
    sources = evidence_sources(
        saved.prepared.inputs,
        discovered_sources(saved.prepared, saved.output.stages[: index + 1]),
    )
    emit_assertion_provenance(
        graph,
        RecordedAssertionArtifact(
            project_id=project_id,
            output=output,
            action=action,
            abox=proposal.abox,
            evidence=proposal.evidence,
            sources=sources,
        ),
    )


def _stage_inputs(
    graph: Graph,
    project_id: str,
    stage: URIRef,
    producers: tuple[str, ...],
    saved: SavedModellingDraft,
    prior: dict[str, list[URIRef]],
) -> None:
    for producer in producers:
        if producer.startswith("external."):
            saved_input = selected_saved_artifact(
                saved.prepared.inputs.reuse.selected_artifacts, producer
            )
            graph.add(
                (
                    stage,
                    PROV.used,
                    saved_artifact_entity(
                        graph,
                        project_id,
                        saved_input.origin,
                        saved_input.evidence_documents,
                    ),
                )
            )
        elif producer == PREPARED_CQS:
            selected = saved.prepared.inputs.reuse.selected_cqs
            if selected is None:
                raise IntegrityViolation("saved stage lacks its selected CQ input")
            graph.add(
                (
                    stage,
                    PROV.used,
                    _entity(
                        graph,
                        project_id,
                        "selected-cqs",
                        selected.model_dump(mode="json"),
                        selected.result_sha256,
                    ),
                )
            )
        elif producer == PREPARED_ANNOTATIONS:
            if not saved.prepared.inputs.reuse.selected_annotations:
                raise IntegrityViolation(
                    "saved stage lacks its selected annotation inputs"
                )
            for annotation in saved.prepared.inputs.reuse.selected_annotations:
                graph.add(
                    (
                        stage,
                        PROV.used,
                        _entity(
                            graph,
                            project_id,
                            "accepted-annotation",
                            annotation.model_dump(mode="json"),
                            annotation.content_sha256,
                        ),
                    )
                )
        else:
            if producer not in prior:
                raise IntegrityViolation(
                    "saved stage lacks its declared upstream result"
                )
            # One annotation producer can have one saved output per source.
            for upstream in prior[producer]:
                graph.add((stage, PROV.used, upstream))


type CheckpointIndex = dict[
    tuple[str, str, str | None],
    tuple[StageCheckpointItem, ModellingCheckpoint],
]


def _attach_checkpoint(
    graph: Graph,
    project_id: str,
    artifact: URIRef,
    outcome: DurableStage,
    key: tuple[str, str, str | None],
    checkpoints: CheckpointIndex,
    matched: set[str],
) -> None:
    entry = checkpoints.get(key)
    if entry is None:
        return
    item, leaf = entry
    if leaf.stage.model_dump(mode="json") != outcome.model_dump(mode="json"):
        raise IntegrityViolation("checkpoint stage differs from saved original draft")
    checkpoint = _entity(
        graph,
        project_id,
        "checkpoint",
        (item.thread_id, item.item_id, leaf.checkpoint_sha256),
        f"{outcome.stage_id}:{outcome.source_id or ''}#{leaf.checkpoint_sha256}",
    )
    graph.add((checkpoint, PROV.wasDerivedFrom, artifact))
    persisted_at(graph, checkpoint, item.created_at)
    matched.add(item.item_id)


def _stages(
    graph: Graph,
    project_id: str,
    saved: SavedModellingDraft,
    attempt: URIRef,
    draft: URIRef,
    checkpoints: CheckpointIndex,
    matched: set[str],
) -> None:
    workflow = saved.prepared.resolved_workflow
    configured = {item.id: item for item in workflow.stages}
    previous: dict[str, list[URIRef]] = {}
    attempt_id = saved.attempt.item_id
    thread_id = saved.draft.thread_id
    for index, outcome in enumerate(saved.output.stages):
        stage_hash = json_sha256(outcome.model_dump(mode="json"))
        identity = (
            thread_id,
            attempt_id,
            index,
            outcome.stage_id,
            outcome.source_id,
            stage_hash,
        )
        activity = _activity(graph, project_id, "stage", identity)
        artifact = _entity(
            graph,
            project_id,
            "stage-output",
            identity,
            f"{outcome.stage_id}:{outcome.source_id or ''}#{stage_hash}",
        )
        graph.add((activity, DCTERMS.isPartOf, attempt))
        graph.add((artifact, PROV.wasGeneratedBy, activity))
        graph.add((draft, PROV.wasDerivedFrom, artifact))
        _stage_assertions(graph, project_id, saved, index, artifact, activity)
        stage_config = configured.get(outcome.stage_id)
        if stage_config is None:
            raise IntegrityViolation("saved stage is absent from its frozen recipe")
        _stage_inputs(
            graph,
            project_id,
            activity,
            tuple(stage_config.inputs.values()) or stage_config.depends_on,
            saved,
            previous,
        )
        previous.setdefault(outcome.stage_id, []).append(artifact)
        if outcome.proposal_kind != "verification" and outcome.usage_by_call:
            summary = next(
                (
                    message
                    for message in saved.output.assistant_messages
                    if (message.stage_id, message.source_id)
                    == (outcome.stage_id, outcome.source_id)
                ),
                None,
            )
            if summary is not None and (summary.provider, summary.model) == (
                saved.prepared.inputs.execution.selection.provider,
                saved.prepared.inputs.execution.selection.model,
            ):
                requested = requested_model(
                    graph, project_id, summary.provider, summary.model
                )
                plan = _recipe_plan(graph, project_id, saved)
                for action in (activity, attempt):
                    graph.add((action, PROV.used, requested))
                    graph.add((action, PROV.used, plan))
        _attach_checkpoint(
            graph,
            project_id,
            artifact,
            outcome,
            (attempt_id, outcome.stage_id, outcome.source_id),
            checkpoints,
            matched,
        )


def _review(
    graph: Graph,
    project_id: str,
    item: ModelReviewItem | CQReviewItem | ArtifactReviewItem | StageReviewItem,
    draft_entities: dict[str, URIRef],
) -> None:
    match item.type:
        case "model_review" | "cq_review" | "artifact_review" | "stage_review":
            kind = item.type
        case _:
            raise IntegrityViolation("recorded item is not a supported review")
    body = item.body
    receipt = _entity(
        graph,
        project_id,
        "review",
        (
            item.thread_id,
            item.item_id,
            json_sha256(body.model_dump(mode="json", exclude_unset=True)),
        ),
        item.item_id,
    )
    decision: str
    if item.type != "stage_review":
        target = draft_entities[item.body.draft_item_id]
        decision = item.body.decision
    else:
        request = item.body.request
        target = _iri(
            project_id,
            "entity:checkpoint",
            (item.thread_id, request.checkpoint_item_id, request.checkpoint_sha256),
        )
        decision = request.decision
    emit_recorded_event(
        graph,
        RecordedEvent(
            kind=kind,
            project_id=project_id,
            identity=(item.thread_id, item.item_id),
            output=receipt,
            inputs=(target,),
            actor=_person(graph, project_id, body.reviewer_id),
            created_at=item.created_at,
            value=decision,
        ),
    )


def draft_provenance_graph(history: DraftProvenance) -> Graph:
    """Map verified audit facts to PROV-O without model-authored RDF or private text."""
    with stored_data_errors():
        graph = Graph()
        project_id = history.drafts[0].prepared.inputs.scope.project_id
        draft_entities: dict[str, URIRef] = {}
        attempts: dict[str, URIRef] = {}
        checkpoints: CheckpointIndex = {}
        matched: set[str] = set()
        for item in history.checkpoints:
            leaf = item.body
            key = (leaf.run_id, leaf.stage.stage_id, leaf.stage.source_id)
            if key in checkpoints:
                raise IntegrityViolation("duplicate checkpoint stage identity")
            checkpoints[key] = (item, leaf)
        for saved in reversed(history.drafts):
            attempt_id = saved.attempt.item_id
            if attempt_id not in attempts:
                attempts[attempt_id] = _attempt_inputs(graph, project_id, saved)
            _draft_revision(
                graph, project_id, saved, attempts[attempt_id], draft_entities
            )
            if saved.draft.body.human_model_edit is None:
                _stages(
                    graph,
                    project_id,
                    saved,
                    attempts[attempt_id],
                    draft_entities[saved.draft.item_id],
                    checkpoints,
                    matched,
                )
        if matched != {item.item_id for item in history.checkpoints}:
            raise IntegrityViolation("checkpoint has no matching saved original stage")
        for attempt_id, attempt in attempts.items():
            emit_submission_receipts(
                graph,
                project_id,
                attempt,
                tuple(
                    receipt
                    for receipt in history.submissions
                    if receipt.attempt_id == attempt_id
                ),
            )
        for review_item in (*history.reviews, *history.stage_reviews):
            _review(graph, project_id, review_item, draft_entities)
        for accepted_item in history.acceptances:
            receipt = _entity(
                graph,
                project_id,
                "acceptance",
                (
                    accepted_item.thread_id,
                    accepted_item.item_id,
                    json_sha256(
                        accepted_item.body.model_dump(mode="json", exclude_unset=True)
                    ),
                ),
                accepted_item.item_id,
            )
            # The thread audit records the operation ID, not the acting person.
            emit_recorded_event(
                graph,
                RecordedEvent(
                    kind="acceptance",
                    project_id=project_id,
                    identity=(accepted_item.thread_id, accepted_item.item_id),
                    output=receipt,
                    inputs=(draft_entities[accepted_item.body.draft_item_id],),
                    created_at=accepted_item.created_at,
                ),
            )
        selected = history.drafts[0].draft
        projection = _entity(
            graph,
            project_id,
            "projection",
            (
                PROVENANCE_PROJECTOR_VERSION,
                selected.thread_id,
                selected.item_id,
                selected.body.revision,
            ),
            f"PROV-O projection v{PROVENANCE_PROJECTOR_VERSION}",
        )
        graph.add(
            (
                projection,
                DCTERMS.conformsTo,
                URIRef(f"{_URN}projection:v{PROVENANCE_PROJECTOR_VERSION}"),
            )
        )
        graph.add((projection, PROV.wasDerivedFrom, draft_entities[selected.item_id]))
        return graph


def draft_provenance_input(history: DraftProvenance) -> RdfInput:
    return canonical_rdf_input(
        "provenance.nt", draft_provenance_graph(history), format="nt"
    )
