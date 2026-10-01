"""Saved stage inputs keep their origin while a new recipe consumes their value."""

from datamodel_workflow.runtime.bounded_execution import run_bounded

from tests.support.modelling import modelling_reuse

from datamodel_workflow.generation.checking import DraftEditScope
from datamodel_workflow.generation.verification import VerificationBindings

from datamodel_workflow.generation.execution import ProviderExecution
from datamodel_workflow.generation.modelling import CheckpointPersistence

import json

import pytest
from pydantic import ValidationError
import yaml
from gta.completion import (
    CompletionResponse,
    CompletionService,
    Message,
    MockAdapter,
    Usage,
)

from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest
from datamodel_workflow.core.content_hash import json_sha256, utf8_sha256
from datamodel_workflow.generation.modelling import prepare_modelling, run_modelling
from datamodel_workflow.generation.context import AnnotationDraft
from datamodel_workflow.generation.modelling_output import (
    bound_model_plan,
    encode_modelling_result,
    selected_proposals,
)
from datamodel_workflow.generation.modelling_evaluation import assessment_inputs
from datamodel_workflow.generation.modelling_checkpoint import ModellingCheckpoint
from datamodel_workflow.generation.pipelines import resolve_installed_pipeline
from datamodel_workflow.generation.prompts import (
    bundled_modelling_prompt,
    parse_prompt_set,
)
from datamodel_workflow.core.artifacts import SavedArtifactOrigin
from datamodel_workflow.generation.saved_artifacts import (
    SelectedSavedArtifact,
    annotation_collection,
    bound_artifact_ref,
    bound_proposal,
)
from datamodel_workflow.generation.stages.artifacts import (
    ABoxProposal,
    SHACLProposal,
    TBoxProposal,
)
from datamodel_workflow.generation.stages.assessments import (
    AssessedArtifact,
    AssessmentProposal,
)
from datamodel_workflow.core.artifacts import artifact_ref
from datamodel_workflow.generation.stages.modelling import (
    CQProposal,
    ModelProposal,
    PlanProposal,
)
from datamodel_workflow.generation.verification import verify_abox
from tests.support.modelling import (
    EX,
    SOURCE,
    artifact_response,
    artifact_stage,
    model_response,
    modelling_base,
    modelling_inputs,
    plan_response,
)


def _plan_selection() -> SelectedSavedArtifact:
    proposal = PlanProposal.model_validate_json(plan_response())
    return SelectedSavedArtifact(
        alias="saved_plan",
        kind="plan",
        origin=SavedArtifactOrigin(
            thread_id="original-thread",
            attempt_id="original-attempt",
            item_id="original-checkpoint",
            stage_id="plan",
            sha256=json_sha256(proposal.model_dump(mode="json")),
            created_at="2026-09-29T10:00:00Z",
        ),
        proposal=proposal,
    )


def _model_from_saved_plan() -> str:
    recipe = yaml.safe_load(bundled_modelling_prompt())
    model = recipe["stages"][1]
    model["inputs"] = {"plan": "external.saved_plan"}
    model["messages"][-1]["template"] = model["messages"][-1]["template"].replace(
        "{input.plan}",
        "{input.plan}",
    )
    recipe["stages"] = [model]
    recipe["external_inputs"] = {"saved_plan": "plan"}
    return yaml.safe_dump(recipe)


def test_saved_alias_is_typed_but_original_producer_is_not_rewritten() -> None:
    recipe = _model_from_saved_plan()
    stages = resolve_installed_pipeline(parse_prompt_set(recipe), "datamodel")
    assert stages[0].depends_on == ()
    selected = _plan_selection()
    ref = bound_artifact_ref(
        (selected,), "external.saved_plan", "plan", selected.proposal
    )
    assert ref.producer_id == "plan"
    assert ref.origin == selected.origin
    assert ref.sha256 == selected.origin.sha256
    assert (
        json.loads(ref.model_dump_json())["origin"]["attempt_id"] == "original-attempt"
    )
    with pytest.raises(ValidationError) as failure:
        SelectedSavedArtifact.model_validate_json(
            json.dumps(
                {
                    **selected.model_dump(mode="json"),
                    "origin": {
                        **selected.origin.model_dump(mode="json"),
                        "sha256": "0" * 64,
                    },
                }
            )
        )
    assert {(error["type"], error["loc"]) for error in failure.value.errors()} == {
        ("value_error", ())
    }


