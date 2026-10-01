"""Independent artifacts and exact composition through the shared run loop."""

from datamodel_workflow.runtime.bounded_execution import run_bounded

from tests.support.modelling import (
    modelling_execution,
    modelling_instruction,
    modelling_reuse,
)
from datamodel_workflow.generation.limits import RunLimits

from datamodel_workflow.generation.execution import ProviderExecution

import json

import pytest
from pydantic import ValidationError
import yaml
from gta.completion import (
    CompletionResponse,
    CompletionService,
    Message,
    MockAdapter,
    RetryPolicy,
    Usage,
)
from gta.completion.errors import RateLimitedError

from datamodel_workflow.generation.modelling import (
    PriorModellingProposal,
    SelectedCQs,
    prepare_modelling,
    run_modelling,
)
from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest
from datamodel_workflow.generation.modelling_output import (
    ModellingOutput,
    encode_modelling_result,
    selected_artifact_proposal,
    selected_proposals,
)
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.generation.prompts import bundled_modelling_prompt
from datamodel_workflow.generation.starters import build_starters
from datamodel_workflow.generation.stages.artifacts import (
    ABoxProposal,
    SHACLProposal,
    TBoxProposal,
    parse_model_completion,
)
from datamodel_workflow.generation.stages.modelling import CQProposal, PlanProposal
from tests.support.modelling import (
    SOURCE,
    artifact_recipe,
    artifact_response,
    model_response,
    modelling_inputs,
    plan_response,
)
from tests.support.modelling import cq_first_recipe


def _response(value: str) -> CompletionResponse:
    return CompletionResponse(
        message=Message(role="assistant", content=value),
        usage=Usage(input_tokens=100, output_tokens=100),
    )


def test_existing_output_json_omits_new_partial_identity_when_unset() -> None:
    for kind in ("cqs", "datamodel"):
        output = ModellingOutput(
            kind=kind,
            status="needs_review",
            input_sha256="a" * 64,
            prompt_sha256="b" * 64,
            report=StageReport(valid=False),
            stages=(),
            assistant_messages=(),
        )
        assert "selected_artifact_stage_id" not in json.loads(output.model_dump_json())


@pytest.mark.parametrize(
    "kind,proposal_type",
    [
        ("tbox", TBoxProposal),
        ("abox", ABoxProposal),
        ("shacl", SHACLProposal),
    ],
)
@pytest.mark.asyncio
async def test_independent_artifact_is_checked_saved_and_selected(
    kind, proposal_type
) -> None:
    prepared = prepare_modelling(
        modelling_inputs(), prompt_yaml=artifact_recipe(kind), source=SOURCE
    )
    adapter = MockAdapter([_response(artifact_response(kind))])
    result = await run_modelling(
        prepared,
        execution=ProviderExecution(CompletionService(adapter)),
        bounded_executor=run_bounded,
    )
    assert result.status == "proposed", result.stages[-1].report
    assert len(adapter.requests) == 1
    assert result.stages[-1].candidate is None
    output = encode_modelling_result(prepared, result)
    assert output.kind == kind
    assert output.selected_artifact_stage_id == kind
    assert output.selected_cq_stage_id is None
    assert output.selected_plan_stage_id is None
    assert output.selected_model_stage_id is None
    assert output.stages[-1].proposal_kind == kind
    assert isinstance(selected_artifact_proposal(prepared, output), proposal_type)
    assert json.loads(output.model_dump_json()) == output.model_dump(mode="json")
    assert isinstance(
        ModellingOutput.model_validate_json(output.model_dump_json())
        .stages[-1]
        .proposal,
        proposal_type,
    )
    changed = output.model_copy(update={"selected_artifact_stage_id": "other"})
    frozen_state = changed.model_dump_json()
    with pytest.raises(IntegrityViolation) as failure:
        selected_artifact_proposal(prepared, changed)
    assert failure.value.code == ("integrity_violation")
    assert changed.model_dump_json() == frozen_state


