"""Independent CQ recipes use the existing frozen modelling run and durable codec."""

from __future__ import annotations

from datamodel_workflow.runtime.bounded_execution import run_bounded

from tests.support.modelling import modelling_instruction, modelling_reuse

from datamodel_workflow.generation.execution import ProviderExecution

import json

import pytest
from pydantic import ValidationError
import yaml
from gta.completion import CompletionResponse, CompletionService, Message, MockAdapter

from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest
from datamodel_workflow.generation.modelling import (
    PriorModellingProposal,
    SelectedCQs,
    prepare_modelling,
    renderable_modelling_stage_messages,
    run_modelling,
)
from datamodel_workflow.generation.modelling_output import (
    ModellingOutput,
    encode_modelling_result,
    selected_cq_proposal,
    selected_proposals,
)
from datamodel_workflow.generation.pipelines import terminal_cq_stage_id
from datamodel_workflow.generation.stages.modelling import CQProposal, ProposedQuestion
from tests.support.modelling import (
    SOURCE,
    cq_only_recipe,
    cq_response,
    modelling_inputs,
    plan_response,
)


def _answer(text: str) -> CompletionResponse:
    return CompletionResponse(message=Message(role="assistant", content=text))


def _decision() -> SelectedCQs:
    proposal = CQProposal.model_validate_json(cq_response())
    return SelectedCQs(
        thread_id="thread-1",
        decision_item_id="decision-1",
        result_sha256=json_sha256(proposal.model_dump(mode="json")),
        proposal=proposal,
    )


@pytest.mark.asyncio
async def test_cq_only_run_saves_exact_selected_questions_and_no_model_authority() -> (
    None
):
    prepared = prepare_modelling(
        modelling_inputs(), prompt_yaml=cq_only_recipe(), source=SOURCE
    )
    preview = renderable_modelling_stage_messages(prepared)
    adapter = MockAdapter([_answer(cq_response())])
    result = await run_modelling(
        prepared,
        execution=ProviderExecution(CompletionService(adapter)),
        bounded_executor=run_bounded,
    )
    assert result.status == "proposed"
    assert [stage.stage_id for stage in result.stages] == ["questions"]
    assert adapter.requests[0].messages == preview[0][2]
    output = encode_modelling_result(prepared, result)
    saved = ModellingOutput.model_validate_json(output.model_dump_json())
    assert saved.kind == "cqs"
    assert (
        saved.selected_cq_stage_id
        == terminal_cq_stage_id(prepared.prompt_yaml)
        == "questions"
    )
    assert (
        saved.selected_plan_stage_id is None and saved.selected_model_stage_id is None
    )
    assert saved.stages[0].proposal_kind == "cq"
    assert saved.stages[0].candidate is None
    assert saved.stages[0].transcript and saved.stages[0].report.valid
    assert selected_cq_proposal(prepared, saved) == CQProposal.model_validate_json(
        cq_response()
    )
    frozen_state = saved.model_dump_json()
    with pytest.raises(InvalidRequest) as failure:
        selected_proposals(prepared, saved)
    assert failure.value.code == ("modelling.model_output_required")
    assert saved.model_dump_json() == frozen_state
    frozen_state = saved.model_dump_json()
    with pytest.raises(IntegrityViolation) as failure:
        selected_cq_proposal(
            prepared, saved.model_copy(update={"selected_cq_stage_id": "other"})
        )
    assert failure.value.code == ("integrity_violation")
    assert saved.model_dump_json() == frozen_state


@pytest.mark.asyncio
async def test_selected_decision_can_feed_cq_revision_without_inheriting_approval() -> (
    None
):
    recipe = yaml.safe_load(cq_only_recipe())
    recipe["stages"][0]["inputs"] = {"cqs": "prepared.cqs"}
    recipe["stages"][0]["messages"][0]["template"] += (
        "\nSelected prior questions: {input.cqs}"
    )
    prompt_yaml = yaml.safe_dump(recipe)
    with pytest.raises(InvalidRequest) as failure:
        prepare_modelling(modelling_inputs(), prompt_yaml=prompt_yaml, source=SOURCE)
    assert failure.value.code == ("modelling.selected_cqs_required")
    prior = _decision()
    prepared = prepare_modelling(
        modelling_inputs(reuse=modelling_reuse(selected_cqs=prior)),
        prompt_yaml=prompt_yaml,
        source=SOURCE,
    )
    corrected = json.loads(cq_response())
    corrected["questions"][0]["question"] = "Which person petitioned?"
    adapter = MockAdapter([_answer(json.dumps(corrected))])
    result = await run_modelling(
        prepared,
        execution=ProviderExecution(CompletionService(adapter)),
        bounded_executor=run_bounded,
    )
    assert prior.proposal.questions[0].question in str(adapter.requests[0].messages)
    assert result.status == "proposed"
    output = encode_modelling_result(prepared, result)
    assert (
        selected_cq_proposal(prepared, output).questions[0].question
        == "Which person petitioned?"
    )
    assert output.stages[0].proposal_kind == "cq"


