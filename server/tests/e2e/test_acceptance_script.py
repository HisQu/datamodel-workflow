"""WP8b: the acceptance script with the fake connector, once per batch in the merge gate
(processes-build-plan.md#acceptance-script). Its three tests are Q-141's three runs, one per
acceptance criterion of 20 Oct (memory note `mvp-acceptance`): A, "the whole v1 development
workflow is modelled as processes"; B, "the SHACL and consistency layers work"; C, "you can
talk with the LLM about the processes, and the processes are data that can be changed". The
fake connector stands in for the LLM and the PC; everything else is the real server over
MongoDB. Fictional seed, people and texts only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from dmw.api.application import create_app
from dmw.kernel.checks import CheckKind, CheckStatus
from tests.api.library_extraction import connected_connector
from tests.api.routes.threads.test_threads_routes import _rpc
from tests.api.threads_setup import SERVER_ORIGIN, build_api_world
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.e2e.acceptance_demo import (
    as_object,
    attach,
    entries,
    eventually,
    merge,
    payloads,
    proposed_change_set,
    seed_demo,
    start_run,
)
from tests.e2e.acceptance_script import (
    ANNOTATE_PROMPT,
    GUIDELINE_TEXT,
    GUIDELINE_WORKFLOW,
    MODELLING_WORKFLOW,
    OFFICES,
    ONTOLOGY,
    annotate,
    ask_to_change_the_process,
    check_report,
    confirm_annotations,
    fork_onto_newest,
    propose_model_change,
    render_guideline,
    rerun_annotate,
    revise_model_change,
    start_unreviewed_tool,
    statuses,
)
from tests.seed.seed_files import GUIDELINE_ITEM_ID, PETITIONS, SEED_DIRECTORY
from tests.support import at, each

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from pydantic import JsonValue
    from starlette.testclient import WebSocketTestSession

    from tests.api.threads_setup import ApiWorld
    from tests.e2e.acceptance_demo import Demo

pytestmark = pytest.mark.mongo_integration

MAIN_ROW = ["annotate", "review_annotations", "propose", "check", "assistant"]
QUESTIONS = len(list((SEED_DIRECTORY / "items" / "competency-questions").glob("*.json")))


def _questions(report: dict[str, JsonValue]) -> list[str]:
    """The statuses of a check report's competency questions."""
    return [
        str(at(result, "status"))
        for result in each(report, "results")
        if at(result, "kind") == CheckKind.COMPETENCY_QUESTION
    ]


@pytest.fixture
def api_world(tmp_path: Path) -> Iterator[ApiWorld]:
    settings = mongo_test_settings(
        tmp_path,
        extra_configuration=(
            f'[threads]\n[threads.connector_hub]\npublic_origin = "{SERVER_ORIGIN}"\n'
        ),
    )
    try:
        with TestClient(create_app(settings)) as client:
            yield build_api_world(client)
    finally:
        release_test_database(settings)


def _modelled(demo: Demo, connector: WebSocketTestSession) -> str:
    """Script step 4 up to the checks: a modelling Run on the entry; its ID."""
    thread = start_run(demo, demo.reference(MODELLING_WORKFLOW), "Model Ortwin's entry")
    annotate(demo, connector, attach(demo, thread, connector))
    confirm_annotations(demo, thread)
    propose = demo.next_start(connector)
    tools = _rpc(demo.world, demo.token(propose), "tools/list")
    offered = {str(at(tool, "name")) for tool in each(tools, "result", "tools")}
    assert {"read_term_cards", "find_term_usage", "search_ontology_terms"} <= offered
    propose_model_change(demo, connector, propose)
    return thread


def test_run_a_the_v1_workflow_is_seeded_shown_and_run_as_processes(api_world: ApiWorld) -> None:
    demo = seed_demo(api_world)
    listed = demo.get(f"/projects/{demo.project_id}/content/workflows")
    names = {str(at(item, "name")) for item in each(listed, "workflows")}
    assert {
        "Build the annotation guideline",
        "Modelling mode: annotate and model",
        "Improve this process",
    } <= names
    plans = demo.get(
        f"/projects/{demo.project_id}/content/workflows/"
        f"{demo.reference(MODELLING_WORKFLOW)}/step-plans"
    )
    keys = [str(at(plan, "step_key")) for plan in each(plans, "steps")]
    assert [key for key in keys if key in MAIN_ROW] == MAIN_ROW
    assert keys.index("annotate") > 0, "the entry's preparation is planned before the main row"
    guideline_before = demo.reference(GUIDELINE_ITEM_ID)

    with connected_connector(api_world) as connector:
        guideline_run = start_run(demo, demo.reference(GUIDELINE_WORKFLOW), "Build the guideline")
        render_guideline(connector, attach(demo, guideline_run, connector))
        change_set = proposed_change_set(demo, guideline_run)
        open_sets = demo.api.change_sets(demo.project_id, state="open")
        assert change_set in {item.change_set_id for item in open_sets}, "it waits in Reviews"
        merge(demo, change_set, "The guideline reads right.")
        assert demo.reference(GUIDELINE_ITEM_ID) != guideline_before
        modelling = start_run(demo, demo.reference(MODELLING_WORKFLOW), "Annotate Ortwin's entry")
        annotate(demo, connector, attach(demo, modelling, connector))
        confirm_annotations(demo, modelling)
        assert at(demo.next_start(connector), "step_key") == "propose"

    (tool_turn,) = payloads(demo, modelling, "tool_turn_requested")
    assert str(at(tool_turn, "step_key")).endswith("expand"), "the entry's preparation ran first"
    turns = payloads(demo, modelling, "turn_requested")
    assert [at(turn, "step_key") for turn in turns] == ["annotate", "propose"]
    assert at(turns[0], "versions_used", "prompt") == demo.reference(ANNOTATE_PROMPT)
    assert GUIDELINE_TEXT in str(at(turns[0], "input")), "annotate reads the merged guideline"


