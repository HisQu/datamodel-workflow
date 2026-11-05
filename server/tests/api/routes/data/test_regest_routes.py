"""Spec: R4 / IM-DOCUMENTS, 5 Nov: one TTL pair supplies the whole regest view."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.api.routes.data.knowledge_world import ok
from tests.support import at, each

if TYPE_CHECKING:
    from tests.api.threads_setup import ApiWorld

pytestmark = pytest.mark.mongo_integration

PREFIXES = """
@prefix e: <https://example.invalid/> .
@prefix oa: <http://www.w3.org/ns/oa#> .
@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix dct: <http://purl.org/dc/terms/> .
@prefix schema: <https://schema.org/> .
"""


def test_paired_ttl_is_a_readable_regest_without_extraction_records(api_world: ApiWorld) -> None:
    response = api_world.client.post(
        f"/api/projects/{api_world.project_id}/knowledge-data/regest-view",
        headers=api_world.headers,
        json={
            "kind": "turtle",
            "abox": PREFIXES
            + """
e:doc schema:text "Ada petitions." .
e:s a e:Claim ; e:contains e:p .
e:p a e:Part ; e:contains e:s .
e:member rdf:subject e:ada ; rdf:predicate e:action ; rdf:object "petitions" ; dct:isPartOf e:s .
""",
            "tbox": PREFIXES + 'e:Claim rdfs:label "Petition" . e:Part rdfs:label "Clause" .',
            "profile": {
                "evidence": {"classes": ["https://example.invalid/Claim"]},
                "roles": {
                    "statement": ["https://example.invalid/Claim"],
                    "part": ["https://example.invalid/Part"],
                },
            },
        },
    )
    body = at(ok(response), "views", 0, "view")
    assert at(body, "sources", 0, "text") == "Ada petitions."
    assert [at(node, "label") for node in each(at(body, "nodes"))] == ["Clause", "Petition"]
    assert {
        (at(edge, "source"), at(edge, "target"))
        for edge in each(at(body, "relations"))
        if at(edge, "predicate") == "https://example.invalid/contains"
    } == {
        ("https://example.invalid/s", "https://example.invalid/p"),
        ("https://example.invalid/p", "https://example.invalid/s"),
    }
