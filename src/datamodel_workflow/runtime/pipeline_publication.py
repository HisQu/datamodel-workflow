"""Publication operations over accepted typed pipeline results and frozen inputs."""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass, replace
from collections.abc import Mapping
from typing import Any

from pydantic import TypeAdapter
from rdflib import Graph

from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.datamodel_snapshots.models import (
    ManifestModule,
    SnapshotManifest,
)
from datamodel_workflow.ontology_design.candidate import candidate_artifacts
from datamodel_workflow.ontology_design.proposals import (
    ModelProposal,
    PlanProposal,
    proposal_revision,
)
from datamodel_workflow.steps.kinds.context import OntologyContext
from datamodel_workflow.pipeline.models import PreparedRun
from datamodel_workflow.steps.models import StepResult
from datamodel_workflow.publishing.core import (
    PublicationCandidate,
    PublicationEvidence,
    GitPublisher,
    PublicationOperations,
    check_candidate,
    publish,
)

from datamodel_workflow.rdf.graphs import (
    canonical_rdf_input,
    combined_rdf_input,
    declared_terms,
)
from datamodel_workflow.validation.catalogue import candidate_cq_catalogue
from datamodel_workflow.validation.identity import candidate_tree_identity, digest
from datamodel_workflow.validation.models import (
    CompetencyQuestion,
    RegressionFixture,
    ValidationInput,
    ExpectedAnswer,
    RdfInput,
    applicable_cqs,
    is_applicable_cq,
)

from .bounded_execution import run_bounded
from .pipeline_storage import PipelineStore
from .project_settings import require_project_permission
from .settings.application import ApplicationSettings
from datamodel_workflow.projects.permissions import Permission


@dataclass(frozen=True)
class PublicationReviews:
    reviewed_cqs: Mapping[str, ExpectedAnswer]
    shapes_review_revision: str
    reviewed_current_cqs: Mapping[str, ExpectedAnswer] | None = None
    reviewed_fixtures: Mapping[str, Mapping[str, ExpectedAnswer]] | None = None


def _owned_target(
    manifest: SnapshotManifest,
    context: OntologyContext,
    repository: str,
    expected_head: str,
) -> ManifestModule:
    own = next(
        (
            module
            for module in manifest.modules
            if module.module_id == context.target_module_id
        ),
        None,
    )
    if (
        own is None
        or own.tbox.path != context.edit.target_module_path
        or own.tbox.repository != repository
        or own.tbox.commit_sha != expected_head
    ):
        raise InvalidRequest(
            "Target is not owned at the reviewed head",
            code="publication.target.module_ownership_mismatch",
        )
    return own


def _check_owned_artifact(
    own: ManifestModule, role: str, path: str, repository: str, expected_head: str
) -> None:
    pinned = next((item.source for item in own.artifacts if item.role == role), None)
    if pinned is not None and (
        pinned.path != path
        or pinned.repository != repository
        or pinned.commit_sha != expected_head
    ):
        raise InvalidRequest(
            "Owned artifact differs from reviewed repository/head",
            code="publication.target.artifact_ownership_mismatch",
        )


def _reviewed_questions(
    plan: PlanProposal,
    model: ModelProposal,
    context: OntologyContext,
    reviews: PublicationReviews,
) -> tuple[CompetencyQuestion, ...]:
    """Generated content supplies the query; the reviewer supplies the oracle."""
    queries = {item.question_id: item.query for item in model.queries}
    questions = {item.id for item in plan.questions}
    if set(reviews.reviewed_cqs) != questions or set(queries) != questions:
        raise InvalidRequest(
            "Every generated question needs a reviewed oracle and query",
            code="publication.cq.generated_review_required",
        )
    revision = proposal_revision(plan, model)
    return tuple(
        CompetencyQuestion(
            cq_id=f"proposal:{revision}:{question.id}",
            question=question.question,
            origin="user-intent-proposal",
            revision=revision,
            module_id=context.target_module_id,
            scope=question.scope,
            query=queries[question.id],
            expected=reviews.reviewed_cqs[question.id],
            reviewed_revision=reviews.reviewed_cqs[question.id].reviewed_revision,
        )
        for question in plan.questions
    )


