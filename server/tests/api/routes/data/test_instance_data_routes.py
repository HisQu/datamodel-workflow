"""Instance data end to end with every module real (M3-4, knowledge-data.md K-9): a fake
connector submits an ABox for the invented entry through the MCP endpoint; invented model
terms, a missing quote and a shapes violation are refused with every problem listed;
the valid submission becomes a proposed result whose individuals have stable IRIs, each
statement tracing to its exact span; a reviewer of the project accepts it.
Fictional people, devices and texts only."""

from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING, Final

import pytest
from fastapi.testclient import TestClient

from dmw.api.application import create_app
from dmw.content.public.project import OntologyModuleContent, ShapesContent
from dmw.kernel.checks import InferenceMode
from tests.api.draft_support import draft_text, draft_tool
from tests.api.project_groups import stop_curating_kind
from tests.api.routes.data.acceptance import add_acceptance_workflow, decide_in_review
from tests.api.routes.threads.test_threads_routes import _started_turn
from tests.api.threads_setup import (
    ENTRY,
    SERVER_ORIGIN,
    ApiWorld,
    accept_turn,
    build_api_world,
    connected_connector,
    message,
    receive_until,
)
from tests.content.mongo_support import (
    mongo_test_settings,
    release_test_database,
)
from tests.fictional_ontologies import FICTIONAL_NAMESPACE, PREFIXES
from tests.support import at, each, facts_of
from tests.threads.fictional_threads import finished_payload

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from httpx2 import Response
    from pydantic import JsonValue

pytestmark = pytest.mark.mongo_integration

IRI_BASE: Final = "http://dmw.example.invalid/id"
EX: Final = FICTIONAL_NAMESPACE
MODEL: Final = (
    OntologyModuleContent(
        kind="ontology_module",
        name="Fictional register model",
        turtle=PREFIXES
        + """
ex:Person a owl:Class ; rdfs:label "Person"@en .
ex:Monastery a owl:Class ; rdfs:label "Monastery"@en .
ex:livesIn a owl:ObjectProperty ; rdfs:domain ex:Person ; rdfs:range ex:Monastery .
ex:name a owl:DatatypeProperty ; rdfs:label "name"@en ; rdfs:domain ex:Person .
""",
    ),
    ShapesContent(
        kind="shapes",
        name="Persons have names",
        turtle=PREFIXES
        + """
ex:PersonShape a sh:NodeShape ; sh:targetClass ex:Person ;
    sh:property [ sh:path ex:name ; sh:minCount 1 ; sh:message "A person needs a name." ] .
""",
        inference=InferenceMode.NONE,
    ),
)
PREFIX_LINES: Final = f"@prefix ex: <{EX}> .\n@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"


@pytest.fixture
def api_world(tmp_path: Path) -> Iterator[ApiWorld]:
    settings = mongo_test_settings(
        tmp_path,
        extra_configuration=(
            "[threads]\n"
            f'[threads.connector_hub]\npublic_origin = "{SERVER_ORIGIN}"\n'
            f'[data.identifiers]\niri_base = "{IRI_BASE}"\n'
        ),
    )
    try:
        with TestClient(create_app(settings)) as client:
            yield build_api_world(client, model=MODEL)
    finally:
        release_test_database(settings)


def _ok(response: Response, status: int = 200) -> dict[str, JsonValue]:
    assert response.status_code == status, response.text
    body = response.json()
    assert isinstance(body, dict)
    return body


def _statement(turtle: str, path: str, quote: str) -> dict[str, JsonValue]:
    return {"turtle": turtle, "evidence": [{"segment_path": path, "quote": quote}]}


def _problems(result: dict[str, JsonValue]) -> str:
    assert result["isError"] is True, result
    return str(at(result, "structuredContent", "problem", "details", "problems"))