@pytest.mark.asyncio
async def test_partial_provider_failure_malformed_response_and_budget() -> None:
    prepared = prepare_modelling(
        modelling_inputs(), prompt_yaml=artifact_recipe("tbox"), source=SOURCE
    )
    failed = await run_modelling(
        prepared,
        execution=ProviderExecution(
            CompletionService(
                MockAdapter([RateLimitedError(retry_after=60)]),
                policy=RetryPolicy(max_attempts=1),
            )
        ),
        bounded_executor=run_bounded,
    )
    assert failed.status == "needs_review"
    assert failed.stages[-1].report.issues[0].code == "rate_limited"
    malformed = await run_modelling(
        prepared,
        execution=ProviderExecution(
            CompletionService(MockAdapter([_response('{"summary":"bad"}')]))
        ),
        bounded_executor=run_bounded,
    )
    assert malformed.status == "needs_review"
    assert (
        selected_artifact_proposal(
            prepared, encode_modelling_result(prepared, malformed)
        )
        is None
    )
    two_stages = yaml.safe_load(artifact_recipe("tbox"))
    abox_stage = yaml.safe_load(artifact_recipe("abox"))["stages"][0]
    abox_stage["inputs"] = {"tbox": "tbox"}
    abox_stage["messages"][-1]["template"] += "\nBound TBox: {input.tbox}"
    two_stages["stages"].append(abox_stage)
    budget_adapter = MockAdapter([_response(artifact_response("tbox"))])
    budgeted = await run_modelling(
        prepare_modelling(
            modelling_inputs(
                execution=modelling_execution(
                    limits=RunLimits(
                        **{
                            **modelling_execution().limits.model_dump(),
                            "max_total_provider_calls": 1,
                        }
                    )
                )
            ),
            prompt_yaml=yaml.safe_dump(two_stages),
            source=SOURCE,
        ),
        execution=ProviderExecution(CompletionService(budget_adapter)),
        bounded_executor=run_bounded,
    )
    assert budgeted.status == "needs_review"
    assert budgeted.stages[-1].report.issues[0].code == "run_budget_exceeded"
    assert len(budget_adapter.requests) == 1


@pytest.mark.asyncio
async def test_composed_model_preserves_exact_parts_and_checks_full_candidate() -> None:
    modern = build_starters(SOURCE, bundled_modelling_prompt())[0]
    recipe = yaml.safe_dump(modern.prompt_set.model_dump(mode="json"), sort_keys=False)
    prepared = prepare_modelling(modelling_inputs(), prompt_yaml=recipe, source=SOURCE)
    adapter = MockAdapter(
        [
            _response(value)
            for value in (
                plan_response(),
                artifact_response("tbox"),
                artifact_response("abox"),
                artifact_response("shacl"),
                artifact_response("model"),
            )
        ]
    )
    result = await run_modelling(
        prepared,
        execution=ProviderExecution(CompletionService(adapter)),
        bounded_executor=run_bounded,
    )
    assert result.status == "proposed", result.stages[-1].report
    assert [stage.stage_id for stage in result.stages] == [
        "plan",
        "tbox",
        "abox",
        "shacl",
        "model",
    ]
    assert len(adapter.requests) == 5
    assert result.stages[-1].candidate is not None
    output = encode_modelling_result(prepared, result)
    selected = selected_proposals(prepared, output)
    assert selected.model is not None
    original = json.loads(model_response())
    assert selected.model.tbox == original["tbox"]
    assert selected.model.abox == original["abox"]
    assert selected.model.shapes == original["shapes"]
    abox = ABoxProposal.model_validate_json(artifact_response("abox"))
    assert selected.model.evidence == abox.evidence
    assert parse_model_completion(model_response())[0] is None


def test_prior_partial_artifact_is_typed_and_in_correction_context() -> None:
    proposal = TBoxProposal.model_validate_json(artifact_response("tbox"))
    prior = PriorModellingProposal(
        artifact_ref="draft:1:sha256",
        artifact_kind="tbox",
        artifact=proposal,
    )
    assert (
        PriorModellingProposal.model_validate_json(prior.model_dump_json()).artifact
        == proposal
    )
    inputs = modelling_inputs(
        instruction=modelling_instruction(
            correction="Keep the petitioner term.", prior_proposal=prior
        )
    )
    prepared = prepare_modelling(
        inputs, prompt_yaml=artifact_recipe("tbox"), source=SOURCE
    )
    from datamodel_workflow.generation.modelling import first_modelling_stage_messages

    message = str(first_modelling_stage_messages(prepared)[0][1])
    assert "draft:1:sha256" in message
    assert "petitioner" in message
    with pytest.raises(ValidationError) as failure:
        PriorModellingProposal(
            artifact_ref="draft:1", artifact_kind="abox", artifact=proposal
        )
    assert {(error["type"], error["loc"]) for error in failure.value.errors()} == {
        ("value_error", ())
    }


