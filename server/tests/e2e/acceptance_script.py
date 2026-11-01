"""The MVP's acceptance script over the API with a fake connector and no LLM
(processes-build-plan.md#acceptance-script, WP8b), on the seeded example of the v1 workflow as
processes (`seed/processes`). Q-141 splits it into three runs, one per acceptance criterion of
20 Oct: A, the v1 workflow runs as processes; B, a model change is diffed, checked, blocked
while it fails and merged once clean; C, the agent changes the process and the next Run uses
it. Each function is one step a person or the connector takes: the WP8b test runs them all
(`test_acceptance_script.py`), the sandbox world the connector's (`acceptance_world.py`), and
the walks the people's. Fictional seed, people and texts only."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.kernel.json_forms.rfc8785 import jcs_digest
from dmw.seeding import DmwApiClient, read_process_seed, seed_processes
from tests.api.library_extraction import prepare
from tests.api.routes.threads.test_threads_routes import _tool
from tests.api.threads_setup import _new, _ok, accept_turn, message, receive_until
from tests.seed.seed_files import PETITIONS, SEED_DIRECTORY
from tests.seeding.in_process import CURATOR_EMAIL, PASSWORD, TestClientTransport
from tests.support import at, each, facts_of
from tests.threads.fictional_threads import finished_payload
from tests.threads.process_support import expand_tool, tool_step, use, workflow

if TYPE_CHECKING:
    from pydantic import JsonValue
    from starlette.testclient import WebSocketTestSession

    from dmw.content.public.project import ItemContent
    from tests.api.threads_setup import ApiWorld

PROJECT: Final = "Fictional demo"
GUIDELINE_WORKFLOW: Final = "01a153ae-35c1-736a-b530-cd99155e8b5a"
MODELLING_WORKFLOW: Final = "01a153ae-35c1-736a-b530-cd9b75a3865e"
ANNOTATE_STEP: Final = "01a153ae-35c1-736a-b530-cd909e4d4621"
ANNOTATE_PROMPT: Final = "01a153ae-35c1-736a-b530-cd8808789824"
ONTOLOGY: Final = "01a153ae-35c1-736a-b530-cd9f52b4c984"
ENTRY: Final = "V12/0001"
"""Ortwin Fabelmann's entry, whose own words name his diocese."""
OFFICES: Final = "Also mark every office a person holds, such as canon or notary."
"""What the process change adds to the annotate prompt (script step 5)."""
_EXAMPLE_PREFIXES: Final = (
    f"@prefix pd: <http://example.invalid/petitions/data/> .\n@prefix pet: <{PETITIONS}> .\n"
)
CHAPEL_TURTLE: Final = (
    "pet:ParishChurch a owl:Class ; rdfs:subClassOf pet:Benefice ; "
    'rdfs:label "Parish church"@en .\n'
)
"""The model change the agent proposes: one new class, a triple diff of three triples."""
NODE: Final[JsonValue] = {"runtime": "node", "runtime_version": "24.3.0", "sdk_version": "1.0.0"}
CHECK_WAIT_SECONDS: Final = 30


@dataclass
class Demo:
    """The seeded project: its administrator Ada (`world`'s, with her paired fake connector),
    her seeding client, and the entry the modelling Runs work on."""

    world: ApiWorld
    api: DmwApiClient
    project_id: str
    corpus_version: str
    entry: str

    def reference(self, item_id: str) -> str:
        """An item's version in the project's latest model version."""
        found = self.api.item_reference(self.project_id, item_id)
        assert found is not None, item_id
        return found

    def latest(self) -> str:
        return self.api.project_content(self.project_id).latest_version

    def get(self, path: str) -> dict[str, JsonValue]:
        return _ok(self.world.client.get(f"/api{path}", headers=self.world.headers))

    def post(self, path: str, body: JsonValue, status: int = 201) -> dict[str, JsonValue]:
        sent = self.world.client.post(f"/api{path}", json=body, headers=self.world.headers)
        return _ok(sent, status)


def seed_demo(world: ApiWorld) -> Demo:
    """Script step 1: `dmw-seed-processes` proposes and merges the seed in a new project."""
    api = DmwApiClient(TestClientTransport(world.client))
    user = api.log_in(CURATOR_EMAIL, PASSWORD)
    report = seed_processes(api, read_process_seed(SEED_DIRECTORY), project_name=PROJECT, user=user)
    assert report.corpus is not None
    corpus = report.corpus
    commit = corpus.corpus_version.split("@")[1]
    listing = _ok(
        world.client.get(
            f"/api/corpora/{corpus.corpus_id}/versions/{commit}/documents", headers=world.headers
        )
    )
    (entry,) = (
        str(at(document, "reference"))
        for document in each(listing, "documents")
        if at(document, "key") == ENTRY
    )
    return Demo(world, api, report.project_id, corpus.corpus_version, entry)


