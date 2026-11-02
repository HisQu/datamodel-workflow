"""The MVP's acceptance script over the API with a fake connector and no LLM
(processes-build-plan.md#acceptance-script, WP8b), on the seeded example of the v1 workflow as
processes (`acceptance_demo.py`). Q-141 splits it into three runs, one per acceptance criterion
of 20 Oct: A, the v1 workflow runs as processes; B, a model change is diffed, checked, blocked
while it fails and merged once clean; C, the agent changes the process and the next Run uses
it. Each function is one step a person or the connector takes: the WP8b test runs them all
(`test_acceptance_script.py`), the sandbox world the connector's (`acceptance_world.py`), and
the walks the people's. Fictional seed, people and texts only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.kernel.checks import CheckStatus
from dmw.kernel.json_forms.rfc8785 import jcs_digest
from tests.api.library_extraction import prepare
from tests.api.threads_setup import _new, accept_turn, message, receive_until
from tests.e2e.acceptance_demo import (
    as_object,
    call,
    entries,
    eventually,
    finish_agent,
    last_result,
    payloads,
    start_run,
)
from tests.seed.seed_files import PETITIONS
from tests.support import at, each, waiting_request
from tests.threads.fictional_threads import finished_payload
from tests.threads.process_support import expand_tool, tool_step, use, workflow

if TYPE_CHECKING:
    from pydantic import JsonValue
    from starlette.testclient import WebSocketTestSession

    from dmw.content.public.project import ItemContent
    from tests.e2e.acceptance_demo import Demo

GUIDELINE_WORKFLOW: Final = "01a153ae-35c1-736a-b530-cd99155e8b5a"
MODELLING_WORKFLOW: Final = "01a153ae-35c1-736a-b530-cd9b75a3865e"
ANNOTATE_STEP: Final = "01a153ae-35c1-736a-b530-cd909e4d4621"
ANNOTATE_PROMPT: Final = "01a153ae-35c1-736a-b530-cd8808789824"
ONTOLOGY: Final = "01a153ae-35c1-736a-b530-cd9f52b4c984"
GUIDELINE_TEXT: Final = "Mark every petitioner as a person, with the name as the entry writes it."
"""What the guideline tool's fake run writes (script step 3), for annotate to read."""
OFFICES: Final = "Also mark every office a person holds, such as canon or notary."
"""What the process change adds to the annotate prompt (script step 5)."""
ASK: Final = "The annotate step should also mark offices; change the process."
ANSWER: Final = "The annotate step marks people, places and benefices, not offices yet."
PARISH_CHURCH: Final = (
    "pet:ParishChurch a owl:Class ; rdfs:subClassOf pet:Benefice ; "
    'rdfs:label "Parish church"@en .\n'
)
"""The model change the agent proposes: one new class, a triple diff of three triples."""


def render_guideline(connector: WebSocketTestSession, start: dict[str, JsonValue]) -> None:
    """Script step 3: the connector runs the guideline tool with no prompt and returns it."""
    assert (at(start, "step_key"), at(start, "route", "kind")) == ("render", "tool_runtime")
    assert start.get("prompt") is None, "a tool step sends no prompt"
    guideline: JsonValue = {
        "ref": None,
        "kind": "artifact",
        "content": {
            "kind": "artifact",
            "name": "Annotation guideline",
            "media_type": "text/markdown",
            "schema": "markdown",
            "derived_from": [],
            "content": f"# Annotation guideline\n\n{GUIDELINE_TEXT}\n",
        },
    }
    turn: dict[str, JsonValue] = {"turn_id": start["turn_id"], "attempt": start["attempt"]}
    connector.send_text(message("turn.accepted", turn))
    output = {"kind": "item", "value": guideline, "digest": jcs_digest(guideline)}
    connector.send_text(
        message(
            "turn.finished",
            {
                **turn,
                "outcome": "completed",
                "tool_run": {
                    "runtime": {
                        "runtime": "node",
                        "runtime_version": "24.3.0",
                        "sdk_version": "1.0.0",
                    },
                    "run_digest": str(at(start, "tool", "run_digest")),
                    "memoized": False,
                    "outputs": {"guideline": output},
                    "usage": finished_payload(str(start["turn_id"]))["usage"],
                },
                "provider_contact": "none",
                "problem": None,
                "started_at": "2026-10-20T09:00:00.000Z",
                "finished_at": "2026-10-20T09:00:01.000Z",
            },
        )
    )
    receive_until(connector, "turn.finished.ack")


