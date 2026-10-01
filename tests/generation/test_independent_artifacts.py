"""Independent proposals remain typed, checked and below full-model authority."""

from __future__ import annotations

from datamodel_workflow.runtime.bounded_execution import run_bounded

from datamodel_workflow.generation.checking import DraftEditScope

from datamodel_workflow.core.errors import InvalidRequest

import json
from dataclasses import replace

import pytest
import yaml

from datamodel_workflow.generation.artifact_checks import check_artifact
from datamodel_workflow.generation.candidate import candidate_shapes, candidate_tbox
from datamodel_workflow.generation.pipelines import (
    resolve_installed_pipeline,
    stage_type_catalogue,
    terminal_artifact_stage_id,
)
from datamodel_workflow.generation.prompts import parse_prompt_set
from datamodel_workflow.generation.stages.artifacts import (
    ABoxProposal,
    SHACLProposal,
    TBoxProposal,
    compose_model_proposal,
    parse_abox,
    parse_model_completion,
    parse_shacl,
    parse_tbox,
)
from tests.support.modelling import EX, model_response, modelling_base, source_document


def _stage(kind: str, inputs: dict[str, str] | None = None) -> dict[str, object]:
    bindings = inputs or {}
    markers = " ".join(f"{{input.{port}}}" for port in bindings)
    return {
        "id": kind,
        "parser": kind,
        "validator": kind,
        "inputs": bindings,
        "messages": [
            {
                "role": "user",
                "template": (
                    "{intent} {sources} {guidelines} {datamodel.relevant} "
                    "{workflow_context} {proposal_schema} " + markers
                ),
            }
        ],
    }


def _recipe(stages: list[dict[str, object]]) -> str:
    return yaml.safe_dump({"schema_version": 2, "id": "split", "stages": stages})


def test_resolver_selects_independent_artifact_and_complete_component_binding() -> None:
    catalogue = {item["type"]: item for item in stage_type_catalogue()}
    for kind in ("tbox", "abox", "shacl"):
        recipe = _recipe([_stage(kind)])
        assert terminal_artifact_stage_id(recipe, kind) == kind
        assert (
            resolve_installed_pipeline(parse_prompt_set(recipe), "datamodel")[0].parser
            == kind
        )
        assert catalogue[kind]["starter_messages"]
    assert catalogue["model"]["starter_messages"]

    composed = _recipe(
        [
            _stage("plan"),
            _stage("tbox", {"plan": "plan"}),
            _stage("abox", {"plan": "plan", "tbox": "tbox"}),
            _stage("shacl", {"tbox": "tbox", "abox": "abox"}),
            _stage(
                "model",
                {"plan": "plan", "tbox": "tbox", "abox": "abox", "shacl": "shacl"},
            ),
        ]
    )
    assert [
        stage.parser
        for stage in resolve_installed_pipeline(
            parse_prompt_set(composed),
            "datamodel",
        )
    ] == ["plan", "tbox", "abox", "shacl", "model"]
    incomplete = parse_prompt_set(
        _recipe(
            [
                _stage("plan"),
                _stage("tbox"),
                _stage("model", {"plan": "plan", "tbox": "tbox"}),
            ]
        )
    )
    frozen_state = incomplete.model_dump_json()
    with pytest.raises(InvalidRequest) as failure:
        resolve_installed_pipeline(incomplete, "datamodel")
    assert failure.value.code == ("recipe.model_parts_incomplete")
    assert incomplete.model_dump_json() == frozen_state


def test_proposal_parsing_and_composition_preserve_exact_bound_bytes() -> None:
    tbox_text = f"@prefix own: <{EX}> .\nown:Petition a <http://www.w3.org/2002/07/owl#Class> .\n"
    abox_text = f"<https://example.org/own#p1> a <{EX}Petition> .\n"
    shacl_text = (
        f"@prefix sh: <http://www.w3.org/ns/shacl#> .\n<{EX}Shape> a sh:NodeShape .\n"
    )
    tbox, issues = parse_tbox(json.dumps({"summary": "TBox", "tbox": tbox_text}))
    assert not issues and tbox is not None
    abox, issues = parse_abox(json.dumps({"summary": "ABox", "abox": abox_text}))
    assert not issues and abox is not None
    shacl, issues = parse_shacl(json.dumps({"summary": "SHACL", "shapes": shacl_text}))
    assert not issues and shacl is not None
    completion, issues = parse_model_completion(
        json.dumps(
            {
                "summary": "Combined",
                "queries": [{"question_id": "q1", "query": "ASK {}"}],
            }
        )
    )
    assert not issues and completion is not None
    model = compose_model_proposal(completion, tbox=tbox, abox=abox, shacl=shacl)
    assert (model.tbox, model.abox, model.shapes) == (tbox_text, abox_text, shacl_text)
    assert model.queries == completion.queries and model.evidence == abox.evidence
    duplicate, issues = parse_model_completion(
        json.dumps(
            {
                "summary": "Bad",
                "queries": [
                    {"question_id": "q1", "query": "ASK {}"},
                    {"question_id": "q1", "query": "ASK {}"},
                ],
            }
        )
    )
    assert duplicate is None and issues


