"""Resolving the IRIs DMW issues over HTTP (K-4, M3-9-C12): browsers reach the contextual
view, machines get JSON or RDF, and a signed-out browser is handed to sign-in. Fictional
data only."""

from __future__ import annotations

from typing import TYPE_CHECKING
from urllib.parse import parse_qs, urlsplit

import pytest

from dmw.api.browser_sessions import SESSION_TAG_PARAMETER
from dmw.content.public.process import DMWP
from dmw.data import RUN_PROVENANCE_MAPPING, DatasetId
from dmw.kernel.dmw_terms import APPROVAL, MERGE
from tests.api.browser_tab import expire_every_session
from tests.api.project_groups import curate_kind, let_sole_curators_merge
from tests.api.routes.data.knowledge_world import annotated, curated, member, ok
from tests.api.routes.threads.test_threads_routes import _tool
from tests.api.threads_setup import (
    EMAIL,
    PASSWORD,
    accept_turn,
    connected_connector,
    message,
    receive_until,
)
from tests.support import at, each, facts_of, through_entry
from tests.threads.fictional_threads import annotation_step, finished_payload, one_step_workflow

if TYPE_CHECKING:
    from tests.api.threads_setup import ApiWorld

pytestmark = pytest.mark.mongo_integration


def test_browser_iri_returns_contextual_view_while_machine_reads_stay_json(
    api_world: ApiWorld,
) -> None:
    # Spec: M3-9-C12 says explicit HTML navigation reaches the contextual DMW view.
    world = api_world
    annotated(world)
    # Find the actual recorded result instead of assuming an entry number.
    listing = ok(
        world.client.get(
            f"/api/projects/{world.project_id}/knowledge-data/extractions", headers=world.headers
        )
    )
    source = str(at(listing, "items", 0, "source"))
    thread, entry = source.split("#")
    path = f"/id/extractions/{thread}/{entry}"
    browser = world.client.get(
        path, headers={**world.headers, "Accept": "text/html"}, follow_redirects=False
    )
    assert browser.status_code == 303
    assert browser.headers["location"] == f"/data/extractions/{thread}/{entry}"
    machine = world.client.get(path, headers={**world.headers, "Accept": "application/json"})
    assert machine.status_code == 200
    assert machine.json()["kind"] == "extraction_graph"
    # The redirect names the release page; that page's read checks access and existence.
    dataset_id = str(DatasetId.generate())
    browser_dataset = world.client.get(
        f"/id/datasets/{dataset_id}",
        headers={**world.headers, "Accept": "text/html"},
        follow_redirects=False,
    )
    assert browser_dataset.headers["location"] == f"/ontology/releases/{dataset_id}"

    extraction = ok(
        world.client.get(f"/api/knowledge-data/extractions/{thread}/{entry}", headers=world.headers)
    )
    for reference, view in (
        (str(at(extraction, "facts", "document")), "sources"),
        (str(at(extraction, "facts", "label_list")), "items"),
    ):
        item, blob = reference.split("@")
        response = world.client.get(
            f"/id/items/{item}/versions/{blob}",
            headers={**world.headers, "Accept": "text/html,application/n-quads;q=0"},
            follow_redirects=False,
        )
        assert response.status_code == 303
        assert response.headers["location"] == f"/{view}/{item}%40{blob}"


def test_signed_out_html_iri_hands_off_to_login_and_machine_auth_stays_401(
    api_world: ApiWorld,
) -> None:
    # Spec C12: a missing session must preserve the browser destination through sign-in.
    world = api_world
    world.client.cookies.clear()
    path = f"/id/threads/{world.thread_id}"
    browser = world.client.get(path, headers={"Accept": "text/html"}, follow_redirects=False)
    assert browser.status_code == 303
    assert browser.headers["location"].startswith("/login?resolver_login=%2Fid%2Fthreads%2F")
    machine = world.client.get(path, headers={"Accept": "application/json"})
    assert machine.status_code == 401
    assert machine.json()["code"] == "authentication_required"