def _reviewed_oracles(
    base: ValidationInput,
    added: tuple[CompetencyQuestion, ...],
    plan: PlanProposal,
    reviews: PublicationReviews,
    proposed_revision: str,
) -> tuple[dict[str, ExpectedAnswer], list[RegressionFixture]]:
    current = reviews.reviewed_current_cqs or {}
    if set(current) != {question.cq_id for question in applicable_cqs(base)}:
        raise InvalidRequest(
            "Current sample reviews must match existing applicable questions",
            code="publication.cq.current_review_ids_mismatch",
        )
    applicable = [
        (question, proposed)
        for question, proposed in zip(added, plan.questions, strict=True)
        if is_applicable_cq(question, base.policy.scope)
    ]
    expectations = {
        **current,
        **{
            question.cq_id: reviews.reviewed_cqs[proposed.id]
            for question, proposed in applicable
        },
    }
    fixture_reviews = reviews.reviewed_fixtures or {}
    if set(fixture_reviews) - {
        fixture.fixture_id for fixture in base.accepted_examples
    }:
        raise InvalidRequest(
            "Fixture review is unknown", code="publication.fixture.unknown_review"
        )
    required = {proposed.id for _, proposed in applicable}
    fixtures = []
    for fixture in base.accepted_examples:
        decisions = fixture_reviews.get(fixture.fixture_id, {})
        if set(decisions) != required:
            raise InvalidRequest(
                "Every applicable new question needs an accepted-fixture oracle",
                code="publication.fixture.cq_review_required",
            )
        fixtures.append(
            replace(
                fixture,
                expected_by_cq={
                    **fixture.expected_by_cq,
                    **{
                        f"proposal:{proposed_revision}:{key}": answer
                        for key, answer in decisions.items()
                    },
                },
            )
        )
    return expectations, fixtures


def _tree(
    all_sources: dict[str, bytes],
    base_files: tuple[RdfInput, ...],
    catalogues: Mapping[str, Any],
    owned: tuple[str, ...],
    linked: Mapping[str, str],
    catalogue_path: str,
) -> tuple[dict[str, bytes], dict[str, str]]:
    """Owned files are written; imported files are pinned by hash."""
    sources = {
        path: content for path, content in all_sources.items() if path not in linked
    }
    imported = {
        item.path: item.sha256
        for item in base_files
        if item.path not in owned and item.path not in linked
    }
    for item in catalogues.values():
        if item.path in sources:
            raise IntegrityViolation("CQ catalogue collides with RDF source")
        sources[item.path] = item.content
        if item.path != catalogue_path:
            imported[item.path] = item.sha256
    return sources, imported