def _named_on_its_document(world: ApiWorld, summary: object) -> tuple[str, str]:
    """A lead choosing results for a reading round recognises each by its Run, who asked for
    the step and what it was about (the owner, 15 Dec: "how do we select the runs"). Returns
    the result's Run and entry."""
    client = world.client
    document = str(at(summary, "document")).split("@", 1)[0]
    on_document = _ok(
        client.get(
            f"/api/projects/{world.project_id}/knowledge-data/documents/{document}/extractions",
            headers=world.headers,
        )
    )
    (result,) = each(on_document, "items")
    me = at(_ok(client.get("/api/accounts/sessions/current", headers=world.headers)), "user", "id")
    assert at(result, "run_title") == facts_of(world.thread_body)["title"]
    assert at(result, "made_by") == me
    assert str(at(result, "subject")).startswith(document)
    thread_id, entry = str(at(summary, "source")).split("#")
    return thread_id, entry


def test_instance_data_is_gated_recorded_with_stable_iris_and_decided(
    api_world: ApiWorld,
) -> None:
    world = api_world
    client = world.client
    with connected_connector(world) as connector:
        start = _started_turn(world, connector)
        token = str(at(start, "mcp", "token"))
        accept_turn(connector, start)
        refused = draft_tool(
            world,
            connector,
            token,
            "submit_instance_data",
            draft_text(
                [
                    _statement('entity:x ex:invented "y" .', "head", "Not in the text"),
                    _statement("_:b a ex:Person .", "head", "cleric"),
                ],
                PREFIX_LINES,
            ),
        )
        problems = _problems(refused)
        assert "no property of the bound data model" in problems
        assert "Blank nodes are not allowed" in problems
        assert "Evidence: 'Not in the text' in segment head: the quote occurs nowhere" in problems
        nameless = draft_tool(
            world,
            connector,
            token,
            "submit_instance_data",
            draft_text(
                [_statement("entity:ortwin a ex:Person .", "head", "Ortwin Fabelmann")],
                PREFIX_LINES,
            ),
        )
        assert "A person needs a name." in _problems(nameless)
        submitted = draft_tool(
            world,
            connector,
            token,
            "submit_instance_data",
            draft_text(
                [
                    _statement(
                        'entity:ortwin a ex:Person ; ex:name "Ortwin Fabelmann" .',
                        "head",
                        "Ortwin Fabelmann",
                    ),
                    _statement(
                        "entity:ortwin ex:livesIn entity:sonstwo . entity:sonstwo a ex:Monastery .",
                        "subentry.1",
                        "Sonstwo",
                    ),
                ],
                PREFIX_LINES,
            ),
        )
        assert submitted["isError"] is False, submitted
        draft = _draft_regest(world, submitted)
        connector.send_text(message("turn.finished", finished_payload(str(start["turn_id"]))))
        receive_until(connector, "turn.finished.ack")

    listed = _ok(
        client.get(
            f"/api/projects/{world.project_id}/knowledge-data/extractions", headers=world.headers
        )
    )
    (summary,) = each(listed, "items")
    assert (at(summary, "kind"), at(summary, "statements"), at(summary, "state")) == (
        "instance_data",
        2,
        "proposed",
    )
    thread_id, entry = _named_on_its_document(world, summary)
    # The answer counts what was recorded and names its entry, never the data itself: in a
    # demo Run (4 Nov) a 139-statement answer went over the result limit, and the agent
    # replaced the recorded extraction with a cut-down one. Two statements, four triples.
    assert at(submitted, "structuredContent") == {
        "accepted": 2,
        "triples": 4,
        "output_entry": int(entry),
    }
    path = f"/api/knowledge-data/extractions/{thread_id}/{entry}"
    extraction = _ok(client.get(path, headers=world.headers))
    first, second = each(extraction, "instance_statements")
    ortwin = f"<{IRI_BASE}/extractions/{thread_id}/{entry}/entities/ortwin>"
    assert any(str(line).startswith(ortwin) for line in each(first, "triples"))
    assert str(at(first, "evidence", 0, "quote")) == "Ortwin Fabelmann"
    assert str(at(second, "evidence", 0, "segment")).endswith("#subentry.1")
    # The creator curates every kind through Curators (creator_curates); not this one now.
    stop_curating_kind(client, world.headers, world.project_id, "knowledge_data")
    # Producing-step curators do not decide on project knowledge data.
    assert at(_ok(client.get(path, headers=world.headers)), "can_decide") is False
    assert client.post(f"{path}/review", headers=world.headers).status_code == 403
    administrator = str(
        at(_ok(client.get("/api/accounts/sessions/current", headers=world.headers)), "user", "id")
    )
    _ok(
        client.post(
            f"/api/projects/{world.project_id}/curators",
            headers=world.headers,
            json={
                "user_id": administrator,
                "item_kind": "knowledge_data",
                "item_id": world.project_id,
            },
        ),
        201,
    )
    assert at(_ok(client.get(path, headers=world.headers)), "can_decide") is True
    _assert_waits_unless_its_run_is_closed(world, thread_id, path, str(at(summary, "source")))
    # The individual's IRI resolves like every IRI DMW issues (K-4).
    entity_path = f"/id/extractions/{thread_id}/{entry}/entities/ortwin"
    assert client.get(entity_path, headers=world.headers).status_code == 200

    # The document's page shows what is accepted on its version, and nothing proposed (F94).
    accepted_path = (
        f"/api/projects/{world.project_id}/knowledge-data/document-versions/"
        f"{at(extraction, 'facts', 'document')}/accepted-statements"
    )
    assert each(_ok(client.get(accepted_path, headers=world.headers)), "items") == []

    add_acceptance_workflow(client, world.headers, world.project_id, administrator)
    decide_in_review(client, world.headers, str(at(summary, "source")))
    assert at(_ok(client.get(path, headers=world.headers)), "state") == "accepted"
    (accepted,) = each(_ok(client.get(accepted_path, headers=world.headers)), "items")
    assert at(accepted, "source") == at(summary, "source")
    assert at(accepted, "model") == at(extraction, "facts", "instance_data", "model")
    assert each(accepted, "statements") == each(extraction, "instance_statements")

    _assert_recorded_regest(world, extraction, str(at(summary, "source")), draft)