def annotate(demo: Demo, connector: WebSocketTestSession, start: dict[str, JsonValue]) -> None:
    """Script step 4, first half: the connector writes out the entry's abbreviations (a tool
    turn), then the agent marks the petitioner and the parish church and finishes."""
    prepare(connector, start)
    start = demo.next_start(connector)
    assert at(start, "step_key") == "annotate"
    accept_turn(connector, start)
    marks = (
        ("head", "Ortwin Fabelmann", "person"),
        ("petition.1", "par. eccl. s. Petri", "church"),
    )
    annotations: list[JsonValue] = [
        {"segment_path": path, "quote": quote, "label": label} for path, quote, label in marks
    ]
    call(demo, start, "submit_annotations", {"annotations": annotations})
    finish_agent(connector, start, "Marked the petitioner and the parish church.")


def confirm_annotations(demo: Demo, thread_id: str) -> None:
    """Script step 4: a participant confirms the agent's annotations in the review step."""

    def waiting() -> list[int]:
        request = waiting_request(demo.get(f"/threads/{thread_id}"))
        return [] if request is None else [request]

    (request,) = eventually(waiting, demo, thread_id)
    demo.post(
        f"/threads/{thread_id}/human-inputs",
        {
            "answers_entry": request,
            "result": last_result(demo, thread_id),
            "comment": "Checked against the entry.",
            "client_request_id": f"confirm-{thread_id}",
        },
    )


def example(*, consistent: bool) -> JsonValue:
    """The entry's model as a few-shot example. Inconsistent, it makes Ortwin an institution as
    well as a person (disjoint classes) and leaves out his benefice's diocese (BeneficeShape)."""
    church = "pd:sonstwo-petri a pet:Benefice, pet:ParishChurch"
    model = (
        f"{church} ; pet:inDiocese pd:nirg .\npd:nirg a pet:Diocese .\n"
        if consistent
        else f"{church} .\npd:ortwin a pet:Institution .\n"
    )
    return {
        "kind": "few_shot_example",
        "name": "Ortwin Fabelmann's provision",
        "input_text": "Ortwin Fabelmann cler. Nirg. dioc.",
        "source": None,
        "output_turtle": (
            "@prefix pd: <http://example.invalid/petitions/data/> .\n"
            f"@prefix pet: <{PETITIONS}> .\n"
            f'pd:ortwin a pet:Person ; pet:hasName "Ortwin Fabelmann" .\n{model}'
        ),
        "notes": "",
        "tags": ["fictional"],
    }


def propose_model_change(
    demo: Demo, connector: WebSocketTestSession, start: dict[str, JsonValue]
) -> None:
    """Script step 4, second half: the agent looks the terms up as the `ontology-lookup` skill
    says, then proposes a new class and the entry's model, which fails the checks on purpose."""
    assert at(start, "step_key") == "propose"
    accept_turn(connector, start)
    benefice = f"{PETITIONS}Benefice"
    call(demo, start, "search_ontology_terms", {"query": "church"})
    call(demo, start, "read_term_cards", {"iris": [benefice]})
    call(demo, start, "find_term_usage", {"iri": benefice})
    patch: JsonValue = {
        "operation": "patch_rdf",
        "kind": "ontology_module",
        "item_id": ONTOLOGY,
        "based_on": demo.reference(ONTOLOGY).split("@")[1],
        "add_turtle": PARISH_CHURCH,
        "remove_turtle": "",
    }
    edits: list[JsonValue] = [patch, {"operation": "create", "content": example(consistent=False)}]
    proposed = call(
        demo, start, "propose_change_set", {"title": "Model Ortwin's provision", "edits": edits}
    )
    assert proposed["outcome"] == "proposed", proposed
    finish_agent(connector, start, "Proposed a parish church class and the entry's model.")