def build_candidate(
    prepared: PreparedRun,
    model_result: StepResult,
    plan_result: StepResult,
    *,
    repository: str,
    branch: str,
    expected_head: str,
    thread_id: str,
    revision: int,
    reviews: PublicationReviews,
) -> PublicationCandidate:
    """Generated content supplies queries; reviewed input supplies every oracle."""
    model = ModelProposal.model_validate_json(json.dumps(model_result.payload))
    plan = PlanProposal.model_validate_json(json.dumps(plan_result.payload))
    step = next(
        item for item in prepared.steps if item.id == model_result.reference.producer_id
    )
    context = OntologyContext.model_validate_json(json.dumps(step.context["ontology"]))
    base = context.base
    if (
        not model_result.report.valid
        or base.closure_sha256 != prepared.snapshot.closure_sha256
    ):
        raise IntegrityViolation(
            "Publication result differs from its checked frozen snapshot"
        )
    if base.manifest_json is None:
        raise InvalidRequest(
            "Publication requires an exact snapshot manifest",
            code="publication.manifest.required",
        )
    manifest = SnapshotManifest.model_validate_json(base.manifest_json)
    own = _owned_target(manifest, context, repository, expected_head)
    added = _reviewed_questions(plan, model, context, reviews)
    expectations, fixtures = _reviewed_oracles(
        base, added, plan, reviews, proposal_revision(plan, model)
    )
    artifacts = candidate_artifacts(
        model,
        base_modules=base.modules,
        target_module_path=context.edit.target_module_path,
        owned_namespaces=context.edit.owned_namespaces,
        shape_modules=context.shape_modules,
        target_shapes_path=context.edit.target_shapes_path,
        schema_term_mode=context.edit.schema_term_mode or "extend_owned",
        max_triples=base.policy.max_triples,
    )
    catalogue = candidate_cq_catalogue(
        base, context.target_module_id, context.edit.target_cqs_path, added
    )
    shape_path = context.edit.target_shapes_path
    if shape_path is None:
        raise InvalidRequest(
            "Publication needs an owned shape path",
            code="publication.target.shapes_required",
        )
    for role, path in (("shapes", shape_path), ("cqs", catalogue.path)):
        _check_owned_artifact(own, role, path, repository, expected_head)
    owned = (context.edit.target_module_path, shape_path, catalogue.path)
    catalogues = {**base.cq_catalogues, context.target_module_id: catalogue}
    all_sources = {
        item.path: item.content
        for item in (*artifacts.modules, *artifacts.shape_modules)
    }
    sources, imported = _tree(
        all_sources,
        (*base.modules, *context.shape_modules),
        catalogues,
        owned,
        manifest.linked_source_hashes,
        catalogue.path,
    )
    hashes = {
        path: digest(content) for path, content in {**all_sources, **sources}.items()
    }
    validation = replace(
        base,
        modules=artifacts.modules,
        shapes=combined_rdf_input(
            "@publication/shapes.nt",
            artifacts.shape_modules,
            max_triples=base.policy.max_triples,
            format="nt",
        ),
        abox=RdfInput(
            "@publication/abox.ttl", model.abox.encode(), digest(model.abox.encode())
        ),
        cqs=(*base.cqs, *added),
        cq_catalogues=catalogues,
        policy=replace(base.policy, require_reviewed=True, require_shapes=True),
        shapes_origin="reviewed-pipeline-result",
        shapes_review_revision=reviews.shapes_review_revision,
        accepted_examples=tuple(fixtures),
        current_sample_expectations=expectations,
        candidate_tree_sha256=candidate_tree_identity(hashes),
        candidate_owned_paths=owned,
        candidate_source_hashes=hashes,
        candidate_shape_modules=artifacts.shape_modules,
    )
    graph = Graph()
    for module in artifacts.modules:
        graph.parse(data=module.content, format=module.format)
    validation = replace(
        validation,
        owned_terms=tuple(
            sorted(
                term
                for term in declared_terms(graph)
                if term.startswith(context.edit.owned_namespaces)
            )
        ),
    )
    return PublicationCandidate(
        repository,
        branch,
        expected_head,
        thread_id,
        model_result.reference.origin.item_id
        if model_result.reference.origin
        else model_result.reference.producer_id,
        revision,
        prepared.scope.owner_id,
        prepared.scope.project_id,
        sources,
        imported,
        {
            "generated/combined.nt": canonical_rdf_input(
                "generated/combined.nt", graph, format="nt"
            ).content
        },
        validation,
        reviews.shapes_review_revision,
    )