def test_an_html_iri_opens_for_the_tab_that_names_its_session(api_world: ApiWorld) -> None:
    """Spec: Sol re-checks 4 and 5 P1 (session isolation, 30 Nov): an HTML IRI the browser
    opens with the session cookie but without naming a tab's session (an outside link) goes
    through the sign-in page, which asks before it continues with its tab's session; named, it
    opens at once. A continuation naming a session the cookie no longer holds (another tab
    signed in since) ends there: it is refused, not sent to the sign-in page again.

    Sol review of the browser-session table (P2): the page it opens names that session in
    turn, and the page's session check refuses it once another tab signed in meanwhile, so
    the page never takes over the other account."""
    world = api_world
    world.client.cookies.clear()
    path = f"/id/threads/{world.thread_id}"
    browser = {"Accept": "text/html", "cookie": world.cookie}
    untagged = world.client.get(path, headers=browser, follow_redirects=False)
    assert untagged.status_code == 303
    assert untagged.headers["location"].startswith("/login?resolver_login=%2Fid%2Fthreads%2F")
    tagged = world.client.get(
        path,
        params={SESSION_TAG_PARAMETER: world.session_tag},
        headers=browser,
        follow_redirects=False,
    )
    assert tagged.status_code == 303, tagged.text
    page = urlsplit(tagged.headers["location"])
    assert not page.path.startswith("/login")
    assert parse_qs(page.query)[SESSION_TAG_PARAMETER] == [world.session_tag]

    newer = world.client.post(
        "/api/accounts/sessions",
        json={"email": EMAIL, "password": PASSWORD, "transport": "cookie"},
    )
    assert newer.status_code == 201, newer.text
    world.client.cookies.clear()
    stale = world.client.get(
        path,
        params={SESSION_TAG_PARAMETER: world.session_tag},
        headers={"Accept": "text/html", "cookie": f"dmw_session={newer.cookies['dmw_session']}"},
        follow_redirects=False,
    )
    assert (stale.status_code, stale.json()["details"]) == (401, {"reason": "another_session"})
    page_check = world.client.get(
        "/api/accounts/sessions/current",
        params={SESSION_TAG_PARAMETER: world.session_tag},
        headers={"cookie": f"dmw_session={newer.cookies['dmw_session']}"},
    )
    assert (page_check.status_code, page_check.json()["details"]) == (
        401,
        {"reason": "another_session"},
    )


@pytest.mark.parametrize("lost", ["missing", "expired"])
def test_an_html_iri_continuation_whose_session_is_gone_ends(
    api_world: ApiWorld, monkeypatch: pytest.MonkeyPatch, lost: str
) -> None:
    """Spec: Sol re-check 6 P1: an HTML IRI the sign-in page continues to names its tab's
    session. When that session can't be read any more (its cookie is gone, or it expired),
    it is refused, not sent to sign in again, where it could go on as another account."""
    world = api_world
    world.client.cookies.clear()
    browser = {"Accept": "text/html"}
    if lost == "missing":
        browser["cookie"] = ""
    else:
        browser["cookie"] = world.cookie
        expire_every_session(monkeypatch)
    continued = world.client.get(
        f"/id/threads/{world.thread_id}",
        params={SESSION_TAG_PARAMETER: world.session_tag},
        headers=browser,
        follow_redirects=False,
    )
    assert continued.status_code == 401, continued.headers.get("location")
    assert continued.json()["code"] == "authentication_required"


