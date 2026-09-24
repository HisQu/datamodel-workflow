"""Rebuild a reviewed thread's final publication from its frozen Mode A inputs."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Mapping
from dataclasses import asdict, replace
from multiprocessing.connection import Connection
from typing import Any

from rdflib import Graph

from .datamodel_snapshots.models import ArtifactRole, SnapshotManifest
from .generation.modelling import PreparedModellingRun
from .generation.modelling_output import (
    DurableCandidate,
    DurableRdfFile,
    ModellingOutput,
)
from .generation.stages.modelling import ModelProposal, PlanProposal
from .publishing import PublicationCandidate, identity
from .threads.models import ThreadScope
from .threads.prepared import prepared_run
from .threads.repository import ThreadConflict
from .threads.service import ThreadService
from .validation.bounded import disable_network, run_bounded
from .validation.identity import candidate_tree_identity, digest
from .validation.models import (
    CompetencyQuestion,
    ContentInput,
    ExpectedAnswer,
    RdfInput,
    ValidationInput,
)
from .validation.rdf import canonical_rdf_input, declared_terms


def _rdf(item: DurableRdfFile) -> RdfInput:
    path = str(item.path)
    content = str(item.content).encode("utf-8")
    expected = str(item.sha256)
    if digest(content) != expected:
        raise ValueError(f"draft candidate bytes changed: {path}")
    return RdfInput(path, content, expected, item.format)


def _catalogue(module_id: str, cqs: tuple[CompetencyQuestion, ...], path: str) -> ContentInput:
    content = json.dumps({"schema_version": 1, "module_id": module_id,
                          "cqs": [asdict(cq) for cq in cqs if cq.module_id == module_id]},
                         ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return ContentInput(path, content, digest(content))


def build_publication_candidate(
    *, prepared: PreparedModellingRun, output: ModellingOutput,
    durable: DurableCandidate, repository: str, branch: str, expected_head: str,
    thread_id: str, draft_item_id: str, draft_revision: int, owner_id: str,
    project_id: str,
    reviewed_cqs: Mapping[str, ExpectedAnswer], shapes_review_revision: str,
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
    plan = next((stage.proposal for stage in reversed(output.stages)
                 if isinstance(stage.proposal, PlanProposal)), None)
    model = next((stage.proposal for stage in reversed(output.stages)
                  if isinstance(stage.proposal, ModelProposal)), None)
    if plan is None or model is None:
        raise ValueError("draft lacks a parsed plan and model")
    questions = {question.id: question for question in plan.questions}
    queries = {query.question_id: query.query for query in model.queries}
    if set(reviewed_cqs) != set(questions) or set(queries) != set(questions):
        raise ValueError("every generated CQ needs an explicit reviewed expectation and query")
    revision = identity({"plan": plan.model_dump(mode="json"),
                         "model": model.model_dump(mode="json")})
    new_cqs = tuple(CompetencyQuestion(
        cq_id=f"proposal:{revision}:{question.id}", question=question.question,
        origin="user-intent-proposal", revision=revision,
        module_id=inputs.target_module_id, scope=question.scope,
        query=queries[question.id], expected=reviewed_cqs[question.id],
        reviewed_revision=reviewed_cqs[question.id].reviewed_revision,
    ) for question in plan.questions)
    fixture_decisions = reviewed_fixtures or {}
    fixtures = []
    known_fixtures = {item.fixture_id for item in inputs.base.accepted_examples}
    if not set(fixture_decisions) <= known_fixtures:
        raise ValueError("reviewed fixture decision references an unknown accepted example")
    for fixture in inputs.base.accepted_examples:
        decisions = fixture_decisions.get(fixture.fixture_id, {})
        required = {question.id for question in plan.questions
                    if question.scope == inputs.base.policy.scope}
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
    base = inputs.base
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
    target_base_catalogue = base.cq_catalogues.get(inputs.target_module_id)
    if target_base_catalogue is None:
        raise ValueError("target module has no pinned CQ catalogue")
    owned_artifacts = {artifact.role: artifact.source for artifact in own.artifacts}
    required_artifacts: tuple[tuple[ArtifactRole, str | None], ...] = (
        ("shapes", target_shape), ("cqs", target_base_catalogue.path))
    for role, path in required_artifacts:
        source = owned_artifacts.get(role)
        if (source is None or source.path != path or source.repository != repository
                or source.commit_sha != expected_head):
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
    target_catalogue = catalogues.get(inputs.target_module_id)
    if target_catalogue is None:
        raise ValueError("target module has no pinned CQ catalogue")
    catalogues[inputs.target_module_id] = _catalogue(
        inputs.target_module_id, (*base.cqs, *new_cqs), target_catalogue.path)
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
    combined_shapes = Graph()
    for shape_source in shape_modules:
        combined_shapes.parse(data=shape_source.content, format=shape_source.format)
    shape_check = canonical_rdf_input("@publication/combined_shapes.nt",
                                      combined_shapes, format="nt")
    check_input: ValidationInput = replace(
        base, modules=modules, shapes=shape_check,
        abox=RdfInput("@publication/proposal_abox.ttl", model.abox.encode("utf-8"),
                      digest(model.abox.encode("utf-8"))),
        cqs=(*base.cqs, *new_cqs), cq_catalogues=catalogues,
        policy=replace(base.policy, require_reviewed=True, require_shapes=True),
        shapes_origin="reviewed-modelling-draft",
        shapes_review_revision=shapes_review_revision,
        accepted_examples=tuple(fixtures),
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


def _candidate_worker(connection: Connection, kwargs: dict[str, Any]) -> None:
    disable_network()
    try:
        connection.send((True, build_publication_candidate(**kwargs)))
    except Exception as error:  # noqa: BLE001 - preserve parser failure from isolated worker
        connection.send((False, str(error)))
    finally:
        connection.close()


def _bounded_candidate(kwargs: dict[str, Any]) -> PublicationCandidate:
    response = run_bounded(_candidate_worker, (kwargs,), seconds=30.0,
                           label="publication candidate build")
    if not isinstance(response, tuple) or len(response) != 2:
        raise ValueError("publication candidate worker returned an invalid result")
    success, result = response
    if success is not True or not isinstance(result, PublicationCandidate):
        raise ValueError(str(result))
    return result


async def reviewed_thread_candidate(
    service: ThreadService, thread_id: str, scope: ThreadScope, *,
    expected_revision: int, draft_item_id: str, draft_revision: int,
    expected_head: str, repository: str,
    reviewed_cqs: Mapping[str, ExpectedAnswer], shapes_review_revision: str,
    reviewed_fixtures: Mapping[str, Mapping[str, ExpectedAnswer]] | None = None,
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
    if (review["body"]["input_sha256"] != prepared.input_sha256
            or review["body"]["prompt_sha256"] != prepared.prompt_sha256):
        raise ThreadConflict("review receipt belongs to another prepared draft", thread)
    durable = next((stage.candidate for stage in reversed(output.stages)
                    if stage.proposal_kind == "model" and stage.candidate), None)
    if durable is None:
        raise ValueError("reviewed draft has no checked candidate")
    return await asyncio.to_thread(_bounded_candidate, {
        "prepared": prepared, "output": output, "durable": durable,
        "repository": repository, "branch": thread["branch"],
        "expected_head": expected_head, "thread_id": thread_id,
        "draft_item_id": draft_item_id, "draft_revision": draft_revision,
        "owner_id": scope.owner_id, "project_id": scope.project_id,
        "reviewed_cqs": reviewed_cqs,
        "shapes_review_revision": shapes_review_revision,
        "reviewed_fixtures": reviewed_fixtures,
    })
