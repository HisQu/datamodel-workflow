"""Mode A proposal flow through the shared executor and WP10 checker, without providers."""

from __future__ import annotations

from datamodel_workflow.runtime.bounded_execution import run_bounded

from tests.support.modelling import (
    modelling_context,
    modelling_evidence,
    modelling_execution,
    modelling_instruction,
    modelling_reuse,
    modelling_target,
)
from datamodel_workflow.generation.checking import DraftEditScope
from datamodel_workflow.generation.limits import RunLimits

from datamodel_workflow.generation.execution import ProviderExecution

import json
from dataclasses import replace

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
from rdflib import Graph, URIRef

from datamodel_workflow.generation.context import (
    SourceSection,
)
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.generation.examples import (
    AcceptedExampleGroup,
    AcceptedExampleRevision,
    Example,
)
from datamodel_workflow.generation.modelling import (
    AnnotationSourceInput,
    PriorModellingProposal,
    SelectedCQs,
    renderable_modelling_stage_messages,
    prepare_modelling,
    run_modelling,
)
from datamodel_workflow.generation.modelling_output import encode_modelling_result
from datamodel_workflow.generation.prompts import (
    bundled_annotation_prompt,
    bundled_modelling_prompt,
)
from datamodel_workflow.generation.stages.modelling import (
    CQProposal,
    PlanProposal,
)
from datamodel_workflow.core.content_hash import json_sha256, utf8_sha256
from datamodel_workflow.threads.run_preview import prepared_preview
from tests.support.modelling import (
    EX,
    SOURCE,
)
from tests.support.modelling import cq_first_recipe
from tests.support.modelling import (
    model_response as _model,
)
from tests.support.modelling import (
    modelling_base as _base,
)
from tests.support.modelling import (
    modelling_inputs as _inputs,
)
from tests.support.modelling import (
    plan_response as _plan,
)
from tests.support.modelling import (
    rdf_input as _rdf,
)
from tests.support.modelling import (
    source_document as _source,
)


def _response(value: str) -> CompletionResponse:
    return CompletionResponse(
        message=Message(role="assistant", content=value),
        usage=Usage(input_tokens=100, output_tokens=100),
    )


def _saved_decision(
    *,
    item_id: str = "decision-1",
    unresolved: tuple[str, ...] = (),
) -> SelectedCQs:
    proposal = CQProposal(
        questions=PlanProposal.model_validate_json(_plan()).questions,
        unresolved=unresolved,
    )
    return SelectedCQs(
        thread_id="thread-1",
        decision_item_id=item_id,
        result_sha256=json_sha256(proposal.model_dump(mode="json")),
        proposal=proposal,
    )


def _decision_recipe(*, exploratory_cq: bool = False) -> str:
    recipe = cq_first_recipe()
    recipe["stages"][1]["inputs"]["cqs"] = "prepared.cqs"
    if not exploratory_cq:
        recipe["stages"].pop(0)
    return yaml.safe_dump(recipe)


def test_existing_plan_json_field_order_stays_frozen() -> None:
    plan = PlanProposal.model_validate_json(_plan())
    assert plan.model_dump_json().startswith('{"summary":')
    assert list(json.loads(plan.model_dump_json())) == [
        "summary",
        "questions",
        "unresolved",
    ]


def test_saved_decision_needs_explicit_terminal_plan_binding_and_frozen_result() -> (
    None
):
    base = _base()
    legacy = _inputs(
        target=modelling_target(
            base=replace(base, policy=replace(base.policy, max_seconds=5))
        )
    )
    assert "selected_cqs" not in legacy.model_dump_json()
    assert utf8_sha256(legacy.model_dump_json()) == (
        "401e124f803146e6b38a0c5276ddc22eea63bc391710031f57a7835f8cb4154c"
    )
    assert prepare_modelling(
        legacy,
        prompt_yaml=bundled_modelling_prompt(),
        source=SOURCE,
    ).input_sha256 == utf8_sha256(legacy.model_dump_json())
    with pytest.raises(InvalidRequest) as failure:
        prepare_modelling(legacy, prompt_yaml=_decision_recipe(), source=SOURCE)
    assert failure.value.code == ("modelling.selected_cqs_required")
    with pytest.raises(InvalidRequest) as failure:
        prepare_modelling(
            _inputs(reuse=modelling_reuse(selected_cqs=_saved_decision())),
            prompt_yaml=yaml.safe_dump(cq_first_recipe()),
            source=SOURCE,
        )
    assert failure.value.code == ("modelling.terminal_model_cqs_unconsumed")
    decision = _saved_decision()
    with pytest.raises(ValidationError) as failure:
        SelectedCQs(
            thread_id=decision.thread_id,
            decision_item_id=decision.decision_item_id,
            result_sha256="0" * 64,
            proposal=decision.proposal,
        )
    assert {(error["type"], error["loc"]) for error in failure.value.errors()} == {
        ("value_error", ())
    }


