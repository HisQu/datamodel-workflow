"""The ontology read routes over MongoDB: a reader lists the terms of a merged model
version, searches them and reads one term with its restrictions and the items that use
it, and reads the version's checks, running again those that did not finish in time.
Fictional people and ontologies only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest
from fastapi.testclient import TestClient

from dmw.accounts import SystemGroup
from dmw.api.application import create_app
from dmw.data import EmbeddedCheckEngine
from dmw.data.checks.outcomes import cannot_run_results
from dmw.data.checks.worker_engine import ProcessCheckEngine
from dmw.kernel.checks import CannotRunReason, CheckReport
from tests.accounts.support import CREATOR_CURATES_NOTHING
from tests.api.project_groups import curate_kind, let_sole_curators_merge
from tests.content.mongo_support import (
    mongo_test_settings,
    release_test_database,
)
from tests.content.versioning.test_change_set_routes import (
    ADMINISTRATOR_EMAIL,
    _assert_problem,
    _log_in,
    _project_with_reader,
    invite_member,
)
from tests.fictional_ontologies import (
    CORE_TURTLE,
    FICTIONAL_NAMESPACE,
    PERSON_NAME_SHAPES_TURTLE,
    PERSONS_QUERY,
)

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Iterator
    from pathlib import Path

    from dmw.kernel.checks import CheckRequest

pytestmark = pytest.mark.mongo_integration

EX: Final = FICTIONAL_NAMESPACE
ITEM_KINDS: Final = ("ontology_module", "shapes", "competency_question")


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    # Curators are assigned explicitly here: the review rules are the subject.
    settings = mongo_test_settings(
        tmp_path,
        extra_configuration=CREATOR_CURATES_NOTHING,
    )
    try:
        with TestClient(create_app(settings)) as test_client:
            yield test_client
    finally:
        release_test_database(settings)


def _merged_model(client: TestClient) -> tuple[str, dict[str, str], str]:
    """A project whose main holds the fictional core, a shapes graph and a question; the
    reader's headers; the merged commit."""
    project_id, administrator, administrator_id, reader = _project_with_reader(client)
    for kind in ITEM_KINDS:
        curate_kind(client, administrator, project_id, administrator_id, kind)
    let_sole_curators_merge(client, administrator, project_id, "data_model")
    proposed = client.post(
        f"/api/projects/{project_id}/content/change-sets",
        headers=administrator,
        json={
            "title": "Add the fictional model",
            "edits": [
                {
                    "operation": "create",
                    "content": {"kind": "ontology_module", "name": "Core", "turtle": CORE_TURTLE},
                },
                {
                    "operation": "create",
                    "content": {
                        "kind": "shapes",
                        "name": "Persons have names",
                        "turtle": PERSON_NAME_SHAPES_TURTLE,
                    },
                },
                {
                    "operation": "create",
                    "content": {
                        "kind": "competency_question",
                        "question": "Which persons are there?",
                        "sparql": PERSONS_QUERY,
                        "example_answer": None,
                        "expected_result": {
                            "kind": "solutions",
                            "variables": ["person"],
                            "rows": [],
                        },
                        "tags": [],
                    },
                },
            ],
        },
    )
    assert proposed.status_code == 201, proposed.text
    body = proposed.json()
    merged = client.post(
        f"/api/content/change-sets/{body['change_set']['change_set_id']}/merge",
        headers=administrator,
        json={"reviewed_head": body["head"], "reason": "Base model."},
    )
    assert merged.status_code == 200, merged.text
    latest = client.get(f"/api/projects/{project_id}/content", headers=reader).json()
    return project_id, reader, latest["latest_version"].split("@")[1]


def test_reader_browses_searches_and_reads_a_term(client: TestClient) -> None:
    project_id, reader, commit = _merged_model(client)
    base = f"/api/projects/{project_id}/content/ontology"

    listing = client.get(f"{base}/terms", headers=reader)
    found = client.get(f"{base}/search", params={"query": "mon", "version": commit}, headers=reader)
    by_curie = client.get(f"{base}/search", params={"query": "ex:Monk"}, headers=reader)
    monk = client.get(f"{base}/term", params={"iri": f"{EX}Monk"}, headers=reader)
    person = client.get(
        f"{base}/term", params={"iri": f"{EX}Person", "version": commit}, headers=reader
    )

    assert listing.status_code == 200, listing.text
    terms = listing.json()
    assert terms["version"].endswith(f"@{commit}")
    (module,) = terms["modules"]
    assert module["name"] == "Core"
    assert {term["iri"] for term in terms["terms"]} >= {f"{EX}Monk", f"{EX}livesIn"}
    only_core = client.get(
        f"{base}/terms", params={"module": module["item_id"]}, headers=reader
    ).json()
    assert len(only_core["terms"]) == len(terms["terms"])
    assert [hit["term"]["iri"] for hit in found.json()["hits"]] == [f"{EX}Monastery", f"{EX}Monk"]
    assert found.json()["hits"][0]["matched"] == {
        "field": "label",
        "text": "Monastery",
        "language": "en",
    }
    assert by_curie.json()["hits"][0]["term"]["iri"] == f"{EX}Monk"
    assert by_curie.json()["hits"][0]["matched"]["field"] == "iri"
    assert monk.status_code == 200, monk.text
    details = monk.json()
    assert details["declared_in"] == [module["reference"]]
    assert details["labels"][0] | {"modules": []} == {
        "predicate": "http://www.w3.org/2000/01/rdf-schema#label",
        "text": "Monk",
        "language": "en",
        "datatype": None,
        "modules": [],
    }
    assert details["restrictions"] == [
        {
            "axiom": "subclass_of",
            "on_property": f"{EX}livesIn",
            "constraint": "some_values_from",
            "filler": f"{EX}Monastery",
            "filler_is_iri": True,
            "cardinality": None,
        }
    ]
    assert sorted(usage["kind"] for usage in person.json()["usage"]) == [
        "competency_question",
        "shapes",
    ]