def _assert_waits_unless_its_run_is_closed(
    world: ApiWorld, thread_id: str, path: str, source: str
) -> None:
    # The result waits for its curator in the inbox. Spec: the orchestrator, 15 Dec, on
    # Johannes's 1 Dec 13:07 and 15 Dec words: a closed Run asks no one for anything, so its
    # result leaves the inbox, still undecided, and Reopen brings it back.
    client = world.client
    inbox_path = f"/api/projects/{world.project_id}/reviews/inbox"

    def waiting() -> list[object]:
        read = _ok(client.get(inbox_path, headers=world.headers))
        return [at(entry, "source") for entry in each(read, "knowledge_data", "waiting_for_me")]

    assert waiting() == [source]
    _ok(client.post(f"/api/threads/{thread_id}/close", headers=world.headers))
    assert waiting() == []
    assert at(_ok(client.get(path, headers=world.headers)), "state") == "proposed"
    _ok(client.post(f"/api/threads/{thread_id}/reopen", headers=world.headers))
    assert waiting() == [source]


def _draft_regest(world: ApiWorld, submitted: dict[str, JsonValue]) -> dict[str, JsonValue]:
    # Spec: M4 note §1: a Run's draft output reads in the one regest view before it is
    # recorded, admitted by the Run's project; another project's route refuses it.
    draft_key = f"{world.thread_id}#{at(submitted, 'structuredContent', 'output_entry')}"
    document = _output_document(world, draft_key)
    draft = _ok(_regest(world, world.project_id, document, [draft_key]))
    created = world.client.post(
        "/api/projects", headers=world.headers, json={"name": "Fictional other"}
    )
    refused = _regest(world, str(at(_ok(created, 201), "id")), document, [draft_key])
    assert refused.status_code == 404, refused.text
    return draft


def _regest(world: ApiWorld, project: str, document: str, sources: list[str] | None) -> Response:
    return world.client.get(
        f"/api/projects/{project}/knowledge-data/regest-view",
        headers=world.headers,
        params={"document": document} | ({} if sources is None else {"sources": sources}),
    )


def _output_document(world: ApiWorld, entry_key: str) -> str:
    """The document a step's submitted instance data is about, from its entry."""
    thread_id, number = entry_key.split("#")
    page = _ok(
        world.client.get(
            f"/api/threads/{thread_id}/entries", params={"after": 0}, headers=world.headers
        )
    )
    (entry,) = [entry for entry in each(page, "entries") if at(entry, "number") == int(number)]
    return str(at(entry, "payload", "output", "document"))


