"""Spec: R4 / IM-DOCUMENTS: read an exact example paired with its pinned TBox; M4 note §1: the
examples route returns the regest view's one body, with a strong ETag."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.api.routes.data.knowledge_world import ok
from tests.api.test_pinned_library_reads import _merged
from tests.api.test_role_item_reads import _created
from tests.data.knowledge.test_regest_view import ABOX, PREFIXES, TBOX, E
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
                    "content": {"evidence": {"classes": [E + "Grant"]}},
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
    path = f"/api/projects/{project}/knowledge-data/regest-view/examples/{example}"
    response = client.get(path, headers=headers, params={"version": str(view["head"])})
    body = ok(response)
    assert at(body, "format") == "dmw-regest-view/2"
    assert at(body, "parts", 0, "text") == "A😀 echo echo"
    (result,) = each(body, "results")
    assert at(result, "view") == profile_ref
    (statement,) = each(result, "statements")
    assert [at(row, "value") for row in each(statement, "rows")] == [
        {"individual": E + "abbey"},
        {"term": E + "Grant"},
    ]
    assert [at(i, "name") for i in each(body, "individuals")] == ["Ada", None]
    # The same identity, the same body: a cache that holds it is told so.
    etag = response.headers["ETag"]
    again = client.get(
        path,
        headers={**headers, "If-None-Match": etag},
        params={"version": str(view["head"])},
    )
    assert again.status_code == 304


def test_a_release_that_binds_no_view_reads_with_the_projects_current_one(
    api_world: ApiWorld,
) -> None:
    """Spec: document-view.md, the recorded departure from DV-4 (24 Nov): a result whose release
    binds no view reads with the project's current binding, as the web view lays it out; the
    server reads the same view, so a reading round counts the units the reader is shown (C-B29)."""
    client, headers, project = api_world.client, api_world.headers, api_world.project_id
    actor = str(at(ok(client.get("/api/accounts/sessions/current", headers=headers)), "user", "id"))
    before = _merged(
        client,
        headers,
        project,
        actor,
        [
            {
                "operation": "create",
                "content": {
                    "kind": "ontology_module",
                    "name": "Fictional terms",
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
        for item in each(before, "items")
        if at(item, "kind") == "few_shot_example"
    )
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
                    "content": {"evidence": {"classes": [E + "Grant"]}},
                }
            )
        ],
    )
    profile_ref = str(at(each(profile, "items")[0], "new"))
    _merged(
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
            )
        ],
    )
    path = f"/api/projects/{project}/knowledge-data/regest-view/examples/{example}"
    body = ok(client.get(path, headers=headers, params={"version": str(before["head"])}))
    (result,) = each(body, "results")
    assert at(result, "view") == profile_ref
