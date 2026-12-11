"""Resolving a curation decision's IRI over HTTP before any dataset release (statement audit
gap 7, council C1): acceptances serve RDF via `acceptance_quads` (`dmw-acceptance@2`),
non-acceptances stay JSON-only with 404 on `/provenance`, and callers outside the project get
404. Fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.accounts import SystemGroup
from dmw.content.public.process import DMWP
from dmw.data import ACCEPTANCE_MAPPING, CurationDecisionId
from dmw.kernel.dmw_terms import ACCEPTANCE, ProvenanceRole
from tests.api.project_groups import curate_kind
from tests.api.routes.data.acceptance import add_acceptance_workflow, decide_in_review
from tests.api.routes.data.knowledge_world import annotated, curated, member, ok
from tests.support import at, each

if TYPE_CHECKING:
    from tests.api.threads_setup import ApiWorld

pytestmark = pytest.mark.mongo_integration


def test_acceptance_iri_serves_rdf_before_release_for_project_readers_only(
    api_world: ApiWorld,
) -> None:
    """Gap 7: a curator's acceptance has RDF at `/id/curation-decisions/{id}` and
    `/id/curation-decisions/{id}/provenance` before any dataset release; outsiders and
    unknown IDs get 404."""
    world = api_world
    client = world.client
    source, _path, reader = curated(world)
    thread, entry = source.split("#", maxsplit=1)
    extraction = ok(client.get(f"/api/knowledge-data/extractions/{thread}/{entry}", headers=reader))
    decision_id = str(at(extraction, "decisions", 0, "decision_id"))
    curator_id = str(at(extraction, "decisions", 0, "curator"))
    decision_path = f"/id/curation-decisions/{decision_id}"
    provenance_path = f"{decision_path}/provenance"

    # Before any release, N-Quads and TriG both serve the standalone acceptance graph.
    for path in (decision_path, provenance_path):
        nquads = client.get(path, headers={**reader, "Accept": "application/n-quads"})
        assert nquads.status_code == 200, (path, nquads.text)
        assert nquads.headers["content-type"].startswith("application/n-quads")
        assert ACCEPTANCE_MAPPING in nquads.text
        assert f"<{DMWP.term('Acceptance').value}>" in nquads.text
        assert f"<{ACCEPTANCE.value}>" in nquads.text
        assert f"<{ProvenanceRole.CURATOR.iri.value}>" in nquads.text
        assert f"/id/extractions/{thread}/{entry}>" in nquads.text
        assert f"/id/users/{curator_id}>" in nquads.text
        assert f"{provenance_path}>" in nquads.text

    trig = client.get(decision_path, headers={**reader, "Accept": "application/trig"})
    assert trig.status_code == 200, trig.text
    assert trig.headers["content-type"].startswith("application/trig")

    described = ok(client.get(decision_path, headers={**reader, "Accept": "application/json"}))
    assert described["kind"] == "curation_decision"
    assert described["project_id"] == world.project_id
    assert described["api_path"] == f"/api/knowledge-data/extractions/{thread}/{entry}"
    assert "application/n-quads" in each(described, "rdf_formats")

    outsider, _ = member(world, "eli.outsider@example.invalid", None)
    unknown = f"/id/curation-decisions/{CurationDecisionId.generate()}"
    for headers, path, accept in (
        (outsider, decision_path, "application/n-quads"),
        (outsider, decision_path, "application/json"),
        (outsider, provenance_path, "application/n-quads"),
        (reader, unknown, "application/n-quads"),
    ):
        refused = client.get(path, headers={**headers, "Accept": accept})
        assert refused.status_code == 404, (path, accept, refused.text)


def test_rejection_iri_has_no_acceptance_rdf_and_returns_404_at_provenance(
    api_world: ApiWorld,
) -> None:
    """Only acceptances have acceptance provenance RDF; rejections stay JSON-only."""
    world = api_world
    client = world.client
    annotated(world)
    listing = ok(
        client.get(
            f"/api/projects/{world.project_id}/knowledge-data/extractions", headers=world.headers
        )
    )
    source = str(at(listing, "items", 0, "source"))
    thread, entry = source.split("#", maxsplit=1)
    administrator = str(
        at(ok(client.get("/api/accounts/sessions/current", headers=world.headers)), "user", "id")
    )
    curate_kind(client, world.headers, world.project_id, administrator, "label_list")
    add_acceptance_workflow(client, world.headers, world.project_id, administrator)
    decide_in_review(client, world.headers, source, choice="reject", comment="Fictional rejection.")
    extraction = ok(
        client.get(f"/api/knowledge-data/extractions/{thread}/{entry}", headers=world.headers)
    )
    decision_id = str(at(extraction, "decisions", 0, "decision_id"))
    reader, _ = member(world, "finn.reader@example.invalid", SystemGroup.READERS)
    decision_path = f"/id/curation-decisions/{decision_id}"

    # Asking for N-Quads falls back to JSON with no RDF formats; /provenance is 404.
    fallback = client.get(decision_path, headers={**reader, "Accept": "application/n-quads"})
    assert fallback.status_code == 200, fallback.text
    assert fallback.headers["content-type"].startswith("application/json")
    assert fallback.json()["kind"] == "curation_decision"
    assert fallback.json()["rdf_formats"] == []
    assert (
        client.get(
            f"{decision_path}/provenance", headers={**reader, "Accept": "application/n-quads"}
        ).status_code
        == 404
    )