@pytest.mark.asyncio
async def test_selected_saved_decision_is_visible_and_plan_must_preserve_questions() -> (
    None
):
    decision = _saved_decision(unresolved=("Possession remains uncertain.",))
    prepared = prepare_modelling(
        _inputs(reuse=modelling_reuse(selected_cqs=decision)),
        prompt_yaml=_decision_recipe(),
        source=SOURCE,
    )
    preview = prepared_preview(prepared)
    assert preview.selected_cqs is not None
    assert preview.selected_cqs.decision_item_id == "decision-1"
    assert preview.selected_cqs.result_sha256 == decision.result_sha256
    assert preview.selected_cqs.unresolved == ["Possession remains uncertain."]
    assert [stage.status for stage in preview.stages] == ["ready", "awaiting_output"]
    assert "Who petitioned?" in str(preview.stages[0].messages)
    second = decision.model_copy(update={"decision_item_id": "decision-2"})
    assert (
        prepare_modelling(
            _inputs(reuse=modelling_reuse(selected_cqs=second)),
            prompt_yaml=_decision_recipe(),
            source=SOURCE,
        ).input_sha256
        != prepared.input_sha256
    )
    changed = json.loads(_plan())
    changed["questions"][0]["question"] = "Which person asked for support?"
    adapter = MockAdapter([_response(json.dumps(changed))])
    result = await run_modelling(
        prepared,
        execution=ProviderExecution(CompletionService(adapter)),
        bounded_executor=run_bounded,
    )
    assert result.status == "needs_review"
    assert [stage.stage_id for stage in result.stages] == ["plan"]
    assert {issue.code for issue in result.stages[0].report.issues} == {
        "cq_questions_changed"
    }
    assert len(adapter.requests) == 1


def test_unbound_exploratory_cq_requires_its_own_terminal_run() -> None:
    recipe = _decision_recipe(exploratory_cq=True)
    frozen_state = recipe
    with pytest.raises(InvalidRequest) as failure:
        prepare_modelling(
            _inputs(reuse=modelling_reuse(selected_cqs=_saved_decision())),
            prompt_yaml=recipe,
            source=SOURCE,
        )
    assert failure.value.code == ("recipe.stage_not_consumed")
    assert recipe == frozen_state


@pytest.mark.asyncio
async def test_cq_first_stage_is_frozen_and_preserved_through_plan() -> None:
    recipe = yaml.safe_dump(cq_first_recipe())
    plan = json.loads(_plan())
    cqs = json.dumps({"questions": plan["questions"], "unresolved": []})
    adapter = MockAdapter([_response(cqs), _response(_plan()), _response(_model())])
    prepared = prepare_modelling(_inputs(), prompt_yaml=recipe, source=SOURCE)
    preview = renderable_modelling_stage_messages(prepared)
    assert [stage_id for stage_id, _, _ in preview] == ["questions"]
    result = await run_modelling(
        prepared,
        execution=ProviderExecution(CompletionService(adapter)),
        bounded_executor=run_bounded,
    )
    assert result.status == "proposed", result.stages
    assert [stage.stage_id for stage in result.stages] == [
        "questions",
        "plan",
        "turtle",
    ]
    assert adapter.requests[0].messages == preview[0][2]
    assert "Who petitioned?" in str(adapter.requests[1].messages)
    durable = encode_modelling_result(prepared, result).model_dump(mode="json")
    assert durable["stages"][0]["proposal_kind"] == "cq"
    assert (
        durable["stages"][0]["proposal"]["questions"]
        == durable["stages"][1]["proposal"]["questions"]
    )
    assert durable["stages"][0]["transcript"]


@pytest.mark.asyncio
async def test_bound_cqs_cannot_be_silently_changed_by_plan() -> None:
    recipe = yaml.safe_dump(cq_first_recipe())
    plan = json.loads(_plan())
    cqs = json.dumps({"questions": plan["questions"]})
    changed = json.loads(_plan())
    changed["questions"][0]["question"] = "Which person asked for support?"
    adapter = MockAdapter([_response(cqs), _response(json.dumps(changed))])
    inputs = _inputs(
        execution=modelling_execution(
            limits=RunLimits(
                **{**modelling_execution().limits.model_dump(), "feedback_limit": 0}
            )
        )
    )
    result = await run_modelling(
        prepare_modelling(inputs, prompt_yaml=recipe, source=SOURCE),
        execution=ProviderExecution(CompletionService(adapter)),
        bounded_executor=run_bounded,
    )
    assert result.status == "needs_review"
    assert [stage.stage_id for stage in result.stages] == ["questions", "plan"]
    assert {issue.code for issue in result.stages[-1].report.issues} == {
        "cq_questions_changed"
    }
    assert len(adapter.requests) == 2