@pytest.mark.asyncio
async def test_revising_prior_model_into_standalone_artifact_has_no_unbound_cq_changes() -> (
    None
):
    prior = PriorModellingProposal(
        artifact_ref="model-draft:1",
        plan=PlanProposal.model_validate_json(plan_response()),
    )
    prepared = prepare_modelling(
        modelling_inputs(
            instruction=modelling_instruction(
                correction="Revise only vocabulary.", prior_proposal=prior
            )
        ),
        prompt_yaml=artifact_recipe("tbox"),
        source=SOURCE,
    )
    result = await run_modelling(
        prepared,
        execution=ProviderExecution(
            CompletionService(MockAdapter([_response(artifact_response("tbox"))]))
        ),
        bounded_executor=run_bounded,
    )
    output = encode_modelling_result(prepared, result)
    assert output.kind == "tbox"
    assert output.cq_changes == ()
    frozen_state = output.model_dump_json()
    with pytest.raises(InvalidRequest) as failure:
        selected_proposals(prepared, output)
    assert failure.value.code == ("modelling.model_output_required")
    assert output.model_dump_json() == frozen_state


@pytest.mark.asyncio
async def test_partial_bound_plan_records_only_its_question_changes() -> None:
    previous = json.loads(plan_response())
    previous["questions"][0]["question"] = "Which office received petitions?"
    prior = PriorModellingProposal(
        artifact_ref="model-draft:2",
        plan=PlanProposal.model_validate_json(json.dumps(previous)),
    )
    recipe = yaml.safe_load(bundled_modelling_prompt())
    recipe["schema_version"] = 2
    plan = recipe["stages"][0]
    component = yaml.safe_load(artifact_recipe("tbox"))["stages"][0]
    component["inputs"] = {"plan": plan["id"]}
    component["messages"][-1]["template"] += "\nBound plan: {input.plan}"
    recipe["stages"] = [plan, component]
    prepared = prepare_modelling(
        modelling_inputs(
            instruction=modelling_instruction(
                correction="Revise the question and vocabulary.", prior_proposal=prior
            )
        ),
        prompt_yaml=yaml.safe_dump(recipe),
        source=SOURCE,
    )
    result = await run_modelling(
        prepared,
        execution=ProviderExecution(
            CompletionService(
                MockAdapter(
                    [
                        _response(plan_response()),
                        _response(artifact_response("tbox")),
                    ]
                )
            )
        ),
        bounded_executor=run_bounded,
    )
    output = encode_modelling_result(prepared, result)
    assert output.kind == "tbox"
    assert len(output.cq_changes) == 1
    assert output.cq_changes[0].kind == "revised"
    assert output.cq_changes[0].current.question == "Who petitioned?"


def test_selected_cq_must_reach_partial_terminal_through_ancestry() -> None:
    questions = PlanProposal.model_validate_json(plan_response()).questions
    cqs = CQProposal(questions=questions)
    selected = SelectedCQs(
        thread_id="thread-1",
        decision_item_id="decision-1",
        result_sha256=json_sha256(cqs.model_dump(mode="json")),
        proposal=cqs,
    )
    recipe = cq_first_recipe()
    plan = recipe["stages"][1]
    plan["inputs"]["cqs"] = "prepared.cqs"
    component = yaml.safe_load(artifact_recipe("tbox"))["stages"][0]
    component["inputs"] = {"plan": plan["id"]}
    component["messages"][-1]["template"] += "\nBound plan: {input.plan}"
    recipe["stages"] = [plan, component]
    prompt_yaml = yaml.safe_dump(recipe)
    prepare_modelling(
        modelling_inputs(reuse=modelling_reuse(selected_cqs=selected)),
        prompt_yaml=prompt_yaml,
        source=SOURCE,
    )
    plan["inputs"].pop("cqs")
    plan["messages"][-1]["template"] = plan["messages"][-1]["template"].replace(
        "\nPreserve these questions: {input.cqs}",
        "",
    )
    with pytest.raises(InvalidRequest) as failure:
        prepare_modelling(
            modelling_inputs(reuse=modelling_reuse(selected_cqs=selected)),
            prompt_yaml=yaml.safe_dump(recipe),
            source=SOURCE,
        )
    assert failure.value.code == ("modelling.terminal_selection_unconsumed")