def test_run_b_a_model_change_is_diffed_checked_blocked_and_merged_once_clean(
    api_world: ApiWorld,
) -> None:
    demo = seed_demo(api_world)
    ontology_before = demo.reference(ONTOLOGY)
    with connected_connector(api_world) as connector:
        thread = _modelled(demo, connector)
        report = check_report(demo, thread)
    change_set = proposed_change_set(demo, thread)
    assert at(report, "change_set_id") == change_set
    assert {statuses(report)[kind] for kind in ("consistency", "shapes")} == {CheckStatus.FAILED}
    assert len(_questions(report)) == QUESTIONS, "every seeded competency question is checked"

    proposed = demo.get(f"/content/change-sets/{change_set}")
    (module,) = (item for item in each(proposed, "items") if at(item, "kind") == "ontology_module")
    assert (at(module, "triples", "added_count"), at(module, "triples", "removed_count")) == (3, 0)
    assert f"{PETITIONS}ParishChurch" in each(module, "triples", "touched_terms")
    blocked = demo.get(f"/content/change-sets/{change_set}/review")
    assert at(blocked, "merge_blocks", "blocked") is True
    assert each(blocked, "merge_blocks", "inconsistency_check_ids")
    (violation,) = each(blocked, "merge_blocks", "shape_violations", "introduced")
    assert "sonstwo-petri" in str(at(violation, "finding", "focus"))
    refused = demo.world.client.post(
        f"/api/content/change-sets/{change_set}/merge",
        json={"reviewed_head": at(blocked, "review", "head"), "reason": "Merge anyway."},
        headers=demo.world.headers,
    )
    assert refused.status_code == 409, refused.text
    assert at(refused.json(), "code") == "merge_blocked_by_inconsistency"
    assert demo.reference(ONTOLOGY) == ontology_before

    revise_model_change(demo, change_set)
    clean = demo.get(f"/content/change-sets/{change_set}/review")
    assert at(clean, "merge_blocks", "blocked") is False
    checked = as_object(demo.get(f"/content/change-sets/{change_set}")["checks"])
    checks = statuses(checked)
    assert {checks[kind] for kind in ("consistency", "shapes")} == {CheckStatus.PASSED}
    assert _questions(checked) == [CheckStatus.PASSED] * QUESTIONS
    merge(demo, change_set, "Clean now: Ortwin is a person and the church has its diocese.")
    assert demo.reference(ONTOLOGY) != ontology_before


def test_run_c_the_agent_changes_the_process_and_the_next_run_uses_it(
    api_world: ApiWorld,
) -> None:
    demo = seed_demo(api_world)
    prompt_before = demo.reference(ANNOTATE_PROMPT)
    with connected_connector(api_world) as connector:
        thread = _modelled(demo, connector)
        check_report(demo, thread)
        ask_to_change_the_process(demo, connector, thread)
        change_set = proposed_change_set(demo, thread)
        proposal = demo.get(f"/content/change-sets/{change_set}")
        edited = {str(at(item, "kind")) for item in each(proposal, "items")}
        assert edited == {"prompt", "step", "workflow"}
        merge(demo, change_set, "Offices are worth marking.")
        prompt_after = demo.reference(ANNOTATE_PROMPT)
        assert prompt_after != prompt_before
        original = len(entries(demo, thread))
        fork = fork_onto_newest(demo, thread, MODELLING_WORKFLOW)
        rerun = rerun_annotate(demo, connector, fork)
        assert at(rerun, "step_key") == "annotate"
        unreviewed = start_unreviewed_tool(demo)
        demo.post(
            f"/threads/{unreviewed}/attach", {"connector_id": demo.world.connector_id}, status=200
        )
        problems = eventually(lambda: payloads(demo, unreviewed, "problem"), demo, unreviewed)

    (turn,) = [
        turn
        for turn in payloads(demo, fork, "turn_requested")
        if at(turn, "turn_id") == at(rerun, "turn_id")
    ]
    assert at(turn, "versions_used", "prompt") == prompt_after
    assert OFFICES in str(at(turn, "input"))
    assert len(entries(demo, thread)) == original, "the original Run is unchanged"
    assert [at(problem, "problem", "code") for problem in problems] == ["tool_not_reviewed"]
    for requested in ("tool_turn_requested", "turn_requested"):
        assert payloads(demo, unreviewed, requested) == [], "nothing ran"
