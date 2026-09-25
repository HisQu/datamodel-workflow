"""A frozen terminal model keeps its named plan across downstream projections."""

from __future__ import annotations

import json

import pytest
from gta.completion import CompletionResponse, CompletionService, Message, MockAdapter

from src.datamodel_workflow.extraction.draft_bundle import candidate_from_modelling
from src.datamodel_workflow.generation.modelling import (
    PriorModellingProposal, prepare_modelling, run_modelling,
)
from src.datamodel_workflow.generation.modelling_output import encode_modelling_result
from src.datamodel_workflow.generation.stages.modelling import PlanProposal
from src.datamodel_workflow.threads.carry_forward import carry_forward
from src.datamodel_workflow.threads.models import ModellingDraftRef
from src.datamodel_workflow.validation.models import ValidationPolicy
from tests.support.extraction import PROMPT as EXTRACTION_PROMPT
from tests.support.extraction import SOURCE as EXTRACTION_SOURCE
from tests.support.modelling import (
    SOURCE, model_response, plan_response, release_inputs, typed_modelling_recipe,
)


def _answer(text: str) -> CompletionResponse:
    return CompletionResponse(message=Message(role="assistant", content=text))


@pytest.mark.asyncio
async def test_nonlast_plan_named_by_terminal_model_controls_saved_draft_and_extraction():
    prior_plan = PlanProposal.model_validate_json(json.dumps({
        "summary": "Earlier saved question.",
        "questions": [{"id": "old", "question": "Old question?", "rationale": "Earlier draft."}],
    }))
    prior = PriorModellingProposal(artifact_ref="prior/draft/1", plan=prior_plan)
    prepared = prepare_modelling(
        release_inputs().model_copy(update={
            "prior_proposal": prior, "correction": "Revisit the saved question.",
        }),
        prompt_yaml=typed_modelling_recipe(terminal_plan="plan"), source=SOURCE,
    )
    later_plan = json.loads(plan_response())
    later_plan["questions"] = [{
        "id": "q2", "question": "When did the petition happen?",
        "rationale": "A later research direction.",
    }]
    terminal_model = json.loads(model_response())
    terminal_model["summary"] = "Terminal model deliberately selected."
    terminal_model["queries"][0]["query"] = (
        "ASK { ?p a <https://example.org/own#Petition> }"
    )
    adapter = MockAdapter([
        _answer(plan_response()), _answer(model_response()),
        _answer(json.dumps(later_plan)), _answer(json.dumps(terminal_model)),
    ])
    async with CompletionService(adapter) as completion:
        result = await run_modelling(prepared, service=completion)
    assert result.status == "proposed"
    assert [stage.stage_id for stage in result.stages] == [
        "plan", "model_a", "replan", "model_b",
    ]
    assert "Who petitioned?" in str(adapter.requests[3].messages)
    assert "When did the petition happen?" not in str(adapter.requests[3].messages)

    output = encode_modelling_result(prepared, result)
    assert {(change.kind, change.question_id) for change in output.cq_changes} == {
        ("dropped", "old"), ("added", "q1"),
    }
    reference = ModellingDraftRef(
        model_thread_id="selected-plan", draft_item_id="draft-1", draft_revision=1,
    )
    candidate = candidate_from_modelling(
        prepared, output, prompt_source=EXTRACTION_SOURCE,
        prompt_text=EXTRACTION_PROMPT,
        policy=ValidationPolicy(require_reviewed=False, require_shapes=True,
                                scope="document"),
        model_draft=reference,
    )
    proposed = [cq for cq in candidate.contract.cqs if cq.cq_id.startswith("proposal:")]
    assert len(proposed) == 1
    assert proposed[0].question == "Who petitioned?"
    assert proposed[0].query == terminal_model["queries"][0]["query"]

    documents = [source.document.model_dump(mode="json") for source in prepared.inputs.sources]
    thread = {
        "_id": "selected-plan", "project_id": "rg", "owner_id": "alice",
        "branch": "proposal", "task": "datamodel", "documents": documents,
        "current_attempt_id": "attempt-1", "current_draft": {"item_id": "draft-1", "revision": 1},
    }
    items = [
        {"item_id": "selected-plan:initial", "type": "user_message", "sequence": 1,
         "body": {"text": "Model petitions."}},
        {"item_id": "attempt-1", "type": "attempt", "sequence": 2,
         "body": {"intent_item_ids": ["selected-plan:initial"],
                  "documents": documents, "prepared": prepared.model_dump(mode="json")}},
        {"item_id": "draft-1", "type": "draft", "sequence": 3,
         "body": {"attempt_id": "attempt-1", "content": output.model_dump(mode="json")}},
    ]
    context = carry_forward(thread, items)
    assert context["current_draft"]["plan"]["questions"][0]["id"] == "q1"
    assert context["current_draft"]["model"]["summary"] == terminal_model["summary"]
    assert [entry["question"]["id"] for entry in context["questions"]] == ["q1"]

    without_selected = output.model_copy(update={
        "stages": tuple(stage for stage in output.stages if stage.stage_id != "plan"),
    })
    with pytest.raises(ValueError, match="saved plan and model"):
        candidate_from_modelling(
            prepared, without_selected, prompt_source=EXTRACTION_SOURCE,
            prompt_text=EXTRACTION_PROMPT,
            policy=candidate.contract.policy, model_draft=reference,
        )
    items[-1]["body"]["content"] = without_selected.model_dump(mode="json")
    with pytest.raises(ValueError, match="bound terminal model and plan"):
        carry_forward(thread, items)