@pytest.mark.asyncio
async def test_external_plan_is_the_frozen_plan_for_model_selection() -> None:
    selected = _plan_selection()
    prepared = prepare_modelling(
        modelling_inputs(reuse=modelling_reuse(selected_artifacts=(selected,))),
        prompt_yaml=_model_from_saved_plan(),
        source=SOURCE,
    )
    adapter = MockAdapter(
        [
            CompletionResponse(
                message=Message(role="assistant", content=model_response()),
                usage=Usage(input_tokens=100, output_tokens=100),
            )
        ]
    )
    leaves = []

    async def save(leaf, pause_after):
        leaves.append(ModellingCheckpoint.model_validate_json(leaf.model_dump_json()))

    result = await run_modelling(
        prepared,
        execution=ProviderExecution(CompletionService(adapter)),
        checkpoint=CheckpointPersistence(run_id="new-attempt", on_checkpoint=save),
        bounded_executor=run_bounded,
    )
    assert result.status == "proposed", result.stages[-1].report
    output = encode_modelling_result(prepared, result)
    assert output.selected_plan_stage_id == "external.saved_plan"
    assert bound_model_plan(prepared, output) == selected.proposal
    assert selected_proposals(prepared, output).plan == selected.proposal
    assert len(adapter.requests) == 1
    resumed = await run_modelling(
        prepared,
        execution=ProviderExecution(None),
        checkpoint=CheckpointPersistence(
            run_id="new-attempt", resume=tuple(leaves), on_checkpoint=save
        ),
        bounded_executor=run_bounded,
    )
    assert encode_modelling_result(prepared, resumed) == output


def test_old_frozen_json_has_no_new_selection_or_origin_fields() -> None:
    assert "selected_artifacts" not in modelling_inputs().model_dump_json()
    assert (
        "external_inputs"
        not in parse_prompt_set(bundled_modelling_prompt()).model_dump_json()
    )
    selected = _plan_selection()
    assert (
        "origin"
        not in bound_artifact_ref(
            (), "plan", "plan", selected.proposal
        ).model_dump_json()
    )
    assert artifact_ref(
        "plan", "plan", selected.proposal
    ).model_dump_json() == json.dumps(
        {
            "producer_id": "plan",
            "kind": "plan",
            "sha256": selected.origin.sha256,
        },
        separators=(",", ":"),
    )


@pytest.fixture(scope="module")
def saved_parts():
    proposals = {
        "tbox": TBoxProposal.model_validate_json(artifact_response("tbox")),
        "abox": ABoxProposal.model_validate_json(artifact_response("abox")),
        "shacl": SHACLProposal.model_validate_json(artifact_response("shacl")),
    }
    proposals["verification"] = verify_abox(
        proposals["tbox"],
        proposals["abox"],
        proposals["shacl"],
        base=modelling_base(),
        shape_modules=(),
        edit=DraftEditScope(
            target_module_path="own.ttl",
            owned_namespaces=(EX,),
            target_shapes_path="shapes.ttl",
        ),
        bindings=VerificationBindings(
            tbox_stage_id="tbox", abox_stage_id="abox", shacl_stage_id="shacl"
        ),
        bounded_executor=run_bounded,
    )
    return proposals


def _selection(kind, proposal, *, attempt="original-attempt"):
    return SelectedSavedArtifact(
        alias=f"saved_{kind}",
        kind=kind,
        origin=SavedArtifactOrigin(
            thread_id="original-thread",
            attempt_id=attempt,
            item_id=f"{attempt}:checkpoint:{kind}",
            stage_id=kind,
            sha256=json_sha256(proposal.model_dump(mode="json")),
        ),
        proposal=proposal,
    )