@pytest.mark.asyncio
async def test_malformed_cqs_use_existing_feedback_and_shared_run_budget() -> None:
    recipe = yaml.safe_dump(cq_first_recipe())
    questions = json.loads(_plan())["questions"]
    valid_cqs = json.dumps({"questions": questions})
    adapter = MockAdapter(
        [
            _response(
                '{"questions":[{"id":"q1","question":"A?","rationale":"R"},'
                '{"id":"q1","question":"B?","rationale":"R"}]}'
            ),
            _response(valid_cqs),
        ]
    )
    result = await run_modelling(
        prepare_modelling(
            _inputs(
                execution=modelling_execution(
                    limits=RunLimits(
                        **{
                            **modelling_execution().limits.model_dump(),
                            "feedback_limit": 1,
                            "max_total_provider_calls": 2,
                        }
                    )
                )
            ),
            prompt_yaml=recipe,
            source=SOURCE,
        ),
        execution=ProviderExecution(CompletionService(adapter)),
        bounded_executor=run_bounded,
    )
    assert result.status == "needs_review"
    assert [stage.stage_id for stage in result.stages] == ["questions", "plan"]
    assert [turn.report.valid for turn in result.stages[0].turns] == [False, True]
    assert result.stages[1].report.issues[0].code == "run_budget_exceeded"
    assert len(adapter.requests) == 2


def test_preparation_rejects_unpinned_module_or_shape_inputs() -> None:
    with pytest.raises(ValidationError) as failure:
        _inputs(target=modelling_target(target_module_id="imported"))
    assert {(error["type"], error["loc"]) for error in failure.value.errors()} == {
        ("value_error", ())
    }
    with pytest.raises(ValidationError) as failure:
        _inputs(target=modelling_target(shape_modules=(_rdf("forged-shapes.ttl", ""),)))
    assert {(error["type"], error["loc"]) for error in failure.value.errors()} == {
        ("value_error", ())
    }
    with pytest.raises(ValidationError) as failure:
        _inputs(
            target=modelling_target(
                edit=DraftEditScope(
                    **{
                        **modelling_target().edit.model_dump(),
                        "target_shapes_path": "imported.ttl",
                    }
                )
            )
        )
    assert {(error["type"], error["loc"]) for error in failure.value.errors()} == {
        ("value_error", ())
    }
    with pytest.raises(ValidationError) as failure:
        _inputs(
            target=modelling_target(
                edit=DraftEditScope(
                    **{**modelling_target().edit.model_dump(), "target_cqs_path": None}
                )
            )
        )
    assert {(error["type"], error["loc"]) for error in failure.value.errors()} == {
        ("value_error", ())
    }
    with pytest.raises(ValidationError) as failure:
        _inputs(
            target=modelling_target(
                edit=DraftEditScope(
                    **{
                        **modelling_target().edit.model_dump(),
                        "target_cqs_path": "imported.ttl",
                    }
                )
            )
        )
    assert {(error["type"], error["loc"]) for error in failure.value.errors()} == {
        ("value_error", ())
    }
    with pytest.raises(ValidationError) as failure:
        _inputs(
            target=modelling_target(
                edit=DraftEditScope(
                    **{
                        **modelling_target().edit.model_dump(),
                        "target_cqs_path": "@proposal/cqs.json",
                    }
                )
            )
        )
    assert {(error["type"], error["loc"]) for error in failure.value.errors()} == {
        ("value_error", ())
    }


def test_accepted_examples_are_exact_frozen_prepared_inputs() -> None:
    source = _source("s1", "Alice petitioned.")
    example = Example(
        document=source.document,
        source_text=source.text,
        accepted_output={
            "explanation": "A petition identifies Alice as petitioner.",
            "tbox": "own:Petition a owl:Class .",
            "abox": "own:alice a own:Petition .",
        },
        snapshot_sha256=_base().closure_sha256,
        score=0.7,
        accepted=AcceptedExampleRevision(
            revision=1,
            thread_id="producer",
            attempt_id="attempt",
            draft_item_id="draft",
            draft_revision=1,
            operation_id="share",
        ),
    )
    group = AcceptedExampleGroup(
        task="datamodel",
        examples=(example,),
        requested_count=1,
        selection_reason="accepted_similarity",
    )
    recipe = yaml.safe_load(bundled_modelling_prompt())
    recipe["stages"][0]["messages"][-1]["template"] += "\n{examples.datamodel:1}"
    prepared = prepare_modelling(
        _inputs(reuse=modelling_reuse(example_groups=(group,))),
        prompt_yaml=yaml.safe_dump(recipe),
        source=SOURCE,
    )
    frozen_group = prepared.inputs.model_dump(mode="json")["reuse"]["example_groups"][0]
    assert frozen_group["requested_count"] == 1
    assert frozen_group["selection_reason"] == "accepted_similarity"
    assert frozen_group["examples"][0]["accepted"]["operation_id"] == "share"
    assert utf8_sha256(prepared.inputs.model_dump_json()) == (
        "89963c67c8b8178adb728066996e93d64130c2ee901a47ee6f8d330f8d4f2028"
    )
    restored = type(prepared).model_validate_json(prepared.model_dump_json())
    assert restored.inputs.reuse.example_groups == (group,)
    with pytest.raises(ValidationError) as failure:
        _inputs(
            reuse=modelling_reuse(
                example_groups=(
                    AcceptedExampleGroup(
                        task="datamodel",
                        examples=(replace(example, snapshot_sha256="0" * 64),),
                        requested_count=1,
                        selection_reason="accepted_similarity",
                    ),
                )
            )
        )
    assert {(error["type"], error["loc"]) for error in failure.value.errors()} == {
        ("value_error", ())
    }


