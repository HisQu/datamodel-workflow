"""A frozen terminal model keeps its named plan across downstream projections."""

from __future__ import annotations

from datamodel_workflow.runtime.bounded_execution import run_bounded

import json

from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest
from datamodel_workflow.threads.context_items import context_audit_item
from tests.support.threads import thread_record

import pytest
from gta.completion import CompletionResponse, CompletionService, Message, MockAdapter

from datamodel_workflow.extraction.draft_bundle import candidate_from_modelling
from datamodel_workflow.generation.execution import ProviderExecution
from datamodel_workflow.generation.modelling import (
    PriorModellingProposal,
    prepare_modelling,
    run_modelling,
)
from datamodel_workflow.generation.modelling_output import (
    encode_modelling_result,
    selected_proposals,
)
from datamodel_workflow.generation.stages.modelling import PlanProposal
from datamodel_workflow.threads.publication import (
    PublicationReviews,
    PublicationTarget,
    build_publication_candidate,
)
from datamodel_workflow.threads.carry_forward import carry_forward
from datamodel_workflow.generation.pipelines import terminal_model_stage_ids
from datamodel_workflow.threads.models import ModellingDraftRef
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.threads.prepared import make_attempt
from datamodel_workflow.validation.models import ExpectedAnswer, ValidationPolicy
from tests.support.extraction import PROMPT as EXTRACTION_PROMPT
from tests.support.extraction import SOURCE as EXTRACTION_SOURCE
from tests.support.modelling import (
    SOURCE,
    model_response,
    plan_response,
    release_inputs,
    typed_modelling_recipe,
)


def _answer(text: str) -> CompletionResponse:
    return CompletionResponse(message=Message(role="assistant", content=text))