@pytest.mark.parametrize(
    "kind",
    [
        "annotations",
        "cqs",
        "plan",
        "tbox",
        "abox",
        "shacl",
        "model",
        "verification",
        "assessment",
    ],
)
def test_every_saved_kind_roundtrips_as_a_typed_exact_value(kind, saved_parts):
    proposals = {
        "annotations": annotation_collection(
            (
                source.source_id,
                source.document,
                AnnotationDraft(header=(), subentries=()),
            )
            for source in modelling_inputs().evidence.sources
        ),
        **saved_parts,
        "plan": _plan_selection().proposal,
        "cqs": CQProposal(questions=_plan_selection().proposal.questions),
        "model": ModelProposal.model_validate_json(model_response()),
        "assessment": AssessedArtifact(
            target=artifact_ref("abox", "abox", saved_parts["abox"]),
            assessment=AssessmentProposal(summary="Review", findings=()),
        ),
    }
    selected = _selection(kind, proposals[kind])
    restored = SelectedSavedArtifact.model_validate_json(selected.model_dump_json())
    assert restored == selected
    assert type(restored.proposal) is type(selected.proposal)
    ref = bound_artifact_ref(
        (selected,), f"external.saved_{kind}", kind, selected.proposal
    )
    assert ref.producer_id == kind and ref.origin == selected.origin
    assert (
        bound_proposal((restored,), f"external.saved_{kind}", {}) == selected.proposal
    )
    if kind == "annotations":
        expected = [
            {
                "source_id": source.source_id,
                "document": source.document.model_dump(mode="json"),
                "annotation": {"header": [], "subentries": []},
            }
            for source in modelling_inputs().evidence.sources
        ]
        assert json.loads(selected.proposal.model_dump_json()) == expected
        assert selected.origin.sha256 == json_sha256(expected)


def test_saved_verifier_matches_only_its_original_attempt_or_exact_external_refs(
    saved_parts,
):
    target = _selection("abox", saved_parts["abox"])
    verifier = _selection("verification", saved_parts["verification"])
    stage = artifact_stage("ai_review")
    stage["inputs"] = {
        "abox": "external.saved_abox",
        "verification": "external.saved_verification",
    }
    stage["messages"][-1]["template"] += " {input.abox} {input.verification}"
    parsed = parse_prompt_set(
        yaml.safe_dump(
            {
                "schema_version": 2,
                "id": "saved_review",
                "stages": [stage],
                "external_inputs": {
                    "saved_abox": "abox",
                    "saved_verification": "verification",
                },
            }
        )
    )
    resolved = resolve_installed_pipeline(parsed, "datamodel")[0]
    artifacts = {
        "external.saved_abox": target.proposal,
        "external.saved_verification": verifier.proposal,
    }
    target_ref, _, verification_ref, _ = assessment_inputs(
        resolved, artifacts, (target, verifier)
    )
    assert (
        target_ref.origin == target.origin
        and verification_ref.origin == verifier.origin
    )
    other = _selection("abox", target.proposal, attempt="another-attempt")
    frozen_state = (
        target.model_dump_json(),
        other.model_dump_json(),
        verifier.model_dump_json(),
    )
    with pytest.raises(InvalidRequest) as failure:
        assessment_inputs(resolved, artifacts, (other, verifier))
    assert failure.value.code == ("modelling.assessment_verification_target_mismatch")
    assert (
        target.model_dump_json(),
        other.model_dump_json(),
        verifier.model_dump_json(),
    ) == frozen_state
    with pytest.raises(InvalidRequest) as failure:
        prepare_modelling(
            modelling_inputs(
                reuse=modelling_reuse(selected_artifacts=(other, verifier))
            ),
            prompt_yaml=yaml.safe_dump(parsed.model_dump(mode="json")),
            source=SOURCE,
        )
    assert failure.value.code == ("modelling.assessment_verification_target_mismatch")
    external_report = verifier.proposal.model_copy(update={"abox": target_ref})
    external_verifier = _selection(
        "verification", external_report, attempt="later-attempt"
    )
    artifacts["external.saved_verification"] = external_report
    assert (
        assessment_inputs(resolved, artifacts, (target, external_verifier))[0]
        == target_ref
    )
    frozen_state = (
        target.model_dump_json(),
        other.model_dump_json(),
        external_verifier.model_dump_json(),
    )
    with pytest.raises(InvalidRequest) as failure:
        assessment_inputs(resolved, artifacts, (other, external_verifier))
    assert failure.value.code == ("modelling.assessment_verification_target_mismatch")
    assert (
        target.model_dump_json(),
        other.model_dump_json(),
        external_verifier.model_dump_json(),
    ) == frozen_state