def _assert_recorded_regest(
    world: ApiWorld, extraction: object, source: str, draft: dict[str, JsonValue]
) -> None:
    # Spec: IM-DOCUMENTS / R4 / #202 step 1: a recorded corpus document opens as a regest
    # read purely from its graph, with the statements the result's own page shows, so one
    # renderer draws both; corpus references are not project-content items.
    document = str(at(extraction, "facts", "document"))
    response = _regest(world, world.project_id, document, None)
    regest = _ok(response)
    assert any(at(text, "text") == ENTRY for text in each(regest, "parts"))
    # #104: each part that is one of the document's segments names its path, which opens
    # that segment's own text; the document itself names none.
    for text in each(regest, "parts"):
        path = at(text, "segment_path")
        if not each(text, "parents"):
            assert path is None
            continue
        assert isinstance(path, str)
        opened = _ok(
            world.client.get(
                f"/api/content/documents/{document}/segments/{path}", headers=world.headers
            )
        )
        assert at(opened, "text") == at(text, "text")
    (result,) = each(regest, "results")
    assert at(result, "source") == source
    assert at(result, "revision") == source
    assert f"{at(regest, 'document', 'id')}@{at(regest, 'document', 'version')}" == document
    assert at(result, "model") == at(extraction, "facts", "instance_data", "model")
    recorded = each(extraction, "instance_statements")
    shown = each(result, "statements")
    assert [[at(row, key) for key in ("number", "key", "note", "triples")] for row in shown] == [
        [at(row, key) for key in ("number", "iri", "note", "triples")] for row in recorded
    ]
    # Evidence comes from the OA anchors: the same words at the same document-wide offsets.
    assert [
        [
            [at(span, key) for key in ("source", "start", "end", "quote")]
            for span in each(row, "evidence")
        ]
        for row in shown
    ] == [
        [
            [at(span, key) for key in ("segment_iri", "start", "end", "quote")]
            for span in each(row, "evidence")
        ]
        for row in recorded
    ]
    # M4 note §1: individuals, rows and terms are served, not parsed in the browser.
    ortwin, sonstwo = (
        f"{IRI_BASE}/extractions/{source.replace('#', '/')}/entities/{n}"
        for n in ("ortwin", "sonstwo")
    )
    assert {at(i, "key"): each(i, "classes") for i in each(regest, "individuals")} == {
        ortwin: [f"{EX}Person"],
        sonstwo: [f"{EX}Monastery"],
    }
    assert {"subject": ortwin, "predicate": f"{EX}livesIn", "value": {"individual": sonstwo}} in [
        row for statement in shown for row in each(statement, "rows")
    ]
    assert {at(term, "iri"): at(term, "label") for term in each(regest, "terms")}[
        f"{EX}Person"
    ] == "Person"
    # A draft and the result recorded from it read alike: one projection, one body.
    assert regest == draft
    # W-14 via D: parts assembled as a vita serve as one result; a statement two parts share
    # shows once, with its words, numbered as the assembly's membership counts.
    vita = _ok(
        world.client.get(
            f"/api/projects/{world.project_id}/knowledge-data/regest-view",
            headers=world.headers,
            params={"document": document, "sources": [source, source], "assembled": True},
        )
    )
    (merged,) = each(vita, "results")
    assert at(merged, "source") == source
    assert [[at(row, key) for key in ("number", "note")] for row in each(merged, "statements")] == [
        [at(row, key) for key in ("number", "note")] for row in shown
    ]
    assert [each(row, "evidence") for row in each(merged, "statements")] == [
        each(row, "evidence") for row in shown
    ]
    # A vita that names no parts yet reads nothing, not whatever is accepted on its document.
    unnamed = world.client.get(
        f"/api/projects/{world.project_id}/knowledge-data/regest-view",
        headers=world.headers,
        params={"document": document, "assembled": True},
    )
    assert unnamed.status_code == HTTPStatus.UNPROCESSABLE_CONTENT
    # The body is a function of what it names: a cache that holds it is told so.
    cached = world.client.get(
        f"/api/projects/{world.project_id}/knowledge-data/regest-view",
        headers={**world.headers, "If-None-Match": response.headers["ETag"]},
        params={"document": document},
    )
    assert cached.status_code == 304