@pytest.mark.asyncio
async def test_two_sources_plan_and_candidate_use_shared_checker_without_promotion() -> (
    None
):
    adapter = MockAdapter([_response(_plan()), _response(_model())])
    result = await run_modelling(
        prepare_modelling(
            _inputs(), prompt_yaml=bundled_modelling_prompt(), source=SOURCE
        ),
        execution=ProviderExecution(CompletionService(adapter)),
        bounded_executor=run_bounded,
    )
    assert result.status == "proposed", result.stages
    assert [stage.stage_id for stage in result.stages] == ["plan", "turtle"]
    assert all(stage.report.valid for stage in result.stages)
    assert len(adapter.requests) == 2
    assert any(
        "Alice petitioned." in (message.content or "")
        and "Bob petitioned." in (message.content or "")
        for message in adapter.requests[0].messages
    )
    second = adapter.requests[1].messages
    assert all(
        _plan() not in (message.content or "")
        for message in adapter.requests[0].messages
    )
    assert any("Who petitioned?" in (message.content or "") for message in second)
    assert not any(message.role == "assistant" for message in second)
    checked = result.stages[-1].candidate
    assert checked is not None and checked.contracts is not None
    assert checked.contracts.regressions[0].cqs[0].comparison.status == "passed"
    assert checked.contracts.cqs[0].comparison.status == "skipped"
    assert checked.contracts.cqs[1].comparison.status == "skipped"
    assert checked.contracts.cqs[1].cq_id.startswith("proposal:")
    assert (
        checked.artifacts is not None
        and checked.artifacts.modules[0].sha256 != _base().modules[0].sha256
    )
    assert checked.artifacts.modules[1].content == _base().modules[1].content
    candidate_tbox = Graph().parse(
        data=checked.artifacts.modules[0].content,
        format=checked.artifacts.modules[0].format,
    )
    assert (URIRef(EX + "petitioner"), None, None) in candidate_tbox
    assert checked.evidence_coverage_assessed is False
    assert any("coverage is unassessed" in warning for warning in checked.warnings)
    assert any("unreviewed proposals" in warning for warning in checked.warnings)


@pytest.mark.asyncio
async def test_invalid_plan_stops_before_model_stage_and_keeps_feedback() -> None:
    adapter = MockAdapter([_response("This is not a JSON plan.")])
    result = await run_modelling(
        prepare_modelling(
            _inputs(), prompt_yaml=bundled_modelling_prompt(), source=SOURCE
        ),
        execution=ProviderExecution(CompletionService(adapter)),
        bounded_executor=run_bounded,
    )
    assert result.status == "needs_review"
    assert len(adapter.requests) == len(result.stages) == 1
    assert result.stages[0].stage_id == "plan"
    assert result.stages[0].proposal is None
    assert result.stages[0].turns[0].raw_response == "This is not a JSON plan."
    assert {issue.code for issue in result.stages[0].report.issues} == {"invalid_json"}


@pytest.mark.asyncio
async def test_plain_intent_needs_no_preexisting_cq_catalogue() -> None:
    base = replace(_base(), cqs=(), accepted_examples=())
    adapter = MockAdapter([_response(_plan()), _response(_model())])
    result = await run_modelling(
        prepare_modelling(
            _inputs(target=modelling_target(base=base)),
            prompt_yaml=bundled_modelling_prompt(),
            source=SOURCE,
        ),
        execution=ProviderExecution(CompletionService(adapter)),
        bounded_executor=run_bounded,
    )
    assert result.status == "proposed"
    checked = result.stages[-1].candidate
    assert checked is not None and checked.contracts is not None
    assert len(checked.contracts.cqs) == 1
    assert checked.contracts.cqs[0].comparison.status == "skipped"


@pytest.mark.asyncio
async def test_imported_edit_stays_reviewable_and_prepared_mutation_is_rejected() -> (
    None
):
    changed = json.loads(_model())
    changed["tbox"] += (
        "<https://external.test/Person> "
        "<http://www.w3.org/2000/01/rdf-schema#label> 'changed' .\n"
    )
    adapter = MockAdapter([_response(_plan()), _response(json.dumps(changed))])
    prepared = prepare_modelling(
        _inputs(),
        prompt_yaml=bundled_modelling_prompt(),
        source=SOURCE,
    )
    result = await run_modelling(
        prepared,
        execution=ProviderExecution(CompletionService(adapter)),
        bounded_executor=run_bounded,
    )
    assert result.status == "needs_review"
    assert {issue.code for issue in result.stages[-1].report.issues} == {
        "candidate.non_target_term_changed"
    }
    assert result.stages[-1].candidate is not None
    assert result.stages[-1].candidate.artifacts is None
    from datamodel_workflow.core.errors import IntegrityViolation

    with pytest.raises(IntegrityViolation) as corrupted:
        await run_modelling(
            prepared.model_copy(
                update={"prompt_yaml": prepared.prompt_yaml + "\n# modified"}
            ),
            execution=ProviderExecution(CompletionService(MockAdapter([]))),
            bounded_executor=run_bounded,
        )
    assert corrupted.value.code == "integrity_violation"


