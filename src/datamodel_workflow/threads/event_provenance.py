"""Read recorded annotation, extraction and CQ facts through their existing owners."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import TYPE_CHECKING

from rdflib import Graph, URIRef
from rdflib.namespace import PROV, RDF

from ..assertion_provenance import RecordedAssertionArtifact, emit_assertion_provenance
from datamodel_workflow.core.content_hash import json_sha256, utf8_sha256
from ..connections.receipts import SubmissionReceipt
from ..corpus.mapping import MappingRecipe
from ..datamodel_snapshots.models import PinnedSource, git_blob_sha
from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    ResourceNotFound,
    stored_data_errors,
)
from ..extraction.candidate import (
    ExtractionCandidate,
    MappingCandidate,
    extraction_candidate_sha256,
    mapping_candidate_sha256,
)
from ..extraction.output import ExtractionOutput
from ..extraction.prepared import PreparedExtractionRun
from ..generation.context import (
    PreparedRun,
    GenerationTurn,
    require_annotation_sections,
)
from datamodel_workflow.core.source import SourceDocument
from ..provenance import (
    RecordedEvent,
    associate_plan,
    document,
    emit_recorded_event,
    entity,
    requested_model,
    emit_submission_receipts,
    person,
    software_agent,
)
from ..rdf import RdfInput, canonical_rdf_input
from datamodel_workflow.core.text_references import DocumentRef
from .cq.catalogue import CatalogueReader
from .cq.decisions import LoadedCQDecision, load_cq_decision_item
from .context_models import ResolvedArtifactCQSource
from .item_outputs import AnnotationOutput
from datamodel_workflow.threads.models import ArtifactRevision
from datamodel_workflow.core.scopes import ThreadScope
from .prepared import CheckFrozenSources, PreparedWork
from .provenance import saved_artifact_entity
from .records import AttemptItem, DraftItem, ExtractionReviewItem, ThreadRecord
from .repository import ThreadRepository

if TYPE_CHECKING:
    from .service import ThreadService


@dataclass(frozen=True)
class ThreadDraftEvents:
    thread: ThreadRecord
    drafts: tuple[DraftItem, ...]  # chosen revision, then explicit edit parents
    attempt: AttemptItem
    prepared: PreparedWork
    reviews: tuple[ExtractionReviewItem, ...] = ()
    submissions: tuple[SubmissionReceipt, ...] = ()


async def load_thread_draft_events(
    repository: ThreadRepository,
    scope: ThreadScope,
    thread_id: str,
    draft_item_id: str,
    revision: int,
) -> ThreadDraftEvents:
    await repository.recover_item(thread_id, scope)
    thread = await repository.get(thread_id, scope)
    if thread.task not in {"annotation", "extraction"}:
        raise InvalidRequest(
            "select an annotation or extraction draft",
            code="thread.provenance.draft_kind",
        )
    item = await repository.item_for(thread, draft_item_id)
    if item is None or item.type != "draft" or item.body.revision != revision:
        raise ResourceNotFound("selected draft not found")
    drafts: list[DraftItem] = []
    attempt_id = item.body.attempt_id
    while True:
        drafts.append(item)
        draft = item.body
        edit = draft.human_annotation_edit
        if edit is None:
            break
        if thread.task != "annotation" or edit.editor_id != scope.owner_id:
            raise IntegrityViolation(
                "annotation edit differs from its recorded owner or task"
            )
        parent = await repository.item_for(thread, edit.parent_draft_item_id)
        if (
            parent is None
            or parent.type != "draft"
            or parent.body.attempt_id != attempt_id
            or parent.body.revision != edit.parent_draft_revision
            or edit.parent_draft_revision >= draft.revision
            or json_sha256(
                parent.body.content.model_dump(mode="json", exclude_unset=True)
            )
            != edit.parent_output_sha256
        ):
            raise IntegrityViolation("annotation edit differs from its exact parent")
        item = parent
    attempt = await repository.item_for(thread, attempt_id)
    if attempt is None or attempt.type != "attempt":
        raise IntegrityViolation("selected draft has no recorded attempt")
    reviews = (
        await repository.items.find(
            {
                "thread_id": thread_id,
                "type": "extraction_review",
                "body.draft_item_id": draft_item_id,
                "body.draft_revision": revision,
            }
        )
        .sort("sequence", 1)
        .to_list(length=None)
        if thread.task == "extraction"
        else []
    )
    submissions = await repository.submission_receipts(thread_id, scope, attempt_id)
    prepared = await repository.prepared_for(thread, attempt_id)
    recorded_reviews: list[ExtractionReviewItem] = []
    for row in reviews:
        review = await repository.decode_item(row)
        if review.type != "extraction_review":
            raise IntegrityViolation(
                "extraction review query returned another item type"
            )
        recorded_reviews.append(review)
    return ThreadDraftEvents(
        thread, tuple(drafts), attempt, prepared, tuple(recorded_reviews), submissions
    )


def _annotation_facts(
    history: ThreadDraftEvents,
) -> tuple[PreparedRun, tuple[GenerationTurn, ...]]:
    prepared = history.prepared
    if not isinstance(prepared, PreparedRun):
        raise IntegrityViolation("annotation draft refers to another workflow kind")
    require_annotation_sections(
        prepared.document,
        "\n".join(section.text for section in (prepared.header, *prepared.subentries)),
        (prepared.header, *prepared.subentries),
    )
    output = history.drafts[-1].body.content
    if not isinstance(output, AnnotationOutput):
        raise IntegrityViolation("annotation draft has another output kind")
    return prepared, output.turns


def _extraction_facts(
    history: ThreadDraftEvents,
) -> tuple[PreparedExtractionRun, tuple[GenerationTurn, ...]]:
    prepared = history.prepared
    output = history.drafts[-1].body.content
    if not isinstance(prepared, PreparedExtractionRun) or not isinstance(
        output, ExtractionOutput
    ):
        raise IntegrityViolation("extraction draft refers to another workflow kind")
    candidate = prepared.candidate
    if isinstance(candidate, MappingCandidate):
        recipe = prepared.mapping_recipe
        if (
            recipe is None
            or candidate.recipe_sha256 != recipe.sha256
            or candidate.candidate_sha256
            != mapping_candidate_sha256(
                candidate.contract_sha256,
                candidate.recipe_sha256,
                recipe_source=candidate.recipe_source.model_dump(mode="json")
                if candidate.recipe_source
                else None,
            )
            or output.candidate_sha256 != candidate.candidate_sha256
            or output.run_input_sha256 != prepared.input_sha256
            or output.turns
        ):
            raise IntegrityViolation(
                "mapped extraction differs from its recorded recipe or inputs"
            )
        pinned = candidate.recipe_source
        if pinned is not None and (
            MappingRecipe.model_validate_json(pinned.content).sha256
            != candidate.recipe_sha256
            or (
                pinned.expected_blob_sha is not None
                and git_blob_sha(pinned.content) != pinned.expected_blob_sha
            )
        ):
            raise IntegrityViolation(
                "mapped extraction differs from its pinned recipe bytes"
            )
        return prepared, ()
    expected = extraction_candidate_sha256(
        candidate.prompt_source.model_dump(mode="json"),
        candidate.prompt_sha256,
        candidate.contract_sha256,
        model_draft=candidate.model_draft.model_dump(mode="json")
        if candidate.model_draft
        else None,
        resolved_prompt_sha256=candidate.resolved_prompt_sha256,
    )
    if (
        json_sha256(candidate.prompt_set.model_dump(mode="json"))
        != candidate.resolved_prompt_sha256
    ):
        raise IntegrityViolation(
            "extraction prompt differs from its recorded resolved identity"
        )
    if (
        utf8_sha256(candidate.prompt_text) != candidate.prompt_sha256
        or expected != candidate.candidate_sha256
        or output.candidate_sha256 != candidate.candidate_sha256
        or output.run_input_sha256 != prepared.input_sha256
    ):
        raise IntegrityViolation(
            "extraction draft differs from its recorded input identities"
        )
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
        if history.attempt.body.snapshot != annotation.snapshot:
            raise IntegrityViolation(
                "annotation snapshot differs from its recorded attempt"
            )
        selection = annotation.selection
        return _ProducerIdentity(
            annotation.document,
            selection.model,
            selection.connection_id,
            annotation.prompt_id,
            annotation.prompt_sha256,
            (
                annotation.prompt_source.model_dump(mode="json"),
                annotation.prompt_sha256,
            ),
            (selection.provider, selection.model) if turns else None,
        )
    extraction, turns = _extraction_facts(history)
    if len(history.drafts) != 1 or history.drafts[0].body.revision != 1:
        raise IntegrityViolation("extraction draft has unrecorded edit ancestry")
    if isinstance(extraction.candidate, MappingCandidate):
        if extraction.mapping_recipe is None:
            raise IntegrityViolation("mapped extraction lacks its frozen recipe")
        return _ProducerIdentity(
            extraction.source.document,
            None,
            None,
            None,
            extraction.candidate.recipe_sha256,
            ("mapping", extraction.candidate.recipe_sha256),
            "mapping-v1",
            extraction.source,
            {
                "artifact_id": extraction.mapping_recipe.recipe_id,
                "revision": extraction.mapping_recipe.sha256,
            },
            extraction.candidate.recipe_source,
        )
    provider_candidate = extraction.candidate
    assert isinstance(provider_candidate, ExtractionCandidate)
    if extraction.selection is None:
        raise IntegrityViolation("provider extraction lacks its frozen model selection")
    return _ProducerIdentity(
        extraction.source.document,
        extraction.selection.model,
        extraction.selection.connection_id,
        provider_candidate.prompt_source.path,
        provider_candidate.prompt_sha256,
        (
            provider_candidate.prompt_source.model_dump(mode="json"),
            provider_candidate.prompt_sha256,
        ),
        (extraction.selection.provider, extraction.selection.model) if turns else None,
        extraction.source,
    )


def thread_draft_events_input(history: ThreadDraftEvents) -> RdfInput:
    with stored_data_errors():
        graph = Graph()
        project_id = history.thread.project_id
        producer = _producer_identity(history)
        source = producer.source
        attempt = history.attempt
        documents = attempt.body.documents
        if (
            source.project_id != project_id
            or documents != (source,)
            or attempt.body.model_id != producer.model_id
            or attempt.body.connection_id != producer.connection_id
            or attempt.body.prompt
            != (
                ArtifactRevision(
                    artifact_id=producer.recipe_id, revision=producer.recipe_sha256
                )
                if producer.recipe_id is not None
                else None
            )
            or (
                attempt.body.mapping_recipe.model_dump(mode="json")
                if attempt.body.mapping_recipe
                else None
            )
            != producer.mapping_revision
        ):
            raise IntegrityViolation(
                "draft inputs differ from their recorded attempt or project"
            )
        source_entity = document(graph, project_id, source)
        # The extraction candidate binds its authored prompt hash and source,
        # not the stored interpreter's prompt_set. Do not claim a resolved plan
        # from data that the original run identity does not authenticate.
        plan = entity(
            graph, project_id, "recipe", producer.plan_identity, producer.recipe_sha256
        )
        graph.add((plan, RDF.type, PROV.Plan))
        if producer.mapping_source is not None:
            pinned = producer.mapping_source
            graph.add(
                (
                    plan,
                    PROV.wasDerivedFrom,
                    entity(
                        graph,
                        project_id,
                        "mapping-recipe-source",
                        (
                            pinned.repository,
                            pinned.commit_sha,
                            pinned.path,
                            producer.recipe_sha256,
                        ),
                        f"{pinned.repository}/{pinned.path}@{pinned.commit_sha}#{producer.recipe_sha256}",
                    ),
                )
            )
        input_identity = (
            history.prepared.input_sha256
            if isinstance(history.prepared, PreparedExtractionRun)
            else json_sha256(history.prepared.model_dump(mode="json"))
        )
        graph.add(
            (
                plan,
                PROV.wasDerivedFrom,
                entity(graph, project_id, "prepared-input", input_identity),
            )
        )
        outputs: dict[str, URIRef] = {}
        for item in reversed(history.drafts):
            body = item.body
            output = entity(
                graph,
                project_id,
                "draft",
                (
                    item.thread_id,
                    item.item_id,
                    body.revision,
                    json_sha256(
                        body.content.model_dump(mode="json", exclude_unset=True)
                    ),
                ),
                f"{item.thread_id}/{item.item_id}#{body.revision}:{json_sha256(body.content.model_dump(mode='json', exclude_unset=True))}",
            )
            outputs[item.item_id] = output
            edit = body.human_annotation_edit
            generated = body.revision == 1 and edit is None
            inputs = [source_entity]
            actor: URIRef | None = None
            if edit is not None:
                if edit.evidence_documents != (source,):
                    raise IntegrityViolation(
                        "annotation edit evidence differs from its recorded source"
                    )
                parent = outputs[edit.parent_draft_item_id]
                inputs.append(parent)
                graph.add((output, PROV.wasRevisionOf, parent))
                actor = person(graph, project_id, edit.editor_id)
            elif generated and producer.actor is not None:
                actor = (
                    software_agent(graph, project_id, producer.actor, producer.actor)
                    if isinstance(producer.actor, str)
                    else None
                )
                if isinstance(producer.actor, tuple):
                    inputs.append(requested_model(graph, project_id, *producer.actor))
                inputs.append(plan)
            action = emit_recorded_event(
                graph,
                RecordedEvent(
                    kind=(
                        "annotation_draft"
                        if history.thread.task == "annotation"
                        else "extraction_draft"
                    )
                    if generated
                    else "annotation_edit",
                    project_id=project_id,
                    identity=(item.thread_id, attempt.item_id)
                    if generated
                    else (item.thread_id, item.item_id, body.revision),
                    output=output,
                    inputs=tuple(inputs),
                    actor=actor,
                    created_at=item.created_at,
                ),
            )
            if generated and actor is not None:
                associate_plan(graph, project_id, action, actor, plan)
            if generated:
                emit_submission_receipts(graph, project_id, action, history.submissions)
            if history.thread.task == "extraction":
                assert producer.extraction_source is not None
                _extraction_assertions(
                    graph, history, producer.extraction_source, output, action
                )
        _extraction_reviews(graph, history, outputs)
        return canonical_rdf_input("provenance.nt", graph, format="nt")


def _extraction_assertions(
    graph: Graph,
    history: ThreadDraftEvents,
    source: SourceDocument,
    output: URIRef,
    action: URIRef,
) -> None:
    """Missing or malformed old proposals keep event audit without invented proof."""
    content = history.drafts[0].body.content
    if not isinstance(content, ExtractionOutput):
        raise IntegrityViolation("extraction assertion has another output kind")
    proposal = content.proposal
    if proposal is not None:
        emit_assertion_provenance(
            graph,
            RecordedAssertionArtifact(
                project_id=history.thread.project_id,
                output=output,
                action=action,
                abox=proposal.abox,
                evidence=proposal.evidence,
                sources=(source,),
            ),
        )


def _extraction_reviews(
    graph: Graph,
    history: ThreadDraftEvents,
    outputs: dict[str, URIRef],
) -> None:
    project_id = history.thread.project_id
    for item in history.reviews:
        review = item.body
        output_body = history.drafts[0].body.content
        if not isinstance(output_body, ExtractionOutput):
            raise IntegrityViolation("extraction review has another output kind")
        if (
            review.draft_item_id != history.drafts[0].item_id
            or review.draft_revision != history.drafts[0].body.revision
            or review.candidate_sha256 != output_body.candidate_sha256
            or review.run_input_sha256 != output_body.run_input_sha256
            or review.reviewer_id != history.thread.owner_id
        ):
            raise IntegrityViolation(
                "extraction review differs from its exact recorded draft"
            )
        receipt = entity(
            graph,
            project_id,
            "review",
            (
                item.thread_id,
                item.item_id,
                json_sha256(item.body.model_dump(mode="json", exclude_unset=True)),
            ),
        )
        emit_recorded_event(
            graph,
            RecordedEvent(
                kind="extraction_review",
                project_id=project_id,
                identity=(item.thread_id, item.item_id),
                output=receipt,
                inputs=(outputs[review.draft_item_id],),
                actor=person(graph, project_id, review.reviewer_id),
                created_at=item.created_at,
                value=review.decision,
            ),
        )


async def cq_decision_events_input(
    service: ThreadService,
    thread: ThreadRecord,
    scope: ThreadScope,
    item_id: str,
    check_frozen_sources: CheckFrozenSources | None,
    catalogue_reader: CatalogueReader | None,
) -> RdfInput:
    loaded = await load_cq_decision_item(
        service,
        thread.thread_id,
        scope,
        item_id,
        branch=thread.branch,
        check_frozen_sources=check_frozen_sources,
        catalogue_reader=catalogue_reader,
    )
    return await asyncio.to_thread(_cq_event_input, loaded, scope)


def _cq_event_input(loaded: LoadedCQDecision, scope: ThreadScope) -> RdfInput:
    with stored_data_errors():
        item = loaded.item
        body = item.body
        if body.actor_id != scope.owner_id:
            raise IntegrityViolation(
                "CQ decision actor differs from its recorded owner"
            )
        graph = Graph()
        inputs = [
            document(graph, scope.project_id, reference)
            for reference in loaded.evidence_documents
        ]
        for source in body.sources:
            source_entity = entity(
                graph,
                scope.project_id,
                "cq-source",
                json_sha256(source.model_dump(mode="json")),
                source.source_sha256,
            )
            inputs.append(source_entity)
            if isinstance(source, ResolvedArtifactCQSource):
                graph.add(
                    (
                        source_entity,
                        PROV.wasDerivedFrom,
                        saved_artifact_entity(
                            graph,
                            scope.project_id,
                            source.origin,
                            (),
                        ),
                    )
                )
        output = entity(
            graph,
            scope.project_id,
            "cq-decision",
            (
                item.thread_id,
                item.item_id,
                body.result_sha256,
            ),
            body.result_sha256,
        )
        emit_recorded_event(
            graph,
            RecordedEvent(
                kind="cq_decision",
                project_id=scope.project_id,
                identity=(item.thread_id, item.item_id),
                output=output,
                inputs=tuple(inputs),
                actor=person(graph, scope.project_id, body.actor_id),
                created_at=item.created_at,
                value=body.request.action,
            ),
        )
        return canonical_rdf_input("provenance.nt", graph, format="nt")
