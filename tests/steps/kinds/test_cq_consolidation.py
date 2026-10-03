"""The ordinary decide step consolidates exact sources without inherited authority."""

from dataclasses import replace
import json
from unittest.mock import AsyncMock

import pytest
from pydantic import ValidationError
from rdflib.namespace import PROV

from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.datamodel.design.cq_decision_contracts import CQDecisionRequest
from datamodel_workflow.datamodel.design.proposals import (
    CQProposal,
    PlanProposal,
    ProposedQuestion,
    parse_cqs,
)
from datamodel_workflow.pipeline.models import Recipe, RecipeStep
from datamodel_workflow.pipeline.provenance import build_provenance
from datamodel_workflow.pipeline.recipe_graph import recipe_graph
from datamodel_workflow.pipeline.recipes import resolve
from datamodel_workflow.pipeline.runner import RunPorts, run
from datamodel_workflow.steps.kinds import decide
from datamodel_workflow.steps.kinds.installed import REGISTRY
from datamodel_workflow.steps.models import HumanInput, StepFrame, StepServices
from datamodel_workflow.datamodel.validation.models import (
    CompetencyQuestion,
    ExpectedAnswer,
)
from tests.pipeline.fixtures import SOURCE, ontology_context, prepared


def question(identity, text=None):
    return ProposedQuestion(
        id=identity,
        question=text or f"What is {identity}?",
        rationale="Research intent",
    )


def result(producer, *questions, plan=False):
    value = (
        PlanProposal(summary="Plan", questions=questions)
        if plan
        else CQProposal(questions=questions)
    )
    return REGISTRY.codec("plan" if plan else "cqs").encode(
        producer, value, StageReport(valid=True)
    )


def selection(port, *ids):
    return {"source": {"kind": "input", "port": port}, "source_question_ids": list(ids)}


def human(action, selections, questions=()):
    request = CQDecisionRequest.model_validate_json(
        json.dumps(
            {
                "operation_id": "decision",
                "action": action,
                "source_selections": selections,
                "results": [value.model_dump(mode="json") for value in questions],
                "reason": "Compared exact questions",
            }
        )
    )
    return HumanInput(
        step_id="decide",
        actor_id="owner",
        reason=request.reason,
        payload=request.model_dump(mode="json"),
    )


def frame(inputs, request, context=None):
    return StepFrame(
        inputs,
        {
            "human": request.model_dump(mode="json"),
            "ontology": (context or ontology_context()).model_dump(mode="json"),
        },
        StepServices(lambda function, arguments, **_: function(*arguments)),
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "action", ["keep", "reword", "merge", "split", "defer", "retire"]
)
async def test_every_action_preserves_unselected_questions_and_records_lineage(action):
    selected = (
        (question("one"), question("two")) if action == "merge" else (question("one"),)
    )
    results = {
        "keep": selected,
        "reword": (question("one", "Changed meaning?"),),
        "merge": (question("merged"),),
        "split": (question("part1"), question("part2")),
        "defer": (),
        "retire": (),
    }[action]
    target = result("cq", *selected, question("retained"))
    request = human(
        action, [selection("target", *(value.id for value in selected))], results
    )
    bound = frame({"target": target}, request)
    output = await decide.produce(bound)
    assert (await decide.check(output, bound)).valid
    assert output.questions == (question("retained"), *results)
    assert output.consolidation.sources[0].origin.artifact == target.reference
    assert (
        output.consolidation.action == action
        and output.consolidation.actor_id == "owner"
    )
    assert output.consolidation.status == "unassessed"
    assert len(output.consolidation.links) == 1 + len(selected) * len(results)
    altered = output.model_copy(update={"questions": results})
    assert not (await decide.check(altered, bound)).valid


@pytest.mark.asyncio
@pytest.mark.parametrize("action", ["defer", "retire"])
async def test_empty_decisions_are_typed_and_ai_cannot_fabricate_them(action):
    target = result("cq", question("one"))
    output = await decide.produce(
        frame({"target": target}, human(action, [selection("target", "one")]))
    )
    assert output.questions == () and output.consolidation.links == ()
    encoded = REGISTRY.codec("cqs").encode("decide", output, StageReport(valid=True))
    assert REGISTRY.codec("cqs").decode(encoded) == output
    assert parse_cqs(output.model_dump_json())[0] is None
    with pytest.raises(ValidationError):
        CQProposal(questions=())


@pytest.mark.asyncio
async def test_many_source_merge_and_prior_decision_split_keep_exact_origins():
    first = result("cq", question("one"))
    second = result("plan", question("one", "Different source meaning?"), plan=True)
    request = human(
        "merge",
        [selection("target", "one"), selection("other", "one")],
        (question("merged"),),
    )
    merged = await decide.produce(frame({"target": first, "other": second}, request))
    assert [source.origin.artifact for source in merged.consolidation.sources] == [
        first.reference,
        second.reference,
    ]
    assert {
        (link.source_index, link.source_question_id, link.result_question_id)
        for link in merged.consolidation.links
    } == {
        (0, "one", "merged"),
        (1, "one", "merged"),
    }
    prior = REGISTRY.codec("cqs").encode("decide", merged, StageReport(valid=True))
    split = await decide.produce(
        frame(
            {"target": prior},
            human(
                "split",
                [selection("target", "merged")],
                (question("part1"), question("part2")),
            ),
        )
    )
    assert split.consolidation.sources[0].origin.artifact == prior.reference
    assert {link.result_question_id for link in split.consolidation.links} == {
        "part1",
        "part2",
    }
    assert split.consolidation.status == "unassessed"