@pytest.mark.asyncio
async def test_configured_refine_stage_receives_plan_and_previous_model() -> None:
    import yaml

    prompt = yaml.safe_load(bundled_modelling_prompt())
    previous = prompt["stages"][1]
    refine = dict(previous)
    refine["id"] = "refine"
    refine["inputs"] = {"plan": "plan", "prior_model": "turtle"}
    refine["messages"] = [dict(message) for message in previous["messages"]]
    refine["messages"][-1]["template"] += "\nPrevious candidate:\n{input.prior_model}\n"
    prompt["stages"].append(refine)
    adapter = MockAdapter(
        [_response(_plan()), _response(_model()), _response(_model())]
    )
    result = await run_modelling(
        prepare_modelling(_inputs(), prompt_yaml=yaml.safe_dump(prompt), source=SOURCE),
        execution=ProviderExecution(CompletionService(adapter)),
        bounded_executor=run_bounded,
    )
    assert result.status == "proposed", result.stages
    assert [stage.stage_id for stage in result.stages] == ["plan", "turtle", "refine"]
    assert len(adapter.requests) == 3
    assert any(
        "Previous candidate:" in (message.content or "")
        for message in adapter.requests[2].messages
    )
    assert not any(
        message.role == "assistant" for message in adapter.requests[2].messages
    )


@pytest.mark.asyncio
async def test_composed_replan_uses_the_exact_bound_plan_for_each_model() -> None:
    import yaml

    prompt = yaml.safe_load(bundled_modelling_prompt())
    plan, model = prompt["stages"]
    model["id"] = "model_a"
    replan = json.loads(json.dumps(plan))
    replan["id"] = "replan"
    replan["inputs"] = {"prior_model": "model_a"}
    replan["messages"][-1]["template"] += "\nPrevious model:\n{input.prior_model}"
    model_b = json.loads(json.dumps(model))
    model_b["id"] = "model_b"
    model_b["inputs"] = {"plan": "replan", "prior_model": "model_a"}
    model_b["messages"][-1]["template"] += "\nPrevious model:\n{input.prior_model}"
    prompt["stages"] = [plan, model, replan, model_b]
    prepared = prepare_modelling(
        _inputs(),
        prompt_yaml=yaml.safe_dump(prompt),
        source=SOURCE,
    )
    assert [
        stage_id for stage_id, _, _ in renderable_modelling_stage_messages(prepared)
    ] == ["plan"]
    revised = json.loads(_plan())
    revised["questions"][0]["question"] = "Which person filed the revised petition?"
    adapter = MockAdapter(
        [
            _response(_plan()),
            _response(_model()),
            _response(json.dumps(revised)),
            _response(_model()),
        ]
    )
    result = await run_modelling(
        prepared,
        execution=ProviderExecution(CompletionService(adapter)),
        bounded_executor=run_bounded,
    )
    assert result.status == "proposed", result.stages
    assert [stage.stage_id for stage in result.stages] == [
        "plan",
        "model_a",
        "replan",
        "model_b",
    ]
    model_a_request = "\n".join(
        message.content or "" for message in adapter.requests[1].messages
    )
    model_b_request = "\n".join(
        message.content or "" for message in adapter.requests[3].messages
    )
    assert "Who petitioned?" in model_a_request
    assert "Which person filed the revised petition?" in model_b_request
    assert "Which person filed the revised petition?" not in model_a_request
    assert "Previous model:" in model_b_request