def start_run(demo: Demo, workflow: str, title: str) -> str:
    """A Run of the Workflow's latest version on the entry, run by Ada's fake agent."""
    started = demo.post(
        f"/projects/{demo.project_id}/threads",
        {
            "title": title,
            "workflow": demo.reference(workflow),
            "bindings": {
                "content_version": demo.latest(),
                "corpus_version": demo.corpus_version,
                "subject": demo.entry,
            },
            "settings": facts_of(demo.world.thread_body)["settings"],
            "client_request_id": f"start-{title}",
        },
    )
    return str(started["thread_id"])


def attach(demo: Demo, thread_id: str, connector: WebSocketTestSession) -> dict[str, JsonValue]:
    """The host puts the Run live on her PC; its first turn's start."""
    demo.post(f"/threads/{thread_id}/attach", {"connector_id": demo.world.connector_id}, status=200)
    return next_start(connector)


def next_start(connector: WebSocketTestSession) -> dict[str, JsonValue]:
    start = receive_until(connector, "turn.start")["payload"]
    assert isinstance(start, dict)
    return start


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
            "content": "# Annotation guideline\n\nMark every petitioner as a person.\n",
        },
    }
    turn: dict[str, JsonValue] = {"turn_id": start["turn_id"], "attempt": start["attempt"]}
    connector.send_text(message("turn.accepted", turn))
    connector.send_text(
        message(
            "turn.finished",
            {
                **turn,
                "outcome": "completed",
                "tool_run": {
                    "runtime": NODE,
                    "run_digest": str(at(start, "tool", "run_digest")),
                    "memoized": False,
                    "outputs": {
                        "guideline": {
                            "kind": "item",
                            "value": guideline,
                            "digest": jcs_digest(guideline),
                        }
                    },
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


def outputs_of(demo: Demo, thread_id: str, part: str) -> list[JsonValue]:
    """The Run's step outputs of one part, in order."""
    entries = demo.get(f"/threads/{thread_id}/entries")
    return [
        at(entry, "payload", "output")
        for entry in each(entries, "entries")
        if at(entry, "payload", "kind") == "step_output" and at(entry, "payload", "part") == part
    ]


def proposed_change_set(demo: Demo, thread_id: str) -> str:
    """The change set the Run's last proposing step opened."""
    change_sets = [
        output
        for output in outputs_of(demo, thread_id, "result")
        if isinstance(output, dict) and "change_set_id" in output
    ]
    return str(at(change_sets[-1], "change_set_id"))


def annotate(demo: Demo, connector: WebSocketTestSession, start: dict[str, JsonValue]) -> None:
    """Script step 4, first half: the connector writes out the entry's abbreviations (a tool
    turn), then the agent marks the petitioner and the parish church and finishes."""
    prepare(connector, start)
    start = next_start(connector)
    assert at(start, "step_key") == "annotate"
    accept_turn(connector, start)
    marks = (
        ("head", "Ortwin Fabelmann", "person"),
        ("petition.1", "par. eccl. s. Petri", "church"),
    )
    submitted = call(
        demo,
        start,
        "submit_annotations",
        {"annotations": [{"segment_path": p, "quote": q, "label": label} for p, q, label in marks]},
    )
    assert submitted["isError"] is False, submitted
    finish_agent(connector, start, "Marked the petitioner and the parish church.")


def call(
    demo: Demo, start: dict[str, JsonValue], tool: str, arguments: dict[str, JsonValue]
) -> dict[str, JsonValue]:
    """One MCP tool call of the turn's agent, with the turn's own token."""
    return _tool(demo.world, str(at(start, "mcp", "token")), tool, arguments)


def structured(result: dict[str, JsonValue]) -> dict[str, JsonValue]:
    assert result["isError"] is False, result
    content = result["structuredContent"]
    assert isinstance(content, dict)
    return content


def finish_agent(connector: WebSocketTestSession, start: dict[str, JsonValue], answer: str) -> None:
    connector.send_text(
        message("turn.finished", finished_payload(str(start["turn_id"]), answer=answer))
    )
    receive_until(connector, "turn.finished.ack")


def confirm_annotations(demo: Demo, thread_id: str) -> None:
    """Script step 4: a participant confirms the agent's annotations in the review step."""
    thread = demo.get(f"/threads/{thread_id}")
    waiting = at(thread, "facts", "projection", "open_human_step", "request_entry")
    demo.post(
        f"/threads/{thread_id}/human-inputs",
        {
            "answers_entry": waiting,
            "result": outputs_of(demo, thread_id, "result")[-1],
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
    turtle = f'{_EXAMPLE_PREFIXES}pd:ortwin a pet:Person ; pet:hasName "Ortwin Fabelmann" .\n'
    return {
        "kind": "few_shot_example",
        "name": "Ortwin Fabelmann's provision",
        "input_text": "Ortwin Fabelmann cler. Nirg. dioc.",
        "source": None,
        "output_turtle": turtle + model,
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
    structured(call(demo, start, "search_ontology_terms", {"query": "church"}))
    structured(call(demo, start, "read_term_cards", {"iris": [benefice]}))
    structured(call(demo, start, "find_term_usage", {"iri": benefice}))
    blob = demo.reference(ONTOLOGY).split("@")[1]
    edits: list[JsonValue] = [
        {
            "operation": "patch_rdf",
            "kind": "ontology_module",
            "item_id": ONTOLOGY,
            "based_on": blob,
            "add_turtle": CHAPEL_TURTLE,
            "remove_turtle": "",
        },
        {"operation": "create", "content": example(consistent=False)},
    ]
    proposed = structured(
        call(
            demo, start, "propose_change_set", {"title": "Model Ortwin's provision", "edits": edits}
        )
    )
    assert proposed["outcome"] == "proposed", proposed
    finish_agent(connector, start, "Proposed a parish church class and the entry's model.")


def revise_model_change(demo: Demo, change_set_id: str) -> None:
    """Script step 4, after the checks: the proposer corrects the entry's model."""
    review = demo.api.review(change_set_id)
    (example_id,) = (
        str(at(item, "item_id"))
        for item in each(demo.get(f"/content/change-sets/{change_set_id}"), "items")
        if at(item, "kind") == "few_shot_example"
    )
    demo.api.commit_item_edits(
        change_set_id,
        review.review.head,
        [{"operation": "replace", "item_id": example_id, "content": example(consistent=True)}],
    )


def merge(demo: Demo, change_set_id: str, reason: str) -> None:
    """A curator merges the head she reviewed (FR-VERSION-3: with her reason)."""
    demo.api.merge(change_set_id, demo.api.review(change_set_id).review.head, reason)


def ask_to_change_the_process(demo: Demo, connector: WebSocketTestSession, thread_id: str) -> None:
    """Script step 5: in the Run, a person asks for the change and starts the Workflow's
    process assistant; it reads the Workflow, step and prompt, validates its edits, and proposes
    them as one change set, each commit pinning the one before."""
    demo.post(
        f"/threads/{thread_id}/messages",
        {
            "text": "The annotate step should also mark offices; change the process.",
            "client_message_id": f"ask-{thread_id}",
        },
    )
    demo.post(
        f"/threads/{thread_id}/turns",
        {"kind": "step", "step_key": "assistant", "client_request_id": f"assist-{thread_id}"},
    )
    start = next_start(connector)
    assert at(start, "step_key") == "assistant"
    accept_turn(connector, start)
    listed = structured(call(demo, start, "list_process_items", {"kinds": ["workflow"]}))
    assert MODELLING_WORKFLOW in {str(at(item, "item_id")) for item in each(listed, "items")}
    read = {
        item: structured(call(demo, start, "read_process_item", {"item": demo.reference(item)}))
        for item in (MODELLING_WORKFLOW, ANNOTATE_STEP, ANNOTATE_PROMPT)
    }
    prompt = dict(_content(read[ANNOTATE_PROMPT]))
    prompt["text"] = f"{prompt['text']}\n\n{OFFICES}\n"
    commit = _propose(demo, start, None, ANNOTATE_PROMPT, prompt)
    step = _content(read[ANNOTATE_STEP])
    step_edit = {**step, "definition": {**_object(step["definition"]), "prompt": commit[1]}}
    commit = _propose(demo, start, commit, ANNOTATE_STEP, step_edit)
    workflow = _content(read[MODELLING_WORKFLOW])
    workflow_edit = {
        **workflow,
        "steps": [
            {**_object(use), "step": commit[1]} if at(use, "key") == "annotate" else use
            for use in each(workflow, "steps")
        ],
    }
    _propose(demo, start, commit, MODELLING_WORKFLOW, workflow_edit)
    finish_agent(connector, start, "Proposed the prompt, step and Workflow edits.")


def _propose(
    demo: Demo,
    start: dict[str, JsonValue],
    after: tuple[str, str, str] | None,
    item_id: str,
    content: dict[str, JsonValue],
) -> tuple[str, str, str]:
    """Validate an edit, then propose it (or add it to the change set); the change set, the new
    version and the head."""
    checked = structured(
        call(demo, start, "validate_definition", {"content": content, "item_id": item_id})
    )
    assert checked["valid"] is True, checked
    arguments: dict[str, JsonValue] = {
        "title": "Mark offices when annotating",
        "edits": [{"operation": "replace", "item_id": item_id, "content": content}],
    }
    if after is not None:
        arguments |= {"change_set_id": after[0], "expected_head": after[2]}
    proposed = structured(call(demo, start, "propose_change_set", arguments))
    (new,) = (
        str(at(item, "new_version"))
        for item in each(proposed, "items")
        if at(item, "item_id") == item_id
    )
    return str(proposed["change_set_id"]), new, str(proposed["head"])


def entries(demo: Demo, thread_id: str) -> list[dict[str, JsonValue]]:
    return [_object(entry) for entry in each(demo.get(f"/threads/{thread_id}/entries"), "entries")]


def payloads(demo: Demo, thread_id: str, kind: str) -> list[dict[str, JsonValue]]:
    """The Run's entry payloads of one kind, in order."""
    return [
        _object(entry["payload"])
        for entry in entries(demo, thread_id)
        if at(entry, "payload", "kind") == kind
    ]


def check_report(demo: Demo, thread_id: str) -> dict[str, JsonValue]:
    """The report of the Run's built-in check step, once the server has run it after the
    proposing turn's acknowledgement (it advances after the ack)."""
    deadline = time.monotonic() + CHECK_WAIT_SECONDS
    while True:
        reports = [
            _object(output["value"])
            for payload in payloads(demo, thread_id, "step_output")
            if isinstance(output := payload["output"], dict)
            and output.get("value_kind") == "check_report"
        ]
        if reports or time.monotonic() > deadline:
            assert reports, "the check step reported no checks"
            return reports[-1]
        time.sleep(0.05)


def statuses(report: dict[str, JsonValue]) -> dict[str, str]:
    """Each kind of check's status; a failure of any check of a kind fails the kind."""
    found: dict[str, str] = {}
    for result in each(report, "results"):
        kind, status = str(at(result, "kind")), str(at(result, "status"))
        found[kind] = status if found.get(kind) in (None, "passed") else found[kind]
    return found


def fork_onto_newest(demo: Demo, thread_id: str, workflow: str) -> str:
    """Script step 6: fork the Run where its annotations were reviewed, onto the newest
    content version and Workflow version; the fork's ID."""
    (review,) = (
        entry["number"]
        for entry in entries(demo, thread_id)
        if at(entry, "payload", "kind") == "human_input"
        and at(entry, "payload", "step_key") == "review_annotations"
    )
    bindings = _object(at(demo.get(f"/threads/{thread_id}"), "facts", "bindings"))
    forked = demo.post(
        f"/threads/{thread_id}/fork",
        {
            "at_entry": review,
            "title": "Annotate with offices",
            "bindings": {**bindings, "content_version": demo.latest()},
            "workflow": demo.reference(workflow),
            "continue_with_step": None,
            "client_request_id": f"fork-{thread_id}",
        },
    )
    return str(forked["thread_id"])


def start_unreviewed_tool(demo: Demo) -> str:
    """Script step 7: a tool, its step and a Workflow only in an open change set, and a Run of
    that Workflow on the latest merged version; the Run's ID."""
    view = demo.post(
        f"/projects/{demo.project_id}/content/change-sets",
        {"title": "An unreviewed tool", "edits": [_create(expand_tool())]},
    )
    view = _commit(demo, view, tool_step(_new(view, "tool")))
    view = _commit(demo, view, workflow([use("expand", _new(view, "step"))]))
    started = demo.post(
        f"/projects/{demo.project_id}/threads",
        {
            "title": "Run the unreviewed tool",
            "workflow": _new(view, "workflow"),
            "bindings": {
                "content_version": demo.latest(),
                "corpus_version": demo.corpus_version,
                "subject": demo.entry,
            },
            "settings": facts_of(demo.world.thread_body)["settings"],
            "client_request_id": "start-unreviewed",
        },
    )
    return str(started["thread_id"])


def _commit(demo: Demo, view: dict[str, JsonValue], content: ItemContent) -> dict[str, JsonValue]:
    change_set = at(view, "change_set", "change_set_id")
    return demo.post(
        f"/content/change-sets/{change_set}/commits",
        {"expected_head": view["head"], "edits": [_create(content)]},
        status=200,
    )


def _create(content: ItemContent) -> JsonValue:
    return {"operation": "create", "content": content.model_dump(mode="json")}


def _content(read: dict[str, JsonValue]) -> dict[str, JsonValue]:
    return _object(read["content"])


def _object(value: object) -> dict[str, JsonValue]:
    assert isinstance(value, dict)
    return value
