"""Spec: R4 / IM-DOCUMENTS: read an exact example paired with its pinned TBox."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.api.routes.data.knowledge_world import ok
from tests.api.test_pinned_library_reads import _merged
from tests.api.test_role_item_reads import _created
from tests.data.knowledge.test_regest_view import ABOX, PREFIXES, PROFILE, TBOX
from tests.support import at, each

if TYPE_CHECKING:
    from tests.api.threads_setup import ApiWorld

pytestmark = pytest.mark.mongo_integration


def test_a_pinned_example_is_readable_without_extraction_records(api_world: ApiWorld) -> None:
    client, headers, project = api_world.client, api_world.headers, api_world.project_id
    actor = str(at(ok(client.get("/api/accounts/sessions/current", headers=headers)), "user", "id"))
    profile = _merged(
        client,
        headers,
        project,
        actor,
        [
            _created(
                {
                    "name": "View",
                    "schema": "dmw-abox-view/1",
                    "content": PROFILE.model_dump(mode="json"),
                }
            )
        ],
    )
    profile_ref = str(at(each(profile, "items")[0], "new"))
    view = _merged(
        client,
        headers,
        project,
        actor,
        [
            _created(
                {
                    "name": "Bindings",
                    "schema": "dmw-bindings/1",
                    "content": {
                        "module": "project",
                        "libraries": {},
                        "roles": {"abox_view": profile_ref.split("@", maxsplit=1)[0]},
                    },
                }
            ),
            {
                "operation": "create",
                "content": {
                    "kind": "ontology_module",
                    "name": "Fictional terms",
                    # The document view names its classes: the data model declares them (DV-3).
                    "turtle": PREFIXES + TBOX + "e:Claim a rdfs:Class .\ne:Part a rdfs:Class .\n",
                },
            },
            {
                "operation": "create",
                "content": {
                    "kind": "few_shot_example",
                    "name": "Ada's petition",
                    "input_text": "A\U0001f600 echo echo",
                    "source": None,
                    "notes": "",
                    "tags": [],
                    "output_turtle": PREFIXES + ABOX,
                },
            },
        ],
    )
    example = next(
        str(at(item, "new"))
        for item in each(view, "items")
        if at(item, "kind") == "few_shot_example"
    )
    response = client.get(
        f"/api/projects/{project}/knowledge-data/regest-view/examples/{example}",
        headers=headers,
        params={"version": str(view["head"])},
    )
    body = at(ok(response), "views", 0, "view")
    assert at(body, "sources", 0, "text") == "A\U0001f600 echo echo"
    assert [at(node, "label") for node in each(at(body, "nodes"))] == ["Clause", None, "Claim"]
    assert {
        (at(edge, "source"), at(edge, "target"))
        for edge in each(at(body, "relations"))
        if at(edge, "predicate") == "https://example.invalid/contains"
    } == {
        ("https://example.invalid/s", "https://example.invalid/p"),
        ("https://example.invalid/t", "https://example.invalid/p"),
        ("https://example.invalid/p", "https://example.invalid/s"),
    }