@pytest.mark.asyncio
async def test_pinned_catalogue_merge_drops_old_query_oracle_and_rejects_other_closure():
    context = ontology_context()
    catalogue = CompetencyQuestion(
        cq_id="catalogue",
        question="Catalogue meaning?",
        origin="research",
        revision="cq-v4",
        module_id="core",
        scope="corpus",
        query="ASK {}",
        expected=ExpectedAnswer("oracle-v3", ask=True),
        reviewed_revision="review-v2",
    )
    context = context.model_copy(
        update={"base": replace(context.base, cqs=(catalogue,))}
    )
    selected = {
        "source": {
            "kind": "catalogue",
            "closure_sha256": context.base.closure_sha256,
            "module_id": "core",
            "cq_id": "catalogue",
        },
        "source_question_ids": ["catalogue"],
    }
    target = result("cq", question("one"))
    request = human(
        "merge", [selection("target", "one"), selected], (question("merged"),)
    )
    output = await decide.produce(frame({"target": target}, request, context))
    origin = output.consolidation.sources[1].origin
    assert (
        origin.revision == "cq-v4"
        and origin.catalogue_sha256 == context.base.cq_catalogues["core"].sha256
    )
    assert origin.closure_sha256 == context.base.closure_sha256
    assert (
        output.consolidation.status == "unassessed"
        and "query" not in output.questions[0].model_dump()
    )
    assert catalogue.expected.reviewed_revision == "oracle-v3"
    selected["source"]["closure_sha256"] = "f" * 64
    with pytest.raises(InvalidRequest, match="frozen ontology closure"):
        await decide.produce(
            frame(
                {"target": target},
                human(
                    "merge",
                    [selection("target", "one"), selected],
                    (question("merged"),),
                ),
                context,
            )
        )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "problem",
    [
        "unknown",
        "unbound",
        "omitted",
        "duplicate_origin",
        "merge_old_id",
        "reword_same",
        "retire_results",
    ],
)
async def test_invalid_selections_or_action_cannot_produce_valid_consolidation(problem):
    target = result("cq", question("one"))
    other = result("plan", question("two"), plan=True)
    inputs = {"target": target, "other": other}
    selections = [selection("target", "one"), selection("other", "two")]
    action, results = "merge", (question("merged"),)
    if problem == "unknown":
        selections[0] = selection("target", "absent")
    if problem == "unbound":
        selections[0] = selection("missing", "one")
    if problem == "omitted":
        selections.pop()
    if problem == "duplicate_origin":
        inputs["other"] = target
        selections[1] = selection("other", "one")
    if problem == "merge_old_id":
        results = (question("one"),)
    if problem == "reword_same":
        inputs.pop("other")
        selections.pop()
        action, results = "reword", (question("one"),)
    if problem == "retire_results":
        action = "retire"
    bound = frame(inputs, human(action, selections, results))
    with pytest.raises(InvalidRequest):
        await decide.produce(bound)


@pytest.mark.asyncio
async def test_generic_recipe_graph_pause_resume_records_multi_source_consolidation_without_provider():
    recipe = Recipe(
        id="consolidate",
        source=SOURCE,
        steps=(
            RecipeStep(
                id="decide",
                kind="decide",
                inputs={"target": "external.left", "other": "external.right"},
            ),
        ),
        external_inputs={"left": "cqs", "right": "plan"},
    )
    left, right = (
        result("cq", question("one")),
        result("plan", question("two"), plan=True),
    )
    graph = recipe_graph(recipe, REGISTRY)
    decision_node = next(node for node in graph.nodes if node.id == "decide")
    assert decision_node.inputs["other"].types == ("cqs", "plan")
    assert decision_node.additional_inputs.types == ("cqs", "plan")
    frozen = await prepared(
        REGISTRY,
        name="consolidate",
        recipe=recipe,
        bound_inputs={"external.left": left, "external.right": right},
    )
    provider = AsyncMock(
        side_effect=AssertionError("Human consolidation cannot call a model")
    )
    saved = AsyncMock()
    ports = RunPorts(
        REGISTRY,
        provider,
        StepServices(lambda function, arguments, **_: function(*arguments)),
        saved,
    )
    paused = await run(frozen, ports)
    assert paused.status == "paused"
    request = human(
        "merge",
        [selection("target", "one"), selection("other", "two")],
        (question("merged"),),
    )
    completed = await run(frozen, ports, human_inputs={"decide": request})
    assert completed.status == "complete" and completed.checkpoints[0].calls_used == 0
    payload = completed.checkpoints[0].result.payload
    assert payload["consolidation"]["action"] == "merge"
    assert len(payload["consolidation"]["sources"]) == 2
    provenance = build_provenance(
        frozen,
        completed.checkpoints,
        REGISTRY,
        bounded_executor=lambda function, arguments, **_: function(*arguments),
    )
    assert any(
        '"source_question_id":"two"' in str(value)
        for value in provenance.objects(None, PROV.value)
    )
    provider.assert_not_called()
    wrong = recipe.model_copy(
        update={"external_inputs": {"left": "cqs", "right": "model"}}
    )
    with pytest.raises(InvalidRequest) as rejected:
        resolve(wrong, REGISTRY)
    assert rejected.value.code == "recipe.input_kind_mismatch"