def check_report(demo: Demo, thread_id: str) -> dict[str, JsonValue]:
    """The report of the Run's built-in check step, which the server runs once the proposing
    turn is acknowledged."""

    def reports() -> list[dict[str, JsonValue]]:
        return [
            as_object(output["value"])
            for payload in payloads(demo, thread_id, "step_output")
            if isinstance(output := payload["output"], dict)
            and output.get("value_kind") == "check_report"
        ]

    return eventually(reports, demo, thread_id)[-1]


def statuses(report: dict[str, JsonValue]) -> dict[str, str]:
    """Each kind of check's status; any failing check of a kind fails the kind."""
    found: dict[str, str] = {}
    for result in each(report, "results"):
        kind, status = str(at(result, "kind")), str(at(result, "status"))
        found[kind] = status if found.get(kind) in (None, CheckStatus.PASSED) else found[kind]
    return found


def revise_model_change(demo: Demo, change_set_id: str) -> None:
    """Script step 4, after the checks: the proposer corrects the entry's model."""
    (example_id,) = (
        str(at(item, "item_id"))
        for item in each(demo.get(f"/content/change-sets/{change_set_id}"), "items")
        if at(item, "kind") == "few_shot_example"
    )
    demo.api.commit_item_edits(
        change_set_id,
        demo.api.review(change_set_id).review.head,
        [{"operation": "replace", "item_id": example_id, "content": example(consistent=True)}],
    )


def ask_to_change_the_process(demo: Demo, connector: WebSocketTestSession, thread_id: str) -> None:
    """Script step 5: in the Run, a person asks for the change and the agent answers; a Run's
    replies read and change no process items (`ThreadStarts.default_settings`), so the person
    then starts the Workflow's process assistant. It reads the Workflow, step and prompt,
    validates its edits, and proposes them as one change set, each commit pinning the one
    before."""
    demo.post(
        f"/threads/{thread_id}/messages",
        {"text": ASK, "client_message_id": f"ask-{thread_id}"},
    )
    reply = demo.next_start(connector)
    assert at(reply, "step_key") is None, "a message gets a reply turn"
    accept_turn(connector, reply)
    finish_agent(connector, reply, ANSWER)
    demo.post(
        f"/threads/{thread_id}/turns",
        {"kind": "step", "step_key": "assistant", "client_request_id": f"assist-{thread_id}"},
    )
    start = demo.next_start(connector)
    assert at(start, "step_key") == "assistant"
    accept_turn(connector, start)
    listed = call(demo, start, "list_process_items", {"kinds": ["workflow"]})
    assert MODELLING_WORKFLOW in {str(at(item, "item_id")) for item in each(listed, "items")}
    read = {
        item: as_object(
            call(demo, start, "read_process_item", {"item": demo.reference(item)})["content"]
        )
        for item in (MODELLING_WORKFLOW, ANNOTATE_STEP, ANNOTATE_PROMPT)
    }
    prompt = read[ANNOTATE_PROMPT]
    commit = _propose(
        demo, start, None, ANNOTATE_PROMPT, {**prompt, "text": f"{prompt['text']}\n\n{OFFICES}\n"}
    )
    step = read[ANNOTATE_STEP]
    definition = {**as_object(step["definition"]), "prompt": commit[1]}
    commit = _propose(demo, start, commit, ANNOTATE_STEP, {**step, "definition": definition})
    flow = read[MODELLING_WORKFLOW]
    uses: list[JsonValue] = [
        {**as_object(use), "step": commit[1]} if at(use, "key") == "annotate" else as_object(use)
        for use in each(flow, "steps")
    ]
    _propose(demo, start, commit, MODELLING_WORKFLOW, {**flow, "steps": uses})
    finish_agent(connector, start, "Proposed the prompt, step and Workflow edits.")