def test_a_version_iri_chooses_its_representation_by_q_value(api_world: ApiWorld) -> None:
    """`q=0` excludes a format, a higher q-value is preferred, and JSON wins ties and
    wildcards (Sol review, round 3: the format was picked by substring before)."""
    world = api_world
    client = world.client
    source, _path, reader = curated(world)
    released = ok(
        client.post(
            f"/api/projects/{world.project_id}/releases",
            headers=world.headers,
            json={
                "metadata": {"title": "Fictional", "licence": "CC0-1.0"},
                "members": [source],
                "expected_latest_version": 0,
            },
        ),
        201,
    )
    iri_path = str(at(released, "version", "iri")).removeprefix("http://dmw.example.invalid")

    chosen = {
        accept: client.get(iri_path, headers={**reader, "Accept": accept}).headers["content-type"]
        for accept in (
            "application/n-quads;q=0, application/trig;q=1",
            "application/trig;q=0.1, application/n-quads;q=0.9",
            "application/n-quads;q=0",
            "application/json;q=0.5, application/trig",
            "*/*",
        )
    }

    assert [media.split(";")[0] for media in chosen.values()] == [
        "application/trig",
        "application/n-quads",
        "application/json",
        "application/trig",
        "application/json",
    ]


def test_run_and_change_set_iris_answer_project_readers_only(api_world: ApiWorld) -> None:
    """Review P2 (9 Dec): the run graph answers whoever may read the project; a caller
    outside it gets not-found for the Thread and the change set alike, and a change set not
    merged has no merge."""
    world = api_world
    client = world.client
    run = client.get(
        f"/id/threads/{world.thread_id}",
        headers={**world.headers, "Accept": "application/n-quads"},
    )
    assert run.status_code == 200, run.text
    assert RUN_PROVENANCE_MAPPING in run.text
    listing = client.get(
        f"/api/projects/{world.project_id}/content/change-sets", headers=world.headers
    ).json()
    change_set = str(listing[0]["change_set_id"])
    as_json = {**world.headers, "Accept": "application/json"}
    opened = client.get(f"/id/change-sets/{change_set}", headers=as_json)
    assert opened.status_code == 200, opened.text
    assert opened.json()["kind"] == "change_set"
    assert client.get(f"/id/change-sets/{change_set}/merge", headers=as_json).status_code == 404

    outsider, _ = member(world, "cy.outsider@example.invalid", None)
    for path, accept in (
        (f"/id/threads/{world.thread_id}", "application/n-quads"),
        (f"/id/change-sets/{change_set}", "application/json"),
        (f"/id/change-sets/{change_set}/provenance", "application/n-quads"),
    ):
        refused = client.get(path, headers={**outsider, "Accept": accept})
        assert refused.status_code == 404, (path, refused.text)


def test_a_merged_change_sets_provenance_answers_its_project_readers_only(
    api_world: ApiWorld,
) -> None:
    """Review r2 P3-4 (9 Dec): a merged change set's merge graph answers whoever may read its
    project; a caller outside it gets not-found, as for an ID no change set has. The graph
    names the approval of the merged head that came before the merge, and its IRI resolves."""
    world = api_world
    client = world.client
    # Curators are assigned explicitly in this world: the administrator curates prompts.
    administrator = str(
        at(ok(client.get("/api/accounts/sessions/current", headers=world.headers)), "user", "id")
    )
    curate_kind(client, world.headers, world.project_id, administrator, "prompt")
    let_sole_curators_merge(client, world.headers, world.project_id, "process", "editorial")
    proposed = client.post(
        f"/api/projects/{world.project_id}/content/change-sets",
        json={
            "title": "A fictional merged change",
            "edits": [
                {
                    "operation": "create",
                    "content": {
                        "kind": "prompt",
                        "name": "A merged fictional prompt",
                        "text": "Name the fictional places.",
                    },
                }
            ],
        },
        headers=world.headers,
    )
    assert proposed.status_code == 201, proposed.text
    change_set = str(proposed.json()["change_set"]["change_set_id"])
    approved = client.post(
        f"/api/content/change-sets/{change_set}/decisions",
        json={"kind": "approve", "reviewed_head": proposed.json()["head"]},
        headers=world.headers,
    )
    assert approved.status_code == 200, approved.text
    approval = str(at(approved.json(), "decisions", 0, "decision_id"))
    merged = client.post(
        f"/api/content/change-sets/{change_set}/merge",
        json={"reviewed_head": proposed.json()["head"], "reason": "Fictional."},
        headers=world.headers,
    )
    assert merged.status_code == 200, merged.text
    path = f"/id/change-sets/{change_set}/provenance"
    nquads = "application/n-quads"

    graph = client.get(path, headers={**world.headers, "Accept": nquads})
    assert graph.status_code == 200, graph.text
    assert RUN_PROVENANCE_MAPPING in graph.text
    assert f"<{DMWP.term('Merge').value}>" in graph.text
    assert f"<{DMWP.term('Approval').value}>" in graph.text
    assert f"<{MERGE.value}>" in graph.text
    assert f"<{APPROVAL.value}>" in graph.text
    approval_path = f"/id/change-sets/{change_set}/approvals/{approval}"
    assert f"{approval_path}>" in graph.text
    described = client.get(approval_path, headers={**world.headers, "Accept": "application/json"})
    assert described.status_code == 200, described.text
    assert described.json()["kind"] == "change_set_merge"

    outsider, _ = member(world, "dee.outsider@example.invalid", None)
    refused = client.get(path, headers={**outsider, "Accept": nquads})
    assert refused.status_code == 404, refused.text