class PipelinePublication:
    def __init__(
        self,
        store: PipelineStore,
        git: GitPublisher,
        operations: PublicationOperations,
        *,
        settings: ApplicationSettings | None = None,
    ) -> None:
        self.store, self.git, self.operations = store, git, operations
        self.settings = settings

    async def prepare(
        self,
        thread_id: str,
        scope: ThreadScope,
        *,
        expected_revision: int,
        draft_item_id: str,
        draft_revision: int,
        repository: str,
        expected_head: str,
        reviews: PublicationReviews,
    ) -> tuple[PublicationCandidate, PublicationEvidence]:
        if self.settings is not None:
            await require_project_permission(
                self.settings,
                self.store.database,
                scope.owner_id,
                Permission.RESULT_REVIEW,
            )
        thread = await self.store.get(thread_id, scope)
        if thread.revision != expected_revision:
            raise InvalidRequest(
                "Thread changed before publication preparation",
                code="thread.revision_conflict",
            )
        prepared = await self.store.prepared_for(thread)
        checkpoints = await self.store.checkpoints(thread)
        results = {
            checkpoint.step_id: checkpoint.result
            for checkpoint in checkpoints
            if checkpoint.result is not None
        }
        target = next(
            (
                result
                for result in results.values()
                if result.reference.origin
                and result.reference.origin.item_id == draft_item_id
            ),
            None,
        )
        if target is None or target.reference.kind != "model":
            raise InvalidRequest(
                "Select a model result checkpoint",
                code="publication.draft.plan_model_required",
            )
        if (
            target.reference.origin is None
            or target.reference.origin.draft_revision != draft_revision
        ):
            raise InvalidRequest(
                "Publication result revision changed",
                code="publication.draft.revision_conflict",
            )
        accepted = await self.store.database["accepted_results"].find_one(
            {
                "project_id": scope.project_id,
                "owner_id": scope.owner_id,
                "reference": target.reference.model_dump(mode="json"),
                "snapshot_sha256": prepared.snapshot.closure_sha256,
            }
        )
        if accepted is None:
            raise InvalidRequest(
                "Publication requires this exact accepted result",
                code="publication.draft.accepted_required",
            )
        step = next(
            item for item in prepared.steps if item.id == target.reference.producer_id
        )
        plan = results.get(
            step.inputs["plan"], prepared.bound_inputs.get(step.inputs["plan"])
        )
        if plan is None:
            raise IntegrityViolation("Publication model plan is absent")
        candidate = await asyncio.to_thread(
            build_candidate,
            prepared,
            target,
            plan,
            repository=repository,
            branch=thread.branch,
            expected_head=expected_head,
            thread_id=thread_id,
            revision=draft_revision,
            reviews=reviews,
        )
        evidence = await asyncio.to_thread(
            check_candidate, candidate, bounded_executor=run_bounded
        )
        address = await self.store.blobs.put_blob(
            TypeAdapter(PublicationCandidate).dump_json(candidate)
        )
        await self.store.database["publication_preparations"].replace_one(
            {"_id": evidence.acknowledgement_sha256},
            {
                "_id": evidence.acknowledgement_sha256,
                "owner_id": scope.owner_id,
                "project_id": scope.project_id,
                "thread_id": thread_id,
                "candidate_sha256": evidence.candidate_sha256,
                "payload_sha256": address,
                "reference": target.reference.model_dump(mode="json"),
                "snapshot_sha256": prepared.snapshot.closure_sha256,
                "expected_head": expected_head,
            },
            upsert=True,
        )
        return candidate, evidence

    async def publish(
        self,
        thread_id: str,
        scope: ThreadScope,
        acknowledgement: str,
        *,
        operation_id: str,
        tag: str,
        version: str,
    ) -> str:
        if self.settings is not None:
            await require_project_permission(
                self.settings,
                self.store.database,
                scope.owner_id,
                Permission.ONTOLOGY_PUBLISH,
            )
        row = await self.store.database["publication_preparations"].find_one(
            {
                "_id": acknowledgement,
                "owner_id": scope.owner_id,
                "project_id": scope.project_id,
                "thread_id": thread_id,
            }
        )
        if row is None:
            raise InvalidRequest(
                "Publication preparation is unavailable",
                code="publication.acknowledgement.stale",
            )
        content = await self.store.blobs.get_blob(row["payload_sha256"])
        if content is None:
            raise IntegrityViolation("Publication preparation bytes are missing")
        candidate = TypeAdapter(PublicationCandidate).validate_json(content)
        accepted = await self.store.database["accepted_results"].find_one(
            {
                "owner_id": scope.owner_id,
                "project_id": scope.project_id,
                "reference": row["reference"],
                "snapshot_sha256": row["snapshot_sha256"],
            }
        )
        if accepted is None:
            raise InvalidRequest(
                "Publication requires the recorded accepted result",
                code="publication.draft.accepted_required",
            )
        return await publish(
            candidate,
            acknowledgement,
            operation_id=operation_id,
            tag=tag,
            version=version,
            git=self.git,
            operations=self.operations,
            bounded_executor=run_bounded,
        )