@pytest.mark.parametrize(
    "fault", ["missing_selection", "wrong_kind", "unused_alias", "unknown_alias"]
)
def test_external_aliases_reject_missing_mistyped_unused_and_unknown_inputs(fault):
    recipe = yaml.safe_load(_model_from_saved_plan())
    selected = (_plan_selection(),)
    if fault == "missing_selection":
        selected = ()
    elif fault == "wrong_kind":
        recipe["external_inputs"]["saved_plan"] = "abox"
    elif fault == "unused_alias":
        recipe["external_inputs"]["extra"] = "plan"
    else:
        recipe["stages"][0]["inputs"]["plan"] = "external.unknown"
    with pytest.raises(
        ValidationError
        if fault in {"unused_alias", "unknown_alias"}
        else InvalidRequest
    ) as failure:
        prepare_modelling(
            modelling_inputs(reuse=modelling_reuse(selected_artifacts=selected)),
            prompt_yaml=yaml.safe_dump(recipe),
            source=SOURCE,
        )
    if fault in {"unused_alias", "unknown_alias"}:
        assert {(error["type"], error["loc"]) for error in failure.value.errors()} == {
            ("value_error", ())
        }
    else:
        assert failure.value.code == (
            "recipe.saved_artifact_bindings_mismatch"
            if fault == "missing_selection"
            else "recipe.input_kind_mismatch"
        )


def test_verification_api_rejects_ref_of_unrelated_proposal(saved_parts):
    frozen_state = tuple(
        (kind, value.model_dump_json()) for kind, value in saved_parts.items()
    )
    with pytest.raises(IntegrityViolation) as failure:
        verify_abox(
            saved_parts["tbox"],
            saved_parts["abox"],
            saved_parts["shacl"],
            base=modelling_base(),
            shape_modules=(),
            edit=DraftEditScope(
                target_module_path="own.ttl",
                owned_namespaces=(EX,),
                target_shapes_path="shapes.ttl",
            ),
            bindings=VerificationBindings(
                tbox_stage_id="tbox",
                abox_stage_id="abox",
                shacl_stage_id="shacl",
                tbox_ref=artifact_ref("tbox", "tbox", {"unrelated": "value"}),
            ),
            bounded_executor=run_bounded,
        )
    assert failure.value.code == ("integrity_violation")
    assert (
        tuple((kind, value.model_dump_json()) for kind, value in saved_parts.items())
        == frozen_state
    )


def test_saved_verifier_cannot_check_a_plan(saved_parts):
    stage = artifact_stage("ai_review")
    stage["inputs"] = {
        "plan": "external.saved_plan",
        "verification": "external.saved_verification",
    }
    stage["messages"][-1]["template"] += " {input.plan} {input.verification}"
    frozen_state = json.dumps(stage, sort_keys=True)
    with pytest.raises(InvalidRequest) as failure:
        prepare_modelling(
            modelling_inputs(
                reuse=modelling_reuse(
                    selected_artifacts=(
                        _plan_selection(),
                        _selection("verification", saved_parts["verification"]),
                    )
                )
            ),
            prompt_yaml=yaml.safe_dump(
                {
                    "schema_version": 2,
                    "id": "invalid_review",
                    "stages": [stage],
                    "external_inputs": {
                        "saved_plan": "plan",
                        "saved_verification": "verification",
                    },
                }
            ),
            source=SOURCE,
        )
    assert failure.value.code == ("recipe.verification_target_unsupported")
    assert json.dumps(stage, sort_keys=True) == frozen_state


@pytest.mark.parametrize("timestamp", ["invalid", "2026-09-29", "2026-09-29T10:00:00"])
def test_origin_rejects_invalid_or_unzoned_timestamp(timestamp):
    with pytest.raises(ValueError):
        SavedArtifactOrigin.model_validate(
            {
                **_plan_selection().origin.model_dump(),
                "created_at": timestamp,
            }
        )


@pytest.mark.asyncio
async def test_execution_rejects_self_consistent_missing_selection_before_provider():
    prepared = prepare_modelling(
        modelling_inputs(
            reuse=modelling_reuse(selected_artifacts=(_plan_selection(),))
        ),
        prompt_yaml=_model_from_saved_plan(),
        source=SOURCE,
    )
    inputs = prepared.inputs.model_copy(
        update={
            "reuse": prepared.inputs.reuse.model_copy(update={"selected_artifacts": ()})
        }
    )
    input_sha256 = utf8_sha256(inputs.model_dump_json())
    workflow = prepared.resolved_workflow.model_copy(
        update={"input_sha256": input_sha256}
    )
    malformed = prepared.model_copy(
        update={
            "inputs": inputs,
            "input_sha256": input_sha256,
            "resolved_workflow": workflow,
            "resolved_workflow_sha256": json_sha256(workflow.model_dump(mode="json")),
        }
    )
    adapter = MockAdapter([])
    with pytest.raises(IntegrityViolation) as failure:
        await run_modelling(
            malformed,
            execution=ProviderExecution(CompletionService(adapter)),
            bounded_executor=run_bounded,
        )
    assert failure.value.code == ("integrity_violation")
    assert not adapter.requests