def _publish_free_search_workflow(world: ApiWorld) -> tuple[str, str]:
    """A one-step text workflow that needs no subject, so a Run can start with no corpus
    bound and later bind one through settings while a turn is open (PG2)."""
    client, headers = world.client, world.headers
    prompt = {"kind": "prompt", "name": "Free search prompt", "text": "Search the corpus."}
    view = ok(
        client.post(
            f"/api/projects/{world.project_id}/content/change-sets",
            json={
                "title": "Add free search workflow",
                "edits": [{"operation": "create", "content": prompt}],
            },
            headers=headers,
        ),
        201,
    )
    change_set_id = str(at(view, "change_set", "change_set_id"))
    prompt_ref = str(at(view, "items", 0, "new"))
    prompt_item = prompt_ref.split("@", maxsplit=1)[0]
    step = annotation_step(prompt_ref, prompt_item, required=False).model_dump(mode="json")
    definition = step["definition"]
    assert isinstance(definition, dict)
    definition["placeholders"] = {}
    definition["tools"] = {"dmw": ["search_corpus"], "item_tools": [], "skill_servers": []}
    definition["output"] = {"kind": "text"}
    definition["context_compaction"] = {
        "method": "fit_to_budget",
        "version": 1,
        "parameters": {"maximum_input_tokens": 24000, "reduce_in_order": []},
    }
    view = ok(
        client.post(
            f"/api/content/change-sets/{change_set_id}/commits",
            json={
                "expected_head": view["head"],
                "edits": [{"operation": "create", "content": step}],
            },
            headers=headers,
        )
    )
    step_ref = next(
        str(item["new"])
        for item in each(view, "items")
        if isinstance(item, dict) and str(item["new"]) != prompt_ref
    )
    workflow = one_step_workflow(step_ref, start="automatic").model_dump(mode="json")
    view = ok(
        client.post(
            f"/api/content/change-sets/{change_set_id}/commits",
            json={
                "expected_head": view["head"],
                "edits": [{"operation": "create", "content": workflow}],
            },
            headers=headers,
        )
    )
    workflow_ref = next(
        str(item["new"])
        for item in each(view, "items")
        if isinstance(item, dict) and str(item["new"]) not in {prompt_ref, step_ref}
    )
    content = ok(client.get(f"/api/projects/{world.project_id}/content", headers=headers))
    return workflow_ref, f"{content['collection_id']}@{view['head']}"