@pytest.mark.asyncio
async def test_composed_annotation_after_plan_feeds_only_its_selected_consumer() -> (
    None
):
    import yaml

    prompt = yaml.safe_load(bundled_modelling_prompt())
    first_plan, model = prompt["stages"]
    first_model = json.loads(json.dumps(model))
    first_model["id"] = "first_model"
    annotation = yaml.safe_load(bundled_annotation_prompt())["stages"][0]
    second_plan = json.loads(json.dumps(first_plan))
    second_plan["id"] = "source_plan"
    second_plan["inputs"] = {"annotations": "annotate", "prior_model": "first_model"}
    second_plan["messages"][-1]["template"] += (
        "\nSelected annotations:\n{input.annotations}\nPrior model:\n{input.prior_model}"
    )
    model["inputs"] = {"plan": "source_plan"}
    prompt["stages"] = [first_plan, first_model, annotation, second_plan, model]
    sections = tuple(
        AnnotationSourceInput(
            source_id=source.source_id,
            header=SourceSection(text=source.text, start=0, end=len(source.text)),
            allowed_labels=("Person",),
        )
        for source in _inputs().evidence.sources
    )
    prepared = prepare_modelling(
        _inputs(evidence=modelling_evidence(annotation_sources=sections)),
        prompt_yaml=yaml.safe_dump(prompt),
        source=SOURCE,
    )
    assert [
        stage_id for stage_id, _, _ in renderable_modelling_stage_messages(prepared)
    ] == [
        "plan",
        "annotate",
        "annotate",
    ]
    adapter = MockAdapter(
        [
            _response(_plan()),
            _response(_model()),
            _response('Header:\nEntities: [Person: "Alice"]\nSubentries:\n'),
            _response('Header:\nEntities: [Person: "Bob"]\nSubentries:\n'),
            _response(_plan()),
            _response(_model()),
        ]
    )
    result = await run_modelling(
        prepared,
        execution=ProviderExecution(CompletionService(adapter)),
        bounded_executor=run_bounded,
    )
    assert result.status == "proposed", result.stages
    assert [stage.stage_id for stage in result.stages] == [
        "plan",
        "first_model",
        "annotate",
        "annotate",
        "source_plan",
        "turtle",
    ]
    second_plan_request = "\n".join(
        message.content or "" for message in adapter.requests[4].messages
    )
    assert "Alice" in second_plan_request and "Bob" in second_plan_request


@pytest.mark.asyncio
async def test_composed_stages_stop_on_invalid_plan_or_shared_call_budget() -> None:
    import yaml

    prompt = yaml.safe_load(bundled_modelling_prompt())
    content = yaml.safe_dump(prompt)
    invalid_adapter = MockAdapter([_response("not a plan")])
    invalid = await run_modelling(
        prepare_modelling(_inputs(), prompt_yaml=content, source=SOURCE),
        execution=ProviderExecution(CompletionService(invalid_adapter)),
        bounded_executor=run_bounded,
    )
    assert invalid.status == "needs_review"
    assert [stage.stage_id for stage in invalid.stages] == ["plan"]
    assert len(invalid_adapter.requests) == 1

    budget_adapter = MockAdapter([_response(_plan())])
    budgeted = await run_modelling(
        prepare_modelling(
            _inputs(
                execution=modelling_execution(
                    limits=RunLimits(
                        **{
                            **modelling_execution().limits.model_dump(),
                            "max_total_provider_calls": 1,
                        }
                    )
                )
            ),
            prompt_yaml=content,
            source=SOURCE,
        ),
        execution=ProviderExecution(CompletionService(budget_adapter)),
        bounded_executor=run_bounded,
    )
    assert budgeted.status == "needs_review"
    assert [stage.stage_id for stage in budgeted.stages] == ["plan", "turtle"]
    assert budgeted.stages[-1].report.issues[0].code == "run_budget_exceeded"
    assert len(budget_adapter.requests) == 1


@pytest.mark.asyncio
async def test_annotate_two_exact_sources_before_plan_and_model() -> None:
    import yaml

    prompt = yaml.safe_load(bundled_modelling_prompt())
    annotate = yaml.safe_load(bundled_annotation_prompt())["stages"][0]
    annotate["messages"][-1]["template"] = annotate["messages"][-1]["template"].replace(
        "{examples}", ""
    )
    prompt["stages"].insert(0, annotate)
    prompt["stages"][1]["inputs"] = {"annotations": "annotate"}
    prompt["stages"][1]["messages"][-1]["template"] += (
        "\nSource annotations:\n{input.annotations}\n"
    )
    sections = tuple(
        AnnotationSourceInput(
            source_id=source.source_id,
            header=SourceSection(text=source.text, start=0, end=len(source.text)),
            allowed_labels=("Person",),
        )
        for source in _inputs().evidence.sources
    )
    annotation = 'Header:\nEntities: [Person: "Alice"]\nSubentries:\n'
    annotation_two = 'Header:\nEntities: [Person: "Bob"]\nSubentries:\n'
    adapter = MockAdapter(
        [
            _response(annotation),
            _response(annotation_two),
            _response(_plan()),
            _response(_model()),
        ]
    )
    prepared = prepare_modelling(
        _inputs(evidence=modelling_evidence(annotation_sources=sections)),
        prompt_yaml=yaml.safe_dump(prompt),
        source=SOURCE,
    )
    result = await run_modelling(
        prepared,
        execution=ProviderExecution(CompletionService(adapter)),
        bounded_executor=run_bounded,
    )
    assert result.status == "proposed", result.stages
    assert [stage.stage_id for stage in result.stages] == [
        "annotate",
        "annotate",
        "plan",
        "turtle",
    ]
    assert [stage.source_id for stage in result.stages[:2]] == ["s1", "s2"]
    assert "Alice" in (adapter.requests[2].messages[-1].content or "")
    assert "Bob" in (adapter.requests[2].messages[-1].content or "")
    assert not any(
        message.role == "assistant" for message in adapter.requests[2].messages
    )


