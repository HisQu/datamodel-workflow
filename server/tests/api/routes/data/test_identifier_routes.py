"""Resolving the IRIs DMW issues over HTTP (K-4, M3-9-C12): browsers reach the contextual
view, machines get JSON or RDF, and a signed-out browser is handed to sign-in. Fictional
data only."""

from __future__ import annotations

from typing import TYPE_CHECKING
from urllib.parse import parse_qs, urlsplit

import pytest

from dmw.api.browser_sessions import SESSION_TAG_PARAMETER
from dmw.data import RUN_PROVENANCE_MAPPING, DatasetId
from dmw.kernel.dmw_terms import APPROVAL, MERGE
from tests.api.browser_tab import expire_every_session
from tests.api.project_groups import curate_kind, let_sole_curators_merge
from tests.api.routes.data.knowledge_world import annotated, curated, member, ok
from tests.api.threads_setup import EMAIL, PASSWORD
from tests.support import at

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