def test_real_run_binding_a_corpus_while_a_turn_is_open_writes_no_false_version_of(
    api_world: ApiWorld,
) -> None:
    """PG2: a real Run can read a corpus version that none of its step requests names (start
    with corpus_version=None, open turn dispatched, bind corpus via settings_changed, reconnect
    and call search_corpus). The computed run graph names it as a collection version and never
    writes an item IRI or a false dmwp:versionOf."""
    world = api_world
    client, headers = world.client, world.headers
    workflow_ref, content_version = _publish_free_search_workflow(world)
    original_bindings = facts_of(world.thread_body)["bindings"]
    assert isinstance(original_bindings, dict)
    corpus_version = str(original_bindings["corpus_version"])
    corpus_id, commit = corpus_version.split("@")
    settings = facts_of(world.thread_body)["settings"]

    created = ok(
        client.post(
            f"/api/projects/{world.project_id}/threads",
            headers=headers,
            json={
                "title": "PG2 late-bound corpus",
                "workflow": workflow_ref,
                "bindings": {
                    "content_version": content_version,
                    "corpus_version": None,
                    "subject": None,
                },
                "settings": settings,
                "client_request_id": "pg2-late-corpus",
            },
        ),
        201,
    )
    thread_id = str(at(created, "thread_id"))

    # 1. Dispatch the turn with corpus_version=None, then disconnect before accepting it.
    with connected_connector(world) as connector:
        ok(
            client.post(
                f"/api/threads/{thread_id}/attach",
                json={"connector_id": world.connector_id},
                headers=headers,
            )
        )
        first_start = receive_until(connector, "turn.start")["payload"]
        assert isinstance(first_start, dict)

    # 2. Bind the corpus via settings_changed while the dispatched turn is still open.
    overview = ok(client.get(f"/api/threads/{thread_id}", headers=headers))
    ok(
        client.patch(
            f"/api/threads/{thread_id}/settings",
            headers=headers,
            json={
                "expected_last_entry_number": through_entry(overview),
                "settings": settings,
                "bindings": {
                    "content_version": content_version,
                    "corpus_version": corpus_version,
                    "subject": None,
                },
            },
        )
    )

    # 3. Reconnect: the dispatched turn is re-offered with a fresh MCP token, calls search_corpus.
    with connected_connector(world) as connector:
        redelivered = receive_until(connector, "turn.start")["payload"]
        assert isinstance(redelivered, dict)
        token = str(at(redelivered, "mcp", "token"))
        accept_turn(connector, redelivered)
        searched = _tool(world, token, "search_corpus", {"query": "Fabelmann"})
        assert searched["isError"] is False, searched
        connector.send_text(message("turn.finished", finished_payload(str(redelivered["turn_id"]))))
        receive_until(connector, "turn.finished.ack")

    # Confirm the real Thread log genuinely hit the PG2 path: no request names the corpus,
    # while the search_corpus tool call records corpus_version in references_read.
    entries = each(ok(client.get(f"/api/threads/{thread_id}/entries", headers=headers)), "entries")
    requests = [e for e in entries if at(e, "payload", "kind") == "turn_requested"]
    assert requests
    assert all(
        at(entry, "payload", "versions_used", "corpus_version") is None for entry in requests
    )
    tool_calls = [
        e
        for e in entries
        if at(e, "payload", "kind") == "tool_call" and at(e, "payload", "tool") == "search_corpus"
    ]
    assert len(tool_calls) == 1
    assert corpus_version in each(tool_calls[0], "payload", "references_read")

    # Check the computed run provenance graph.
    graph = client.get(
        f"/id/threads/{thread_id}", headers={**headers, "Accept": "application/n-quads"}
    )
    assert graph.status_code == 200, graph.text
    assert f"/id/collections/{corpus_id}/versions/{commit}>" in graph.text
    assert f"/id/items/{corpus_id}/versions/{commit}>" not in graph.text
    false_version_of = (
        f"<{DMWP.term('versionOf').value}> <http://dmw.example.invalid/id/items/{corpus_id}>"
    )
    assert false_version_of not in graph.text