def test_annotation_configuration_requires_exact_server_sections_and_plan_dependency() -> (
    None
):
    import yaml

    prompt = yaml.safe_load(bundled_modelling_prompt())
    prompt["stages"].insert(0, yaml.safe_load(bundled_annotation_prompt())["stages"][0])
    prompt["stages"][1]["inputs"] = {"annotations": "annotate"}
    prompt["stages"][1]["messages"][-1]["template"] += "\n{input.annotations}"
    with pytest.raises(InvalidRequest) as failure:
        prepare_modelling(_inputs(), prompt_yaml=yaml.safe_dump(prompt), source=SOURCE)
    assert failure.value.code == ("modelling.annotation_sections_required")
    sections = (
        AnnotationSourceInput(
            source_id="s1",
            header=SourceSection(text="Alice petitioned.", start=0, end=17),
            allowed_labels=("Person",),
        ),
    )
    with pytest.raises(ValidationError) as failure:
        _inputs(evidence=modelling_evidence(annotation_sources=sections))
    assert {(error["type"], error["loc"]) for error in failure.value.errors()} == {
        ("value_error", ())
    }
    prompt["stages"][1]["messages"][-1]["template"] = prompt["stages"][1]["messages"][
        -1
    ]["template"].replace(
        "\n{input.annotations}",
        "",
    )
    with pytest.raises(ValidationError) as failure:
        prepare_modelling(_inputs(), prompt_yaml=yaml.safe_dump(prompt), source=SOURCE)
    assert {(error["type"], error["loc"]) for error in failure.value.errors()} == {
        ("value_error", ())
    }


def test_composed_annotation_renders_frozen_accepted_examples() -> None:
    import yaml

    prompt = yaml.safe_load(bundled_modelling_prompt())
    annotation = yaml.safe_load(bundled_annotation_prompt())["stages"][0]
    # This recipe deliberately retains the accepted-example marker and its typed group.
    prompt["stages"].insert(0, annotation)
    prompt["stages"][1]["inputs"] = {"annotations": "annotate"}
    prompt["stages"][1]["messages"][-1]["template"] += "\n{input.annotations}"
    sources = _inputs().evidence.sources
    sections = tuple(
        AnnotationSourceInput(
            source_id=source.source_id,
            header=SourceSection(text=source.text, start=0, end=len(source.text)),
            allowed_labels=("Person",),
        )
        for source in sources
    )
    example_source = sources[0]
    example = Example(
        document=example_source.document,
        source_text=example_source.text,
        accepted_output={
            "section_spans": [[0, len(example_source.text)]],
            "draft": {
                "header": [{"type": "Person", "value": "Alice", "start": 0, "end": 5}],
                "subentries": [],
            },
            "report": {"valid": True, "issues": []},
        },
        snapshot_sha256=_base().closure_sha256,
        score=0.9,
    )
    prepared = prepare_modelling(
        _inputs(
            evidence=modelling_evidence(annotation_sources=sections),
            reuse=modelling_reuse(
                example_groups=(
                    AcceptedExampleGroup(
                        task="annotation",
                        examples=(example,),
                        requested_count=1,
                        selection_reason="accepted_similarity",
                    ),
                )
            ),
            context=modelling_context(guidelines="#### Label: Person"),
        ),
        prompt_yaml=yaml.safe_dump(prompt),
        source=SOURCE,
    )
    messages = renderable_modelling_stage_messages(prepared)[0][2]
    assert any(
        "Alice petitioned." in (message.content or "")
        and '[Person: "Alice"]' in (message.content or "")
        for message in messages
    )


@pytest.mark.asyncio
async def test_rate_limit_after_plan_keeps_replayable_partial_draft() -> None:
    adapter = MockAdapter([_response(_plan()), RateLimitedError(retry_after=60.0)])
    prepared = prepare_modelling(
        _inputs(),
        prompt_yaml=bundled_modelling_prompt(),
        source=SOURCE,
    )
    result = await run_modelling(
        prepared,
        execution=ProviderExecution(
            CompletionService(adapter, policy=RetryPolicy(max_attempts=1))
        ),
        bounded_executor=run_bounded,
    )
    assert result.status == "needs_review"
    assert [stage.stage_id for stage in result.stages] == ["plan", "turtle"]
    assert isinstance(result.stages[0].proposal, PlanProposal)
    assert result.stages[1].proposal is None
    assert result.stages[1].report.issues[0].code == "rate_limited"
    durable = encode_modelling_result(prepared, result).model_dump(mode="json")
    assert durable["stages"][0]["proposal"]["questions"][0]["id"] == "q1"
    assert durable["report"]["valid"] is False


def test_frozen_prior_is_rendered_with_original_intent_without_correction() -> None:
    prior = PriorModellingProposal(
        artifact_ref="draft:1",
        plan=PlanProposal.model_validate_json(_plan()),
    )
    inputs = _inputs(
        instruction=modelling_instruction(prior_proposal=prior, correction=None)
    )
    frozen_inputs = inputs.model_dump_json()
    prepared = prepare_modelling(
        inputs,
        prompt_yaml=bundled_modelling_prompt(),
        source=SOURCE,
    )
    rendered = "\n".join(
        message.content or ""
        for _, _, messages in renderable_modelling_stage_messages(prepared)
        for message in messages
    )
    assert inputs.instruction.intent in rendered
    assert json.dumps(prior.model_dump(mode="json"), ensure_ascii=False) in rendered
    assert prepared.inputs.instruction.prior_proposal == prior
    assert prepared.inputs.instruction.correction is None
    assert prepared.inputs.model_dump_json() == frozen_inputs
    assert type(inputs).model_validate_json(frozen_inputs) == inputs