def test_unknown_terms_and_versions_are_not_found(client: TestClient) -> None:
    project_id, reader, _ = _merged_model(client)
    base = f"/api/projects/{project_id}/content/ontology"

    unknown_term = client.get(f"{base}/term", params={"iri": f"{EX}Nobody"}, headers=reader)
    unknown_version = client.get(f"{base}/terms", params={"version": "1" * 40}, headers=reader)

    _assert_problem(unknown_term, 404, "resource_not_found")
    assert unknown_term.json()["details"]["resource_kind"] == "ontology_term"
    _assert_problem(unknown_version, 404, "resource_not_found")


class EngineRuns:
    """The server's check engine at its port, its runs counted; while `timing_out`, every
    run reads as stopped at the time limit, as the real engine reports a run that used its
    seconds. It has a cache identity of its own, so no report the engine gave before it
    answers in its place; its later runs, which really check, keep that identity."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.count = 0
        self.timing_out = True
        for engine in (EmbeddedCheckEngine, ProcessCheckEngine):
            monkeypatch.setattr(engine, "run_checks", self._counted(engine.run_checks))
            monkeypatch.setattr(engine, "cache_identity", "fictional: the engine, counted")

    def _counted[EngineT](
        self, original: Callable[[EngineT, CheckRequest], Awaitable[CheckReport]]
    ) -> Callable[[EngineT, CheckRequest], Awaitable[CheckReport]]:
        runs = self

        async def run_checks(engine: EngineT, request: CheckRequest) -> CheckReport:
            runs.count += 1
            if runs.timing_out:
                results = cannot_run_results(
                    request, CannotRunReason.TIME_LIMIT_EXCEEDED, "The run used its seconds."
                )
                return CheckReport("fictional", 0, None, results)
            return await original(engine, request)

        return run_checks


def test_checks_that_did_not_finish_in_time_run_again_when_a_reader_asks(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Spec (checks.md, reuse of a report): a version's report whose checks met the time limit
    answers a page's look; `again=true` runs them again and answers with the fresh report;
    a report that ran to its end is reused even then. Reading the checks is all it takes, and
    the server says when running them again may help."""
    project_id, reader, commit = _merged_model(client)
    checks = f"/api/projects/{project_id}/content/ontology/checks"
    runs = EngineRuns(monkeypatch)

    timed_out = client.get(checks, params={"version": commit}, headers=reader)
    assert timed_out.status_code == 200, timed_out.text
    assert timed_out.json()["status"] == "cannot_run"
    assert timed_out.json()["may_run_again"] is True
    runs.timing_out = False
    ran = runs.count
    looked = client.get(checks, params={"version": commit}, headers=reader)
    assert (looked.json(), runs.count) == (timed_out.json(), ran)  # a look reads the kept report

    again = client.get(checks, params={"version": commit, "again": "true"}, headers=reader)

    assert again.status_code == 200, again.text
    assert again.json()["status"] != "cannot_run"
    assert again.json()["may_run_again"] is False
    assert runs.count > ran
    ran = runs.count
    reused = client.get(checks, params={"version": commit, "again": "true"}, headers=reader)
    assert (reused.json(), runs.count) == (again.json(), ran)  # it ran to its end: kept
    anonymous = client.get(checks, params={"version": commit, "again": "true"})
    assert anonymous.status_code == client.get(checks, params={"version": commit}).status_code
    assert anonymous.status_code == 401
    administrator, _ = _log_in(client, ADMINISTRATOR_EMAIL)
    elsewhere = client.post(
        "/api/projects", json={"name": "Another project"}, headers=administrator
    )
    assert elsewhere.status_code == 201, elsewhere.text
    outsider = invite_member(
        client,
        administrator,
        elsewhere.json()["id"],
        SystemGroup.READERS,
        email="cy.fictional@example.invalid",
        display_name="Cy Fictional",
    )
    looks = client.get(checks, params={"version": commit}, headers=outsider)
    asks = client.get(checks, params={"version": commit, "again": "true"}, headers=outsider)
    assert looks.status_code in {403, 404}, looks.text  # a member of another project
    assert (asks.status_code, asks.json()) == (looks.status_code, looks.json())