def test_partial_check_reuses_owned_patch_and_rejects_wrong_namespace() -> None:
    base = modelling_base()
    valid = TBoxProposal(
        summary="Own term",
        tbox=(
            f"@prefix own: <{EX}> .\n"
            "@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
            "own:NewClass a owl:Class .\n"
        ),
    )
    report = check_artifact(
        valid,
        base=base,
        sources=(),
        edit=DraftEditScope(target_module_path="own.ttl", owned_namespaces=(EX,)),
        bounded_executor=run_bounded,
    )
    assert report.valid
    built = candidate_tbox(
        valid,
        base_modules=base.modules,
        target_module_path="own.ttl",
        owned_namespaces=(EX,),
        max_triples=base.policy.max_triples,
    )
    assert built.additions_nt and built.modules[1] is base.modules[1]
    outside = TBoxProposal(
        summary="Outside",
        tbox=("<https://other.test/New> a <http://www.w3.org/2002/07/owl#Class> ."),
    )
    rejected = check_artifact(
        outside,
        base=base,
        sources=(),
        edit=DraftEditScope(target_module_path="own.ttl", owned_namespaces=(EX,)),
        bounded_executor=run_bounded,
    )
    assert not rejected.valid and rejected.issues[0].code == "candidate.term_not_owned"


def test_partial_abox_checks_source_evidence_and_frozen_triple_limit() -> None:
    base = modelling_base()
    source = source_document("s1", "Alice petitioned.")
    valid = ABoxProposal(summary="Example", abox=f"<{EX}p1> a <{EX}Petition> .")
    assert check_artifact(
        valid,
        base=base,
        sources=(source,),
        edit=DraftEditScope(target_module_path="own.ttl", owned_namespaces=(EX,)),
        bounded_executor=run_bounded,
    ).valid
    limited = replace(base, policy=replace(base.policy, max_triples=1))
    too_many = ABoxProposal(
        summary="Two",
        abox=(f"<{EX}p1> a <{EX}Petition> .\n<{EX}p2> a <{EX}Petition> ."),
    )
    report = check_artifact(
        too_many,
        base=limited,
        sources=(source,),
        edit=DraftEditScope(target_module_path="own.ttl", owned_namespaces=(EX,)),
        bounded_executor=run_bounded,
    )
    assert not report.valid and report.issues[0].code == "invalid_abox"
    from_model = json.loads(model_response())
    from_model["evidence"][0]["source_id"] = "unselected"
    unsupported = ABoxProposal.model_validate_json(
        json.dumps(
            {
                "summary": "Unselected source",
                "abox": from_model["abox"],
                "evidence": from_model["evidence"],
            }
        )
    )
    report = check_artifact(
        unsupported,
        base=base,
        sources=(source,),
        edit=DraftEditScope(target_module_path="own.ttl", owned_namespaces=(EX,)),
        bounded_executor=run_bounded,
    )
    assert not report.valid and report.issues[0].code == "unknown_source"


def test_partial_shacl_checks_owned_patch_and_meta_syntax() -> None:
    base = modelling_base()
    valid = SHACLProposal(
        summary="Shape",
        shapes=(
            "@prefix sh: <http://www.w3.org/ns/shacl#> .\n"
            f"<{EX}PetitionShape> a sh:NodeShape ; sh:targetClass <{EX}Petition> .\n"
        ),
    )
    report = check_artifact(
        valid,
        base=base,
        sources=(),
        shape_modules=(),
        edit=DraftEditScope(
            target_module_path="own.ttl",
            owned_namespaces=(EX,),
            target_shapes_path="shapes.ttl",
        ),
        bounded_executor=run_bounded,
    )
    assert report.valid, report.issues
    built = candidate_shapes(
        valid,
        shape_modules=(),
        target_shapes_path="shapes.ttl",
        owned_namespaces=(EX,),
        max_triples=base.policy.max_triples,
    )
    assert built.shapes is not None and built.additions_nt
    unsupported = SHACLProposal(
        summary="Unsupported",
        shapes=(
            "@prefix sh: <http://www.w3.org/ns/shacl#> .\n"
            f"<{EX}Shape> a sh:NodeShape ; sh:target <{EX}target> .\n"
        ),
    )
    rejected = check_artifact(
        unsupported,
        base=base,
        sources=(),
        shape_modules=(),
        edit=DraftEditScope(
            target_module_path="own.ttl",
            owned_namespaces=(EX,),
            target_shapes_path="shapes.ttl",
        ),
        bounded_executor=run_bounded,
    )
    assert not rejected.valid and rejected.issues[0].code == "invalid_shacl"


def test_partial_shacl_requires_a_shape_graph_with_nonempty_neighbor() -> None:
    base = modelling_base()
    edit = DraftEditScope(
        target_module_path="own.ttl",
        owned_namespaces=(EX,),
        target_shapes_path="shapes.ttl",
    )
    empty = check_artifact(
        SHACLProposal(summary="Empty shape patch", shapes=""),
        base=base,
        sources=(),
        shape_modules=(),
        edit=edit,
        bounded_executor=run_bounded,
    )
    assert not empty.valid
    assert [issue.code for issue in empty.issues] == ["candidate.shape_graph_required"]
    nonempty = check_artifact(
        SHACLProposal(
            summary="Untargeted shape",
            shapes=(f"<{EX}Shape> a <http://www.w3.org/ns/shacl#NodeShape> ."),
        ),
        base=base,
        sources=(),
        shape_modules=(),
        edit=edit,
        bounded_executor=run_bounded,
    )
    assert nonempty.valid, nonempty.issues
