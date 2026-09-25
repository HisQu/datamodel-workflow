"""Freeze a saved Mode A proposal as a draft extraction contract."""

from __future__ import annotations

from dataclasses import replace

from rdflib import Graph

from ..generation.modelling import PreparedModellingRun
from ..generation.modelling_output import DurableRdfFile, ModellingOutput
from ..generation.pipelines import terminal_model_stage_ids
from ..generation.prompts import PromptSource
from ..generation.stages.modelling import ModelProposal, PlanProposal, proposal_revision
from ..rdf import RdfInput, combined_rdf_input, declared_terms, parse_rdf, verify_file
from ..threads.models import ModellingDraftRef
from ..validation.catalogue import candidate_cq_catalogue
from ..validation.identity import candidate_tree_identity, digest
from ..validation.models import CompetencyQuestion, ContentInput, ValidationPolicy
from .candidate import ExtractionCandidate, prepare_candidate


def _rdf(item: DurableRdfFile) -> RdfInput:
    content = item.content.encode("utf-8")
    value = RdfInput(item.path, content, item.sha256, item.format)
    verify_file(value)
    return value


def candidate_from_modelling(
    prepared: PreparedModellingRun, output: ModellingOutput, *,
    prompt_source: PromptSource, prompt_text: str, policy: ValidationPolicy,
    model_draft: ModellingDraftRef,
) -> ExtractionCandidate:
    """Use exact saved proposal bytes without treating them as published sources."""
    if (output.input_sha256 != prepared.input_sha256
            or output.prompt_sha256 != prepared.prompt_sha256):
        raise ValueError("modelling draft differs from its frozen attempt")
    if output.status != "proposed" or not output.report.valid:
        raise ValueError("modelling draft needs a technically valid saved proposal")
    plan_id, model_id = terminal_model_stage_ids(prepared.prompt_yaml)
    plan = next((stage.proposal for stage in output.stages
                 if stage.stage_id == plan_id and stage.report.valid
                 and isinstance(stage.proposal, PlanProposal)), None)
    model_stage = next((stage for stage in output.stages
                        if stage.stage_id == model_id and stage.report.valid
                        and isinstance(stage.proposal, ModelProposal)
                        and stage.candidate), None)
    if plan is None or model_stage is None or not isinstance(model_stage.proposal, ModelProposal):
        raise ValueError("modelling draft needs a saved plan and model candidate")
    model = model_stage.proposal
    durable = model_stage.candidate
    assert durable is not None
    if not durable.modules or not durable.shape_modules:
        raise ValueError("modelling draft lacks candidate model or shape source files")
    modules = tuple(_rdf(item) for item in durable.modules)
    shape_modules = tuple(_rdf(item) for item in durable.shape_modules)
    base = prepared.inputs.base
    target_id = prepared.inputs.target_module_id
    if base.manifest_json is None:
        raise ValueError("modelling base needs a pinned manifest")
    queries = {item.question_id: item.query for item in model.queries}
    if set(queries) != {item.id for item in plan.questions}:
        raise ValueError("every proposed question needs an executable query")
    revision = proposal_revision(plan, model)
    proposed = tuple(CompetencyQuestion(
        cq_id=f"proposal:{revision}:{question.id}", question=question.question,
        origin="user-intent-proposal", revision=revision, module_id=target_id,
        scope=question.scope, query=queries[question.id],
    ) for question in plan.questions)
    cqs = (*base.cqs, *proposed)
    target_catalogue = candidate_cq_catalogue(
        base, target_id, prepared.inputs.target_cqs_path, proposed,
    )
    catalogues: dict[str, ContentInput] = dict(base.cq_catalogues)
    catalogues[target_id] = target_catalogue
    source_hashes = {item.path: item.sha256 for item in (*modules, *shape_modules)}
    source_hashes.update({item.path: item.sha256 for item in catalogues.values()})
    if len(source_hashes) != len(modules) + len(shape_modules) + len(catalogues):
        raise ValueError("draft model, shape and CQ source paths overlap")
    target_shape = prepared.inputs.target_shapes_path
    owned = (str(prepared.inputs.target_module_path), target_catalogue.path,
             *((str(target_shape),) if target_shape is not None else ()))
    shapes = combined_rdf_input(
        "@extraction/combined-shapes.nt", shape_modules,
        max_triples=policy.max_triples, format="nt",
    )
    ontology = Graph()
    for module in modules:
        ontology += parse_rdf(module, policy.max_triples)
        if len(ontology) > policy.max_triples:
            raise ValueError("draft ontology exceeds configured triple limit")
    owned_terms = tuple(sorted(term for term in declared_terms(ontology)
                               if term.startswith(prepared.inputs.owned_namespaces)))
    contract = replace(
        base, modules=modules, shapes=shapes, cqs=cqs, cq_catalogues=catalogues,
        owned_terms=owned_terms,
        policy=policy, candidate_tree_sha256=candidate_tree_identity(source_hashes),
        candidate_source_hashes=source_hashes, candidate_owned_paths=owned,
        candidate_shape_modules=shape_modules,
        shapes_origin=f"modelling-draft:{revision}", shapes_review_revision=None,
        abox=RdfInput("@extraction/empty-abox.nt", b"", digest(b""), "nt"),
    )
    return prepare_candidate(
        prompt_source=prompt_source, prompt_text=prompt_text, contract=contract,
        model_draft=model_draft,
    )