def _propose(
    demo: Demo,
    start: dict[str, JsonValue],
    after: tuple[str, str, str] | None,
    item_id: str,
    content: dict[str, JsonValue],
) -> tuple[str, str, str]:
    """Validate an edit, then propose it, or add it to the change set `after` opened; the
    change set, the edited item's new version and the head."""
    checked = call(demo, start, "validate_definition", {"content": content, "item_id": item_id})
    assert checked["valid"] is True, checked
    arguments: dict[str, JsonValue] = {
        "title": "Mark offices when annotating",
        "edits": [{"operation": "replace", "item_id": item_id, "content": content}],
    }
    if after is not None:
        arguments |= {"change_set_id": after[0], "expected_head": after[2]}
    proposed = call(demo, start, "propose_change_set", arguments)
    (new,) = (
        str(at(item, "new_version"))
        for item in each(proposed, "items")
        if at(item, "item_id") == item_id
    )
    return str(proposed["change_set_id"]), new, str(proposed["head"])


def fork_onto_newest(demo: Demo, thread_id: str, workflow_item: str) -> str:
    """Script step 6: fork the Run where its annotations were reviewed, onto the newest
    content version and Workflow version; the fork's ID."""
    run = entries(demo, thread_id)
    (request,) = (
        entry["number"]
        for entry in run
        if at(entry, "payload", "kind") == "human_step_requested"
        and at(entry, "payload", "step_key") == "review_annotations"
    )
    (review,) = (
        entry["number"]
        for entry in run
        if at(entry, "payload", "kind") == "human_input"
        and at(entry, "payload", "answers_entry") == request
    )
    bindings = as_object(at(demo.get(f"/threads/{thread_id}"), "facts", "bindings"))
    forked = demo.post(
        f"/threads/{thread_id}/fork",
        {
            "at_entry": review,
            "title": "Annotate with offices",
            "bindings": {**bindings, "content_version": demo.latest()},
            "workflow": demo.reference(workflow_item),
            "continue_with_step": None,
            "client_request_id": f"fork-{thread_id}",
        },
    )
    return str(forked["thread_id"])


def rerun_annotate(demo: Demo, connector: WebSocketTestSession, fork: str) -> dict[str, JsonValue]:
    """Script step 6, in the fork: its host puts it live and runs annotate, which is due but,
    in a fork, starts only when asked (`StepProgress.automatic_eligible`, T-10); its start."""
    demo.post(f"/threads/{fork}/attach", {"connector_id": demo.world.connector_id}, status=200)
    demo.post(
        f"/threads/{fork}/turns",
        {"kind": "step", "step_key": "annotate", "client_request_id": f"rerun-{fork}"},
    )
    return demo.next_start(connector)


def start_unreviewed_tool(demo: Demo) -> str:
    """Script step 7: a tool, its step and a Workflow only in an open change set, and a Run of
    that Workflow on the latest merged version; the Run's ID."""
    view = demo.post(
        f"/projects/{demo.project_id}/content/change-sets",
        {"title": "An unreviewed tool", "edits": [_create(expand_tool())]},
    )
    view = _commit(demo, view, tool_step(_new(view, "tool")))
    view = _commit(demo, view, workflow([use("expand", _new(view, "step"))]))
    return start_run(demo, _new(view, "workflow"), "Run the unreviewed tool")


def _commit(demo: Demo, view: dict[str, JsonValue], content: ItemContent) -> dict[str, JsonValue]:
    change_set = at(view, "change_set", "change_set_id")
    return demo.post(
        f"/content/change-sets/{change_set}/commits",
        {"expected_head": view["head"], "edits": [_create(content)]},
        status=200,
    )


def _create(content: ItemContent) -> JsonValue:
    return {"operation": "create", "content": content.model_dump(mode="json")}