@pytest.mark.asyncio
async def test_nonlast_plan_named_by_terminal_model_controls_saved_draft_and_extraction():
    prior_plan = PlanProposal.model_validate_json(
        json.dumps(
            {
                "summary": "Earlier saved question.",
                "questions": [
                    {
                        "id": "old",
                        "question": "Old question?",
                        "rationale": "Earlier draft.",
                    }
                ],
            }
        )
    )
    prior = PriorModellingProposal(artifact_ref="prior/draft/1", plan=prior_plan)
    prepared = prepare_modelling(
        release_inputs().model_copy(
            update={
                "instruction": release_inputs().instruction.model_copy(
                    update={
                        "prior_proposal": prior,
                        "correction": "Revisit the saved question.",
                    }
                )
            }
        ),
        prompt_yaml=typed_modelling_recipe(terminal_plan="plan"),
        source=SOURCE,
    )
    later_plan = json.loads(plan_response())
    later_plan["questions"] = [
        {
            "id": "q2",
            "question": "When did the petition happen?",
            "rationale": "A later research direction.",
        }
    ]
    terminal_model = json.loads(model_response())
    terminal_model["summary"] = "Terminal model deliberately selected."
    terminal_model["queries"][0]["query"] = (
        "ASK { ?p a <https://example.org/own#Petition> }"
    )
    intermediate_model = json.loads(model_response())
    intermediate_model["queries"][0]["question_id"] = "q2"
    adapter = MockAdapter(
        [
            _answer(plan_response()),
            _answer(model_response()),
            _answer(json.dumps(later_plan)),
            _answer(json.dumps(intermediate_model)),
            _answer(json.dumps(terminal_model)),
        ]
    )
    async with CompletionService(adapter) as completion:
        result = await run_modelling(
            prepared,
            execution=ProviderExecution(completion),
            bounded_executor=run_bounded,
        )
    assert result.status == "proposed"
    assert [stage.stage_id for stage in result.stages] == [
        "plan",
        "model_a",
        "replan",
        "model_from_replan",
        "model_b",
    ]
    assert "When did the petition happen?" in str(adapter.requests[3].messages)
    assert "Who petitioned?" in str(adapter.requests[4].messages)
    assert "When did the petition happen?" not in str(adapter.requests[4].messages)

    output = encode_modelling_result(prepared, result)
    assert (output.selected_plan_stage_id, output.selected_model_stage_id) == (
        "plan",
        "model_b",
    )
    selected = selected_proposals(prepared, output)
    chosen_plan, chosen_model = selected.plan, selected.model
    assert chosen_plan is not None and chosen_plan.questions[0].id == "q1"
    assert (
        chosen_model is not None and chosen_model.summary == terminal_model["summary"]
    )
    assert (
        selected.model_stage is not None and selected.model_stage.candidate is not None
    )
    publication = build_publication_candidate(
        prepared=prepared,
        output=output,
        durable=selected.model_stage.candidate,
        target=PublicationTarget(repository="HisQu/test", expected_head="a" * 40),
        branch="proposal",
        draft=ModellingDraftRef(
            model_thread_id="selected-plan", draft_item_id="draft-1", draft_revision=1
        ),
        scope=ThreadScope(project_id="rg", owner_id="alice"),
        reviews=PublicationReviews(
            reviewed_cqs={"q1": ExpectedAnswer(reviewed_revision="cq:1", ask=True)},
            shapes_review_revision="shape:1",
            reviewed_current_cqs={
                "known": ExpectedAnswer(
                    reviewed_revision="current:1",
                    ask=True,
                )
            },
            reviewed_fixtures={
                "accepted-1": {
                    "q1": ExpectedAnswer(
                        reviewed_revision="fixture:1",
                        ask=True,
                    )
                }
            },
        ),
    )
    proposed_release = [
        cq for cq in publication.validation.cqs if cq.cq_id.startswith("proposal:")
    ]
    assert (
        len(proposed_release) == 1 and proposed_release[0].question == "Who petitioned?"
    )
    assert (
        publication.validation.current_sample_expectations["known"].reviewed_revision
        == "current:1"
    )
    earlier_candidate = next(
        stage.candidate for stage in output.stages if stage.stage_id == "model_a"
    )
    assert earlier_candidate is not None
    with pytest.raises(IntegrityViolation) as failure:
        build_publication_candidate(
            prepared=prepared,
            output=output,
            durable=earlier_candidate,
            target=PublicationTarget(repository="HisQu/test", expected_head="a" * 40),
            branch="proposal",
            draft=ModellingDraftRef(
                model_thread_id="selected-plan",
                draft_item_id="draft-1",
                draft_revision=1,
            ),
            scope=ThreadScope(project_id="rg", owner_id="alice"),
            reviews=PublicationReviews(
                reviewed_cqs={"q1": ExpectedAnswer(reviewed_revision="cq:1", ask=True)},
                shapes_review_revision="shape:1",
                reviewed_current_cqs={
                    "known": ExpectedAnswer(
                        reviewed_revision="current:1",
                        ask=True,
                    )
                },
            ),
        )
    assert failure.value.code == "integrity_violation"
    old_output = output.model_copy(
        update={
            "selected_plan_stage_id": None,
            "selected_model_stage_id": None,
        }
    )
    old_selection = selected_proposals(prepared, old_output)
    assert (old_selection.plan, old_selection.model) == (chosen_plan, chosen_model)
    wrong_selection = output.model_copy(update={"selected_plan_stage_id": "replan"})
    frozen_state = wrong_selection.model_dump_json()
    with pytest.raises(IntegrityViolation) as failure:
        selected_proposals(prepared, wrong_selection)
    assert failure.value.code == ("integrity_violation")
    assert wrong_selection.model_dump_json() == frozen_state
    assert {(change.kind, change.question_id) for change in output.cq_changes} == {
        ("dropped", "old"),
        ("added", "q1"),
    }
    reference = ModellingDraftRef(
        model_thread_id="selected-plan",
        draft_item_id="draft-1",
        draft_revision=1,
    )
    candidate = candidate_from_modelling(
        prepared,
        output,
        prompt_source=EXTRACTION_SOURCE,
        prompt_text=EXTRACTION_PROMPT,
        policy=ValidationPolicy(
            require_reviewed=False, require_shapes=True, scope="document"
        ),
        model_draft=reference,
    )
    proposed = [cq for cq in candidate.contract.cqs if cq.cq_id.startswith("proposal:")]
    assert len(proposed) == 1
    assert proposed[0].question == "Who petitioned?"
    assert proposed[0].query == terminal_model["queries"][0]["query"]

    thread = thread_record(
        thread_id="selected-plan",
        project_id="rg",
        owner_id="alice",
        branch="proposal",
        documents=tuple(source.document for source in prepared.inputs.evidence.sources),
        current_attempt_id="attempt-1",
        current_draft={"item_id": "draft-1", "revision": 1},
    )
    assert prepared.resolved_workflow is not None
    frozen_attempt = make_attempt(prepared, ("selected-plan:initial",)).model_copy(
        update={"attempt_id": "attempt-1"},
    )
    items = [
        {
            "item_id": "selected-plan:initial",
            "type": "user_message",
            "sequence": 1,
            "body": {"text": "Model petitions."},
        },
        {
            "item_id": "attempt-1",
            "type": "attempt",
            "sequence": 2,
            "body": {"intent_item_ids": ["selected-plan:initial"]},
            "frozen_attempt": frozen_attempt.model_dump(mode="json"),
            "preparation": {
                "model_stages": terminal_model_stage_ids(prepared.resolved_workflow),
                "prior_proposal": prepared.inputs.instruction.prior_proposal.model_dump(
                    mode="json"
                ),
            },
        },
        {
            "item_id": "draft-1",
            "type": "draft",
            "sequence": 3,
            "body": {
                "attempt_id": "attempt-1",
                "revision": 1,
                "content": output.model_dump(mode="json"),
            },
        },
    ]
    context = carry_forward(thread, [context_audit_item(item) for item in items])
    assert context.current_draft is not None
    assert context.current_draft.plan is not None
    assert context.current_draft.model is not None
    assert context.current_draft.plan.questions[0].id == "q1"
    assert context.current_draft.model.summary == terminal_model["summary"]
    assert [entry.question.id for entry in context.questions] == ["q1"]
    assert context.frozen_attempt == frozen_attempt

    without_selected = output.model_copy(
        update={
            "stages": tuple(
                stage for stage in output.stages if stage.stage_id != "plan"
            ),
        }
    )
    with pytest.raises(InvalidRequest) as failure:
        candidate_from_modelling(
            prepared,
            without_selected,
            prompt_source=EXTRACTION_SOURCE,
            prompt_text=EXTRACTION_PROMPT,
            policy=candidate.contract.policy,
            model_draft=reference,
        )
    assert failure.value.code == "extraction.draft.candidate_sources_required"
    items[-1]["body"]["content"] = without_selected.model_dump(mode="json")
    with pytest.raises(IntegrityViolation) as failure:
        carry_forward(thread, [context_audit_item(item) for item in items])
    assert failure.value.code == "integrity_violation"
