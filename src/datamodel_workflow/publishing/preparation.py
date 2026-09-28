"""Rebuild a reviewed thread's final publication from its frozen Mode A inputs."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Mapping
from dataclasses import replace

from rdflib import Graph

from ..bounded_execution import run_bounded
from ..datamodel_snapshots.models import ArtifactRole, SnapshotManifest
from ..generation.modelling import PreparedModellingRun
from ..generation.modelling_output import (
    DurableCandidate,
    DurableRdfFile,
    ModellingOutput,
    selected_proposals,
)
from ..generation.stages.modelling import proposal_revision
from ..rdf import canonical_rdf_input, combined_rdf_input, declared_terms
from ..threads.models import ThreadScope
from ..threads.modelling_drafts import require_draft_sources
from ..threads.prepared import CheckFrozenSources, prepared_run
from ..threads.repository import ThreadConflict
from ..threads.service import ThreadService
from ..validation.catalogue import candidate_cq_catalogue
from ..validation.identity import candidate_tree_identity, digest
from ..validation.models import (
    CompetencyQuestion,
    ExpectedAnswer,
    RdfInput,
    ValidationInput,
    applicable_cqs,
    is_applicable_cq,
)
from .core import PublicationCandidate


def _rdf(item: DurableRdfFile) -> RdfInput:
    path = str(item.path)
    content = str(item.content).encode("utf-8")
    expected = str(item.sha256)
    if digest(content) != expected:
        raise ValueError(f"draft candidate bytes changed: {path}")
    return RdfInput(path, content, expected, item.format)


def build_publication_candidate(
    *, prepared: PreparedModellingRun, output: ModellingOutput,
    durable: DurableCandidate, repository: str, branch: str, expected_head: str,
    thread_id: str, draft_item_id: str, draft_revision: int, owner_id: str,
    project_id: str,
    reviewed_cqs: Mapping[str, ExpectedAnswer], shapes_review_revision: str,
    reviewed_current_cqs: Mapping[str, ExpectedAnswer] | None = None,
    reviewed_fixtures: Mapping[str, Mapping[str, ExpectedAnswer]] | None = None,
) -> PublicationCandidate:
    """No catalogue expectation is taken from a generated proposal."""
    inputs = prepared.inputs
    if (output.input_sha256 != prepared.input_sha256
            or output.prompt_sha256 != prepared.prompt_sha256
            or not output.report.valid):
        raise ValueError("reviewed draft does not match frozen inputs or failed checks")
    if branch != inputs.branch:
        raise ValueError("thread branch differs from prepared modelling branch")
    selected = selected_proposals(prepared, output)
    plan, model = selected.plan, selected.model
    if plan is None or model is None:
        raise ValueError("draft lacks a parsed plan and model")
    if selected.model_stage is None or selected.model_stage.candidate != durable:
        raise ValueError("draft candidate differs from the bound terminal model")
    questions = {question.id: question for question in plan.questions}
    queries = {query.question_id: query.query for query in model.queries}
    if set(reviewed_cqs) != set(questions) or set(queries) != set(questions):
        raise ValueError("every generated CQ needs an explicit reviewed expectation and query")
    revision = proposal_revision(plan, model)
    new_cqs = tuple(CompetencyQuestion(
        cq_id=f"proposal:{revision}:{question.id}", question=question.question,
        origin="user-intent-proposal", revision=revision,
        module_id=inputs.target_module_id, scope=question.scope,
        query=queries[question.id], expected=reviewed_cqs[question.id],
        reviewed_revision=reviewed_cqs[question.id].reviewed_revision,
    ) for question in plan.questions)
    base = inputs.base
    applicable_existing = {cq.cq_id for cq in applicable_cqs(base)}
    current_reviews = reviewed_current_cqs or {}
    if set(current_reviews) != applicable_existing:
        missing = sorted(applicable_existing - set(current_reviews))
        extra = sorted(set(current_reviews) - applicable_existing)
        raise ValueError(f"current-sample CQ reviews differ from applicable existing IDs: "
                         f"missing={missing}, extra={extra}")
    current_sample_expectations = {
        **current_reviews,
        **{cq.cq_id: reviewed_cqs[question.id]
           for cq, question in zip(new_cqs, plan.questions)
           if is_applicable_cq(cq, base.policy.scope)},
    }
    fixture_decisions = reviewed_fixtures or {}
    fixtures = []
    known_fixtures = {item.fixture_id for item in inputs.base.accepted_examples}
    if not set(fixture_decisions) <= known_fixtures:
        raise ValueError("reviewed fixture decision references an unknown accepted example")
    required = {question.id for cq, question in zip(new_cqs, plan.questions)
                if is_applicable_cq(cq, base.policy.scope)}
    for fixture in inputs.base.accepted_examples:
        decisions = fixture_decisions.get(fixture.fixture_id, {})
        if set(decisions) != required:
            raise ValueError(f"{fixture.fixture_id}: every applicable new CQ needs a reviewed fixture outcome")
        fixtures.append(replace(fixture, expected_by_cq={
            **fixture.expected_by_cq,
            **{f"proposal:{revision}:{key}": value for key, value in decisions.items()},
        }))
    modules = tuple(_rdf(item) for item in durable.modules)
    shape_modules = tuple(_rdf(item) for item in durable.shape_modules)
    if not modules or not shape_modules:
        raise ValueError("draft lacks exact TBox or shape candidate files")
    target_module = str(inputs.target_module_path)
    target_shape = str(inputs.target_shapes_path) if inputs.target_shapes_path else None
    if target_module not in {item.path for item in modules}:
        raise ValueError("owned target module absent from candidate")
    if target_shape is None or target_shape not in {item.path for item in shape_modules}:
        raise ValueError("owned shape module absent from candidate")
    if base.manifest_json is None:
        raise ValueError("publication needs the frozen WP4 import manifest")
    manifest = SnapshotManifest.model_validate_json(base.manifest_json)
    own = next((item for item in manifest.modules
                if item.module_id == inputs.target_module_id), None)
    if (own is None or own.tbox.path != target_module
            or own.tbox.repository != repository
            or own.tbox.commit_sha != expected_head):
        raise ValueError("target module is not owned by expected repository/head")
    target_catalogue = candidate_cq_catalogue(
        base, inputs.target_module_id, inputs.target_cqs_path, new_cqs,
    )
    owned_artifacts = {artifact.role: artifact.source for artifact in own.artifacts}
    required_artifacts: tuple[tuple[ArtifactRole, str | None], ...] = (
        ("shapes", target_shape), ("cqs", target_catalogue.path))
    for role, path in required_artifacts:
        source = owned_artifacts.get(role)
        if (source is not None and (source.path != path or source.repository != repository
                or source.commit_sha != expected_head)):
            raise ValueError(f"target {role} is not owned by expected repository/head")
    all_modules = {item.path: item.content for item in (*modules, *shape_modules)}
    if len(all_modules) != len(modules) + len(shape_modules):
        raise ValueError("module and shape source paths must be distinct")
    linked_hashes = manifest.linked_source_hashes
    sources = {path: content for path, content in all_modules.items()
               if path not in linked_hashes}
    imported = {item.path: item.sha256 for item in (*base.modules, *inputs.shape_modules)
                if item.path not in {target_module, target_shape} | set(linked_hashes)}
    for path, expected in imported.items():
        if path not in sources or digest(sources[path]) != expected:
            raise ValueError(f"imported source differs from frozen snapshot: {path}")
    catalogues = dict(base.cq_catalogues)
    catalogues[inputs.target_module_id] = target_catalogue
    for cq_source in catalogues.values():
        if cq_source.path in sources:
            raise ValueError("CQ source path collides with another source")
        sources[cq_source.path] = cq_source.content
        if cq_source.path != target_catalogue.path:
            imported[cq_source.path] = cq_source.sha256
    owned = (target_module, target_shape, target_catalogue.path)
    source_hashes = {path: digest(content) for path, content in sources.items()}
    source_hashes.update({path: digest(content) for path, content in all_modules.items()
                          if path in linked_hashes})
    source_hash = candidate_tree_identity(source_hashes)
    shape_check = combined_rdf_input(
        "@publication/combined_shapes.nt", shape_modules,
        max_triples=base.policy.max_triples, format="nt",
    )
    check_input: ValidationInput = replace(
        base, modules=modules, shapes=shape_check,
        abox=RdfInput("@publication/proposal_abox.ttl", model.abox.encode("utf-8"),
                      digest(model.abox.encode("utf-8"))),
        cqs=(*base.cqs, *new_cqs), cq_catalogues=catalogues,
        policy=replace(base.policy, require_reviewed=True, require_shapes=True),
        shapes_origin="reviewed-modelling-draft",
        shapes_review_revision=shapes_review_revision,
        accepted_examples=tuple(fixtures),
        current_sample_expectations=current_sample_expectations,
        candidate_tree_sha256=source_hash, candidate_owned_paths=owned,
        candidate_source_hashes=source_hashes,
        candidate_shape_modules=shape_modules,
    )
    combined = Graph()
    for module_source in modules:
        combined.parse(data=module_source.content, format=module_source.format)
    owned_terms = tuple(sorted(term for term in declared_terms(combined)
                               if term.startswith(inputs.owned_namespaces)))
    check_input = replace(check_input, owned_terms=owned_terms)
    output_bytes = canonical_rdf_input("generated/combined.nt", combined,
                                      format="nt").content
    return PublicationCandidate(repository, branch, expected_head, thread_id,
                                draft_item_id, draft_revision, owner_id, project_id, sources,
                                imported, {"generated/combined.nt": output_bytes},
                                check_input, shapes_review_revision)


async def reviewed_thread_candidate(
    service: ThreadService, thread_id: str, scope: ThreadScope, *,
    expected_revision: int, draft_item_id: str, draft_revision: int,
    expected_head: str, repository: str,
    reviewed_cqs: Mapping[str, ExpectedAnswer], shapes_review_revision: str,
    reviewed_current_cqs: Mapping[str, ExpectedAnswer] | None = None,
    reviewed_fixtures: Mapping[str, Mapping[str, ExpectedAnswer]] | None = None,
    check_frozen_sources: CheckFrozenSources | None = None,
) -> PublicationCandidate:
    repo = service.repository
    await repo.recover_item(thread_id, scope)
    thread = await repo.get(thread_id, scope)
    current = {"item_id": draft_item_id, "revision": draft_revision}
    if (thread["revision"] != expected_revision or thread.get("current_draft") != current
            or thread.get("task") != "datamodel" or thread.get("status") != "accepted"):
        raise ThreadConflict("publication requires the current reviewed owner draft", thread)
    draft = await repo.items.find_one({"thread_id": thread_id, "item_id": draft_item_id,
                                       "type": "draft"})
    review = await repo.items.find_one({"thread_id": thread_id, "type": "model_review",
                                        "body.draft_item_id": draft_item_id,
                                        "body.draft_revision": draft_revision,
                                        "body.decision": "reviewed",
                                        "body.reviewer_id": scope.owner_id})
    if draft is None or review is None:
        raise ThreadConflict("current draft has no owner review receipt", thread)
    if draft.get("body", {}).get("attempt_id") != thread.get("current_attempt_id"):
        raise ThreadConflict("draft belongs to another modelling attempt", thread)
    prepared = prepared_run(thread["work"]["prepared"])
    if not isinstance(prepared, PreparedModellingRun):
        raise TypeError("thread work is not a frozen modelling run")
    output = ModellingOutput.model_validate_json(json.dumps(draft["body"]["content"]))
    await require_draft_sources(service, scope, prepared, output, check_frozen_sources)
    if (review["body"]["input_sha256"] != prepared.input_sha256
            or review["body"]["prompt_sha256"] != prepared.prompt_sha256):
        raise ThreadConflict("review receipt belongs to another prepared draft", thread)
    selected = selected_proposals(prepared, output)
    durable = selected.model_stage.candidate if selected.model is not None and selected.model_stage else None
    if durable is None:
        raise ValueError("reviewed draft has no checked candidate")
    return await asyncio.to_thread(run_bounded, build_publication_candidate, (),
                                   seconds=prepared.inputs.base.policy.max_seconds,
                                   label="publication candidate build", kwargs={
        "prepared": prepared, "output": output, "durable": durable,
        "repository": repository, "branch": thread["branch"],
        "expected_head": expected_head, "thread_id": thread_id,
        "draft_item_id": draft_item_id, "draft_revision": draft_revision,
        "owner_id": scope.owner_id, "project_id": scope.project_id,
        "reviewed_cqs": reviewed_cqs,
        "reviewed_current_cqs": reviewed_current_cqs,
        "shapes_review_revision": shapes_review_revision,
        "reviewed_fixtures": reviewed_fixtures,
    })