@pytest.mark.parametrize("correction", ("", " \n\t"))
def test_supplied_blank_correction_rejected_with_valid_frozen_prior(correction) -> None:
    prior = PriorModellingProposal(
        artifact_ref="draft:1",
        plan=PlanProposal.model_validate_json(_plan()),
    )
    frozen_prior = prior.model_dump_json()
    with pytest.raises(ValidationError) as failure:
        _inputs(
            instruction=modelling_instruction(
                prior_proposal=prior, correction=correction
            )
        )
    assert {(error["type"], error["loc"]) for error in failure.value.errors()} == {
        ("value_error", ()),
    }
    assert prior.model_dump_json() == frozen_prior


@pytest.mark.asyncio
async def test_durable_output_carries_actual_summaries_patches_and_cq_delta() -> None:
    previous_value = json.loads(_plan())
    previous_value["questions"].append(
        {
            "id": "q3",
            "question": "What was the petition outcome?",
            "rationale": "The earlier intent asked for outcomes.",
        }
    )
    previous = PlanProposal.model_validate_json(json.dumps(previous_value))
    prior = PriorModellingProposal(artifact_ref="draft:1", plan=previous)
    changed = json.loads(_plan())
    changed["questions"][0]["question"] = "Which people petitioned?"
    changed["questions"][0]["rationale"] = "The correction asks for people."
    changed["questions"].append(
        {
            "id": "q2",
            "question": "When did they petition?",
            "rationale": "The correction asks for dates.",
        }
    )
    model = json.loads(_model())
    model["queries"].append(
        {
            "question_id": "q2",
            "query": f"ASK {{ ?p a <{EX}Petition> }}",
        }
    )
    adapter = MockAdapter(
        [_response(json.dumps(changed)), _response(json.dumps(model))]
    )
    prepared = prepare_modelling(
        _inputs(
            instruction=modelling_instruction(
                correction="Include dates and identify the people.",
                prior_proposal=prior,
            )
        ),
        prompt_yaml=bundled_modelling_prompt(),
        source=SOURCE,
    )
    result = await run_modelling(
        prepared,
        execution=ProviderExecution(CompletionService(adapter)),
        bounded_executor=run_bounded,
    )
    assert result.status == "proposed"
    output = encode_modelling_result(prepared, result)
    durable = output.model_dump(mode="json")
    assert durable["kind"] == "datamodel"
    assert durable["assistant_messages"][0]["text"] == changed["summary"]
    assert durable["assistant_messages"][0]["text_origin"] == "proposal_summary"
    assert {change["kind"] for change in durable["cq_changes"]} == {
        "added",
        "revised",
        "dropped",
    }
    assert (
        next(change for change in durable["cq_changes"] if change["kind"] == "dropped")[
            "rationale"
        ]
        is None
    )
    candidate = durable["stages"][-1]["candidate"]
    assert candidate["tbox_patch"]["additions_nt"]
    assert candidate["modules"][0]["content"]
    assert candidate["contract_report"]["report_sha256"]
    assert durable["stages"][-1]["proposal"]["evidence"][0]["source_id"] == "s1"
    assert durable["stages"][0]["rounds"][0]["response_index"] >= 0
    json.dumps(durable)


@pytest.mark.asyncio
async def test_owned_patch_rejection_code_survives_feedback_and_correction() -> None:
    invalid = json.loads(_model())
    invalid["tbox"] += (
        "<https://external.test/Person> "
        "<http://www.w3.org/2000/01/rdf-schema#label> 'changed' .\n"
    )
    prepared = prepare_modelling(
        _inputs(
            execution=modelling_execution(
                limits=RunLimits(
                    **{**modelling_execution().limits.model_dump(), "feedback_limit": 1}
                )
            )
        ),
        prompt_yaml=bundled_modelling_prompt(),
        source=SOURCE,
    )
    adapter = MockAdapter(
        [_response(_plan()), _response(json.dumps(invalid)), _response(_model())]
    )
    result = await run_modelling(
        prepared,
        execution=ProviderExecution(CompletionService(adapter)),
        bounded_executor=run_bounded,
    )
    assert result.status == "proposed"
    assert len(adapter.requests) == 3
    first_attempt = result.stages[-1].turns[0]
    assert {issue.code for issue in first_attempt.report.issues} == {
        "candidate.non_target_term_changed"
    }
    assert (
        "candidate.non_target_term_changed" in adapter.requests[-1].messages[-1].content
    )
    assert result.stages[-1].candidate.artifacts is not None