@pytest.mark.asyncio
async def test_prior_cq_draft_and_correction_are_frozen_without_inventing_model() -> (
    None
):
    prior = PriorModellingProposal(
        artifact_ref="thread-1/draft-1/1",
        cqs=CQProposal.model_validate_json(cq_response()),
    )
    prepared = prepare_modelling(
        modelling_inputs(
            instruction=modelling_instruction(
                prior_proposal=prior, correction="Ask who submitted the petition."
            )
        ),
        prompt_yaml=cq_only_recipe(),
        source=SOURCE,
    )
    assert "Who petitioned?" in str(renderable_modelling_stage_messages(prepared))
    assert "thread-1/draft-1/1" in str(renderable_modelling_stage_messages(prepared))
    revision = json.loads(cq_response())
    revision["questions"][0]["question"] = "Who submitted the petition?"
    adapter = MockAdapter([_answer(json.dumps(revision))])
    output = encode_modelling_result(
        prepared,
        await run_modelling(
            prepared,
            execution=ProviderExecution(CompletionService(adapter)),
            bounded_executor=run_bounded,
        ),
    )
    assert output.kind == "cqs"
    assert [(change.kind, change.question_id) for change in output.cq_changes] == [
        ("revised", "q1"),
    ]
    assert "cqs" not in PriorModellingProposal(artifact_ref="old").model_dump_json()


@pytest.mark.asyncio
async def test_invalid_model_prefix_cannot_be_hidden_by_cq_terminal() -> None:
    from tests.support.modelling import cq_first_recipe

    recipe = cq_first_recipe()
    final = yaml.safe_load(cq_only_recipe())["stages"][0]
    final["id"] = "final_questions"
    final["inputs"] = {"prior_model": "turtle"}
    final["messages"][0]["template"] += "\nEarlier proposed model: {input.prior_model}"
    recipe["stages"].append(final)
    prepared = prepare_modelling(
        modelling_inputs(),
        prompt_yaml=yaml.safe_dump(recipe),
        source=SOURCE,
    )
    questions = json.loads(plan_response())["questions"]
    adapter = MockAdapter(
        [
            _answer(json.dumps({"questions": questions})),
            _answer(plan_response()),
            _answer("not valid model JSON"),
        ]
    )
    result = await run_modelling(
        prepared,
        execution=ProviderExecution(CompletionService(adapter)),
        bounded_executor=run_bounded,
    )
    output = encode_modelling_result(prepared, result)
    assert output.kind == "cqs" and output.status == "needs_review"
    assert [stage.stage_id for stage in output.stages] == [
        "questions",
        "plan",
        "turtle",
    ]
    assert not output.report.valid
    assert selected_cq_proposal(prepared, output) is None
    assert len(adapter.requests) == 3


def test_selected_decision_must_feed_terminal_cq_ancestry() -> None:
    recipe = yaml.safe_load(cq_only_recipe())
    first = recipe["stages"][0]
    first["inputs"] = {"cqs": "prepared.cqs"}
    first["messages"][0]["template"] += "\nSelected: {input.cqs}"
    last = json.loads(json.dumps(first))
    last["id"] = "final_questions"
    last["inputs"] = {}
    last["messages"][0]["template"] = last["messages"][0]["template"].replace(
        "\nSelected: {input.cqs}",
        "",
    )
    recipe["stages"].append(last)
    unbound = {**recipe, "stages": [last]}
    frozen_state = yaml.safe_dump(unbound, sort_keys=True)
    with pytest.raises(InvalidRequest) as failure:
        prepare_modelling(
            modelling_inputs(reuse=modelling_reuse(selected_cqs=_decision())),
            prompt_yaml=yaml.safe_dump(unbound),
            source=SOURCE,
        )
    assert failure.value.code == "modelling.terminal_cq_selection_unconsumed"
    assert yaml.safe_dump(unbound, sort_keys=True) == frozen_state
    last["inputs"] = {"cqs": "questions"}
    last["messages"][0]["template"] += "\nPrior proposal: {input.cqs}"
    prepare_modelling(
        modelling_inputs(reuse=modelling_reuse(selected_cqs=_decision())),
        prompt_yaml=yaml.safe_dump(recipe),
        source=SOURCE,
    )


def test_question_text_rejects_whitespace_only_inputs() -> None:
    with pytest.raises(ValidationError) as failure:
        ProposedQuestion(id="q1", question="   ", rationale="Reason")
    assert {(error["type"], error["loc"]) for error in failure.value.errors()} == {
        ("value_error", ())
    }
    with pytest.raises(ValidationError) as failure:
        ProposedQuestion(id="q1", question="Who?", rationale="   ")
    assert {(error["type"], error["loc"]) for error in failure.value.errors()} == {
        ("value_error", ())
    }
