"""The ontology read routes over MongoDB: a reader lists the terms of a merged model
version, searches them and reads one term with its restrictions and the items that use
it. Fictional people and ontologies only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest
from fastapi.testclient import TestClient

from dmw.api.application import create_app
from tests.accounts.support import CREATOR_CURATES_NOTHING
from tests.api.project_groups import curate_kind, let_sole_curators_merge
from tests.content.mongo_support import (
    mongo_test_settings,
    release_test_database,
)
from tests.content.versioning.test_change_set_routes import (
    _assert_problem,
    _project_with_reader,
)
from tests.fictional_ontologies import (
    CORE_TURTLE,
    FICTIONAL_NAMESPACE,
    PERSON_NAME_SHAPES_TURTLE,
    PERSONS_QUERY,
)

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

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
