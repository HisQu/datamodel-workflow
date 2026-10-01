"""Rebuild a reviewed thread's final publication from its frozen Mode A inputs."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from dataclasses import dataclass, replace

from rdflib import Graph

from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest
from ..core.execution import BoundedExecutor
from ..datamodel_snapshots.models import ArtifactRole, SnapshotManifest
from ..generation.modelling import PreparedModellingRun
from ..generation.modelling_inputs import ModellingInput
from ..generation.modelling_output import (
    DurableCandidate,
    DurableRdfFile,
    ModellingOutput,
    selected_proposals,
)
from ..generation.stages.modelling import ModelProposal, PlanProposal, proposal_revision
from ..rdf import canonical_rdf_input, combined_rdf_input, declared_terms
from datamodel_workflow.threads.models import ModellingDraftRef
from datamodel_workflow.core.scopes import ThreadScope
from .modelling_drafts import reviewed_model_output
from .prepared import CheckFrozenSources
from .service import ThreadService
from ..validation.catalogue import candidate_cq_catalogue
from ..validation.identity import candidate_tree_identity, digest
from ..validation.models import (
    CompetencyQuestion,
    ContentInput,
    ExpectedAnswer,
    RdfInput,
    RegressionFixture,
    ValidationInput,
    applicable_cqs,
    is_applicable_cq,
)
from ..publishing.core import PublicationCandidate


@dataclass(frozen=True)
class PublicationTarget:
    """The owned repository and head against which publication is reviewed."""

    repository: str
    expected_head: str


@dataclass(frozen=True)
class PublicationReviews:
    """Explicit human oracles for generated questions and regression samples."""

    reviewed_cqs: Mapping[str, ExpectedAnswer]
    shapes_review_revision: str
    reviewed_current_cqs: Mapping[str, ExpectedAnswer] | None = None
    reviewed_fixtures: Mapping[str, Mapping[str, ExpectedAnswer]] | None = None


def _rdf(item: DurableRdfFile) -> RdfInput:
    path = str(item.path)
    content = str(item.content).encode("utf-8")
    expected = str(item.sha256)
    if digest(content) != expected:
        raise IntegrityViolation(f"draft candidate bytes changed: {path}")
    return RdfInput(path, content, expected, item.format)


def _checked_model(
    prepared: PreparedModellingRun,
    output: ModellingOutput,
    durable: DurableCandidate,
    branch: str,
) -> tuple[PlanProposal, ModelProposal]:
    """Keep the selected terminal model bound to its exact checked draft."""
    inputs = prepared.inputs
    if (
        output.input_sha256 != prepared.input_sha256
        or output.prompt_sha256 != prepared.prompt_sha256
        or not output.report.valid
    ):
        raise IntegrityViolation(
            "reviewed draft does not match frozen inputs or failed checks"
        )
    if branch != inputs.scope.branch:
        raise IntegrityViolation("thread branch differs from prepared modelling branch")
    selected = selected_proposals(prepared, output)
    plan, model = selected.plan, selected.model
    if plan is None or model is None:
        raise InvalidRequest(
            "select a checked draft containing a plan and model",
            code="publication.draft.plan_model_required",
        )
    if selected.model_stage is None or selected.model_stage.candidate != durable:
        raise IntegrityViolation(
            "draft candidate differs from the bound terminal model"
        )
    return plan, model


def _reviewed_questions(
    inputs: ModellingInput,
    plan: PlanProposal,
    model: ModelProposal,
    reviewed_cqs: Mapping[str, ExpectedAnswer],
) -> tuple[tuple[CompetencyQuestion, ...], str]:
    """Build new catalogue rows only from explicit human outcomes."""
    questions = {question.id: question for question in plan.questions}
    queries = {query.question_id: query.query for query in model.queries}
    if set(reviewed_cqs) != set(questions) or set(queries) != set(questions):
        raise InvalidRequest(
            "every generated CQ needs an explicit reviewed expectation and query",
            code="publication.cq.generated_review_required",
        )
    revision = proposal_revision(plan, model)
    new_cqs = tuple(
        CompetencyQuestion(
            cq_id=f"proposal:{revision}:{question.id}",
            question=question.question,
            origin="user-intent-proposal",
            revision=revision,
            module_id=inputs.target.target_module_id,
            scope=question.scope,
            query=queries[question.id],
            expected=reviewed_cqs[question.id],
            reviewed_revision=reviewed_cqs[question.id].reviewed_revision,
        )
        for question in plan.questions
    )
    return new_cqs, revision


def _reviewed_expectations(
    base: ValidationInput,
    plan: PlanProposal,
    new_cqs: tuple[CompetencyQuestion, ...],
    revision: str,
    reviewed_cqs: Mapping[str, ExpectedAnswer],
    reviewed_current_cqs: Mapping[str, ExpectedAnswer] | None,
    reviewed_fixtures: Mapping[str, Mapping[str, ExpectedAnswer]] | None,
) -> tuple[dict[str, ExpectedAnswer], tuple[RegressionFixture, ...]]:
    """Require every applicable current and accepted sample outcome."""
    applicable_existing = {cq.cq_id for cq in applicable_cqs(base)}
    current_reviews = reviewed_current_cqs or {}
    if set(current_reviews) != applicable_existing:
        missing = sorted(applicable_existing - set(current_reviews))
        extra = sorted(set(current_reviews) - applicable_existing)
        raise InvalidRequest(
            f"current-sample CQ reviews differ from applicable existing IDs: "
            f"missing={missing}, extra={extra}",
            code="publication.cq.current_review_ids_mismatch",
        )
    current_sample_expectations = {
        **current_reviews,
        **{
            cq.cq_id: reviewed_cqs[question.id]
            for cq, question in zip(new_cqs, plan.questions, strict=True)
            if is_applicable_cq(cq, base.policy.scope)
        },
    }
    fixture_decisions = reviewed_fixtures or {}
    fixtures = []
    known_fixtures = {item.fixture_id for item in base.accepted_examples}
    if not set(fixture_decisions) <= known_fixtures:
        raise InvalidRequest(
            "reviewed fixture decision references an unknown accepted example",
            code="publication.fixture.unknown_review",
        )
    required = {
        question.id
        for cq, question in zip(new_cqs, plan.questions, strict=True)
        if is_applicable_cq(cq, base.policy.scope)
    }
    for fixture in base.accepted_examples:
        decisions = fixture_decisions.get(fixture.fixture_id, {})
        if set(decisions) != required:
            raise InvalidRequest(
                f"{fixture.fixture_id}: every applicable new CQ needs a reviewed fixture outcome",
                code="publication.fixture.cq_review_required",
            )
        fixtures.append(
            replace(
                fixture,
                expected_by_cq={
                    **fixture.expected_by_cq,
                    **{
                        f"proposal:{revision}:{key}": value
                        for key, value in decisions.items()
                    },
                },
            )
        )
    return current_sample_expectations, tuple(fixtures)


def _owned_manifest(
    inputs: ModellingInput,
    modules: tuple[RdfInput, ...],
    shape_modules: tuple[RdfInput, ...],
    repository: str,
    expected_head: str,
    new_cqs: tuple[CompetencyQuestion, ...],
) -> tuple[SnapshotManifest, ContentInput, tuple[str, str, str]]:
    """Check all owned source targets against the reviewed repository head."""
    if not modules or not shape_modules:
        raise IntegrityViolation("draft lacks exact TBox or shape candidate files")
    target_module = str(inputs.target.edit.target_module_path)
    target_shape = (
        str(inputs.target.edit.target_shapes_path)
        if inputs.target.edit.target_shapes_path
        else None
    )
    if target_module not in {item.path for item in modules}:
        raise IntegrityViolation("owned target module absent from candidate")
    if target_shape is None or target_shape not in {
        item.path for item in shape_modules
    }:
        raise IntegrityViolation("owned shape module absent from candidate")
    if inputs.target.base.manifest_json is None:
        raise InvalidRequest(
            "publication needs a frozen import manifest",
            code="publication.manifest.required",
        )
    manifest = SnapshotManifest.model_validate_json(inputs.target.base.manifest_json)
    own = next(
        (
            item
            for item in manifest.modules
            if item.module_id == inputs.target.target_module_id
        ),
        None,
    )
    if (
        own is None
        or own.tbox.path != target_module
        or own.tbox.repository != repository
        or own.tbox.commit_sha != expected_head
    ):
        raise InvalidRequest(
            "target module is not owned by expected repository/head",
            code="publication.target.module_ownership_mismatch",
        )
    target_catalogue = candidate_cq_catalogue(
        inputs.target.base,
        inputs.target.target_module_id,
        inputs.target.edit.target_cqs_path,
        new_cqs,
    )
    owned_artifacts = {artifact.role: artifact.source for artifact in own.artifacts}
    required_artifacts: tuple[tuple[ArtifactRole, str | None], ...] = (
        ("shapes", target_shape),
        ("cqs", target_catalogue.path),
    )
    for role, path in required_artifacts:
        source = owned_artifacts.get(role)
        if source is not None and (
            source.path != path
            or source.repository != repository
            or source.commit_sha != expected_head
        ):
            raise InvalidRequest(
                f"target {role} is not owned by expected repository/head",
                code="publication.target.artifact_ownership_mismatch",
            )
    return (
        manifest,
        target_catalogue,
        (target_module, target_shape, target_catalogue.path),
    )


def _publication_sources(
    inputs: ModellingInput,
    modules: tuple[RdfInput, ...],
    shape_modules: tuple[RdfInput, ...],
    manifest: SnapshotManifest,
    target_catalogue: ContentInput,
    owned: tuple[str, str, str],
) -> tuple[dict[str, bytes], dict[str, str], dict[str, ContentInput], dict[str, str]]:
    """Assemble editable bytes while preserving imported and linked dependencies."""
    all_modules = {item.path: item.content for item in (*modules, *shape_modules)}
    if len(all_modules) != len(modules) + len(shape_modules):
        raise IntegrityViolation("module and shape source paths must be distinct")
    linked_hashes = manifest.linked_source_hashes
    sources = {
        path: content
        for path, content in all_modules.items()
        if path not in linked_hashes
    }
    imported = {
        item.path: item.sha256
        for item in (*inputs.target.base.modules, *inputs.target.shape_modules)
        if item.path not in set(owned[:2]) | set(linked_hashes)
    }
    for path, expected in imported.items():
        if path not in sources or digest(sources[path]) != expected:
            raise IntegrityViolation(
                f"imported source differs from frozen snapshot: {path}"
            )
    catalogues = dict(inputs.target.base.cq_catalogues)
    catalogues[inputs.target.target_module_id] = target_catalogue
    for cq_source in catalogues.values():
        if cq_source.path in sources:
            raise IntegrityViolation("CQ source path collides with another source")
        sources[cq_source.path] = cq_source.content
        if cq_source.path != target_catalogue.path:
            imported[cq_source.path] = cq_source.sha256
    source_hashes = {path: digest(content) for path, content in sources.items()}
    source_hashes.update(
        {
            path: digest(content)
            for path, content in all_modules.items()
            if path in linked_hashes
        }
    )
    return sources, imported, catalogues, source_hashes


def build_publication_candidate(
    *,
    prepared: PreparedModellingRun,
    output: ModellingOutput,
    durable: DurableCandidate,
    target: PublicationTarget,
    branch: str,
    draft: ModellingDraftRef,
    scope: ThreadScope,
    reviews: PublicationReviews,
) -> PublicationCandidate:
    """No catalogue expectation is taken from a generated proposal."""
    inputs = prepared.inputs
    plan, model = _checked_model(prepared, output, durable, branch)
    new_cqs, revision = _reviewed_questions(inputs, plan, model, reviews.reviewed_cqs)
    current_sample_expectations, fixtures = _reviewed_expectations(
        inputs.target.base,
        plan,
        new_cqs,
        revision,
        reviews.reviewed_cqs,
        reviews.reviewed_current_cqs,
        reviews.reviewed_fixtures,
    )
    modules = tuple(_rdf(item) for item in durable.modules)
    shape_modules = tuple(_rdf(item) for item in durable.shape_modules)
    manifest, target_catalogue, owned = _owned_manifest(
        inputs,
        modules,
        shape_modules,
        target.repository,
        target.expected_head,
        new_cqs,
    )
    sources, imported, catalogues, source_hashes = _publication_sources(
        inputs,
        modules,
        shape_modules,
        manifest,
        target_catalogue,
        owned,
    )
    base = inputs.target.base
    source_hash = candidate_tree_identity(source_hashes)
    shape_check = combined_rdf_input(
        "@publication/combined_shapes.nt",
        shape_modules,
        max_triples=base.policy.max_triples,
        format="nt",
    )
    check_input: ValidationInput = replace(
        base,
        modules=modules,
        shapes=shape_check,
        abox=RdfInput(
            "@publication/proposal_abox.ttl",
            model.abox.encode("utf-8"),
            digest(model.abox.encode("utf-8")),
        ),
        cqs=(*base.cqs, *new_cqs),
        cq_catalogues=catalogues,
        policy=replace(base.policy, require_reviewed=True, require_shapes=True),
        shapes_origin="reviewed-modelling-draft",
        shapes_review_revision=reviews.shapes_review_revision,
        accepted_examples=tuple(fixtures),
        current_sample_expectations=current_sample_expectations,
        candidate_tree_sha256=source_hash,
        candidate_owned_paths=owned,
        candidate_source_hashes=source_hashes,
        candidate_shape_modules=shape_modules,
    )
    combined = Graph()
    for module_source in modules:
        combined.parse(data=module_source.content, format=module_source.format)
    owned_terms = tuple(
        sorted(
            term
            for term in declared_terms(combined)
            if term.startswith(inputs.target.edit.owned_namespaces)
        )
    )
    check_input = replace(check_input, owned_terms=owned_terms)
    output_bytes = canonical_rdf_input(
        "generated/combined.nt", combined, format="nt"
    ).content
    return PublicationCandidate(
        repository=target.repository,
        branch=branch,
        expected_head=target.expected_head,
        thread_id=draft.model_thread_id,
        draft_item_id=draft.draft_item_id,
        draft_revision=draft.draft_revision,
        owner_id=scope.owner_id,
        project_id=scope.project_id,
        source_files=sources,
        imported_hashes=imported,
        outputs={"generated/combined.nt": output_bytes},
        validation=check_input,
        shapes_review_revision=reviews.shapes_review_revision,
    )


async def reviewed_thread_candidate(
    service: ThreadService,
    scope: ThreadScope,
    draft: ModellingDraftRef,
    *,
    expected_revision: int,
    bounded_executor: BoundedExecutor,
    target: PublicationTarget,
    reviews: PublicationReviews,
    check_frozen_sources: CheckFrozenSources | None = None,
) -> PublicationCandidate:
    reviewed = await reviewed_model_output(
        service.repository,
        draft.model_thread_id,
        scope,
        expected_revision=expected_revision,
        draft_item_id=draft.draft_item_id,
        draft_revision=draft.draft_revision,
        check_frozen_sources=check_frozen_sources,
    )
    prepared, output, selected = reviewed.prepared, reviewed.output, reviewed.selected
    durable = (
        selected.model_stage.candidate
        if selected.model is not None and selected.model_stage
        else None
    )
    if durable is None:
        raise InvalidRequest(
            "select a reviewed draft with a checked candidate",
            code="publication.draft.checked_candidate_required",
        )
    return await asyncio.to_thread(
        bounded_executor,
        build_publication_candidate,
        (),
        seconds=prepared.inputs.target.base.policy.max_seconds,
        label="publication candidate build",
        kwargs={
            "prepared": prepared,
            "output": output,
            "durable": durable,
            "target": target,
            "branch": reviewed.thread.branch,
            "draft": draft,
            "scope": scope,
            "reviews": reviews,
        },
    )
