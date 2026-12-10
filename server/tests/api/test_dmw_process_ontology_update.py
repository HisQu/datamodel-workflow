"""Spec (ontology-project-step): a "DMW process ontology" project loaded on the previous
release (`1f40f1428`), upgraded to this release (which moves its DMW library pin), can be
brought to this release's seed repeatably through `dmw-seed-processes --replace-seeded`
(`just seed-dmw-process-ontology-update`):

1. Run 1 proposes one ordinary change set ("Seed dmw-process-ontology: items") with the
   release's changed modules, shapes, questions, test data and publication target plus its
   new competency questions, without touching bindings or unchanged items; it stops for a
   curator to review the term-usage conflicts rather than auto-merging.
2. Scrapping that open change set by its exact ID discards it cleanly and leaves the project
   unchanged.
3. Re-running proposes it again; a curator reviews and merges it with conflict acknowledgement;
   re-running the same command refreshes the drafts' `item_sha256` pins (`pin_drafts`), and a
   further run changes nothing.
4. Afterwards every ontology module, shapes graph, competency question (22) and test-data item
   is the release's, all model and process checks pass, the ontology browser's own-modules view
   shows the new classes (`dmwp:ToolImplementation`), bindings kept its library pin, and the
   history records ordinary reviewed change sets.
5. Repeatability & safety: a simulated next release of `dmw-process.ttl` updates cleanly through
   the same command, while a curator's manual edit stops the loader before any write.

Uses `upgraded_store` (MongoDB + real previous-release subprocess + real candidate ASGI app).
Fictional people only."""

from __future__ import annotations

import dataclasses
import hashlib
import io
import json
import logging
import re
import sys
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.graph.vocabulary import PROCESS_NAMESPACE
from dmw.content.public.project import read_item_file
from dmw.content.public.reviews import UpstreamModules
from dmw.kernel.checks import OPEN_CHECK_STATUSES
from dmw.kernel.released_ontologies import ReleasedOntology, released_ontology
from dmw.seeding import command as seeding_command
from dmw.seeding.api_client import DmwApiClient
from tests.api.previous_release import upgraded_store
from tests.api.shipped_library import _change_sets
from tests.api.test_dmw_library import _latest, _log_in_headers, _open_offers, _wait_for
from tests.api.test_dmw_library_upgrade import _administrator_with_project, _installed
from tests.content.versioning.test_change_set_routes import ADMINISTRATOR_EMAIL, PASSWORD
from tests.seeding.in_process import TestClientTransport

if TYPE_CHECKING:
    from fastapi.testclient import TestClient

    from dmw.seeding.http_wire import HttpTransport

PROCESS_ONTOLOGY_PROJECT: Final = "DMW process ontology"
BINDINGS_ID: Final = "01a18133-0fa7-74d5-8adb-33191a40d0a9"
PINS_ID: Final = "01a25845-275d-7201-a033-e0003365f2f8"
PROCESS_DRAFT_ID: Final = "01a1812f-c444-7725-a8a7-438cab785b4b"
TERMS_DRAFT_ID: Final = "01a1812f-c444-7725-a8a7-438d52a62dd8"
DEV_SHAPES_ID: Final = "01a18133-0fa7-74d5-8adb-331871978a07"
RUN_EXAMPLE_ID: Final = "01a18132-adbe-73c8-bcef-ac6afbe685b5"
NEW_CLASS_IRI: Final = f"{PROCESS_NAMESPACE}ToolImplementation"
SEED_DIRECTORY: Final = Path(__file__).resolve().parents[2] / "seed" / "dmw-process-ontology"
_LIBRARY_LOGGER: Final = "dmw.api.dmw_library"
_RECONCILED_WITHIN_SECONDS: Final = 300.0
_CHANGE_SET_ID_RE: Final = re.compile(
    r"The seed's change set ([0-9a-f-]{36}) needs a curator's look"
)


def _run_cli(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    project_id: str,
) -> tuple[int, str, str]:
    """Run `dmw-seed-processes --project-id ... --replace-seeded --password-stdin` through
    the real CLI entry point."""

    def _transport(_origin: str, _timeout: float) -> HttpTransport:
        return TestClientTransport(client)

    monkeypatch.setattr(seeding_command, "UrllibTransport", _transport)
    monkeypatch.setattr(sys, "stdin", io.StringIO(f"{PASSWORD}\n"))
    code = seeding_command.main(
        [
            "--project-id",
            project_id,
            "--email",
            ADMINISTRATOR_EMAIL,
            "--server",
            "http://127.0.0.1:8000",
            "--seed-directory",
            str(SEED_DIRECTORY),
            "--replace-seeded",
            "--password-stdin",
        ]
    )
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def _project_named(client: object, headers: dict[str, str], name: str) -> str:
    listed = client.get("/api/projects", headers=headers)  # type: ignore[attr-defined]
    assert listed.status_code == 200, listed.text
    (project_id,) = [str(p["id"]) for p in listed.json() if p["name"] == name]
    return project_id


def _bindings_pins(
    client: TestClient, headers: dict[str, str], project_id: str
) -> dict[str, str] | None:
    found = client.get(
        f"/api/projects/{project_id}/content/items/by-id/{BINDINGS_ID}", headers=headers
    )
    if found.status_code != 200:
        return None
    reference = str(found.json()["reference"])
    file_response = client.get(f"/api/content/items/{reference}/file", headers=headers)
    assert file_response.status_code == 200, file_response.text
    libraries = json.loads(file_response.content)["content"]["libraries"]
    return {str(k): str(v) for k, v in libraries.items()}


def _own_term_iris(client: TestClient, headers: dict[str, str], project_id: str) -> set[str]:
    """What the ontology browser's default 'All' view fetches (`OntologyVersionView.tsx:44`)."""
    response = client.get(
        f"/api/projects/{project_id}/content/ontology/terms",
        params=[("module", PROCESS_DRAFT_ID), ("module", TERMS_DRAFT_ID)],
        headers=headers,
    )
    assert response.status_code == 200, response.text
    return {str(term["iri"]) for term in response.json()["terms"]}


def _items_by_id(client: TestClient, headers: dict[str, str], project_id: str) -> dict[str, str]:
    content = client.get(f"/api/projects/{project_id}/content", headers=headers)
    assert content.status_code == 200, content.text
    commit = str(content.json()["latest_version"]).split("@")[1]
    listing = client.get(
        f"/api/projects/{project_id}/content/items",
        params={"version": commit, "limit": "100"},
        headers=headers,
    )
    assert listing.status_code == 200, listing.text
    return {str(item["item_id"]): str(item["reference"]) for item in listing.json()["items"]}


def _pin_moved(
    client: TestClient,
    headers: dict[str, str],
    project_id: str,
    expected: dict[str, str],
    caplog: pytest.LogCaptureFixture,
) -> bool | None:
    if _bindings_pins(client, headers, project_id) == expected:
        return True
    for record in list(caplog.records):
        if record.name == _LIBRARY_LOGGER and record.levelno >= logging.ERROR:
            pytest.fail(f"DMW library upgrade failed: {record.getMessage()}")
    return None


def _expect_conflict_stop(
    client: TestClient, headers: dict[str, str], code: int, out: str, err: str
) -> tuple[str, dict[str, object]]:
    assert code == 1, f"expected stop on conflicts:\nout={out}\nerr={err}"
    match = _CHANGE_SET_ID_RE.search(err)
    assert match is not None, err
    cs_id = match.group(1)
    review = client.get(f"/api/content/change-sets/{cs_id}/review", headers=headers)
    assert review.status_code == 200, review.text
    body: dict[str, object] = review.json()
    findings = body["open_findings"]
    assert isinstance(findings, dict)
    assert findings["failing_check_ids"] == []
    assert findings["not_runnable_check_ids"] == []
    assert findings["open_candidate_count"] == 0
    assert findings["conflict_finding_count"] > 0
    conflict_check = body["conflict_check"]
    assert isinstance(conflict_check, dict)
    conflicts = [f for f in conflict_check["findings"] if f["level"] == "conflict"]
    assert all(f["kind"] == "term_used" for f in conflicts)
    blocks = body["merge_blocks"]
    assert isinstance(blocks, dict)
    assert blocks["blocked"] is False
    assert blocks["inconsistency_check_ids"] == []
    shape_violations = blocks["shape_violations"]
    assert isinstance(shape_violations, dict)
    assert shape_violations["introduced"] == []
    assert findings["conflict_finding_count"] == 23
    assert err == (
        f"Seeding stopped: The seed's change set {cs_id} needs a curator's look before merging: "
        "failing checks none, not runnable none, 23 conflicts, 0 open duplicate candidates. "
        "Open it in Reviews.\n"
    )
    return cs_id, body


def _verify_scrap(
    client: TestClient,
    headers: dict[str, str],
    project_id: str,
    *,
    cs_id: str,
    review_body: dict[str, object],
    before_version: str,
    before_items: dict[str, str],
) -> None:
    head = str(review_body["review"]["head"])  # type: ignore[index]
    scrap = client.post(
        f"/api/content/change-sets/{cs_id}/decisions",
        headers=headers,
        json={
            "kind": "scrap",
            "reviewed_head": head,
            "comment": "Proof of scrapping a stopped seed change set by exact ID.",
        },
    )
    assert scrap.status_code == 200, scrap.text
    assert scrap.json()["review"]["change_set"]["state"] == "scrapped"
    assert _change_sets(client, headers, project_id, "open") == []
    latest = client.get(f"/api/projects/{project_id}/content", headers=headers).json()[
        "latest_version"
    ]
    assert latest == before_version
    assert _items_by_id(client, headers, project_id) == before_items


def _merge_with_acknowledgement(
    client: TestClient, headers: dict[str, str], cs_id: str, review_body: dict[str, object]
) -> None:
    review = review_body["review"]
    conflict_check = review_body["conflict_check"]
    assert isinstance(review, dict)
    assert isinstance(conflict_check, dict)
    merged = client.post(
        f"/api/content/change-sets/{cs_id}/merge",
        headers=headers,
        json={
            "reviewed_head": review["head"],
            "reason": "Curator reviewed and accepted release ontology update.",
            "acknowledgement": {
                "check_run_id": review["checks"]["check_run_id"],
                "conflict_check_id": conflict_check["conflict_check_id"],
                "note": "Expected term_used conflicts from release ontology changes.",
            },
        },
    )
    assert merged.status_code == 200, merged.text
    assert merged.json()["review"]["change_set"]["state"] == "merged"


def _verify_updated_project(
    client: TestClient,
    headers: dict[str, str],
    project_id: str,
    before_items: dict[str, str],
    expected_pins: dict[str, str],
) -> DmwApiClient:
    after_items = _items_by_id(client, headers, project_id)
    assert len(after_items) == 32
    assert after_items[BINDINGS_ID] == before_items[BINDINGS_ID]
    assert after_items[DEV_SHAPES_ID] == before_items[DEV_SHAPES_ID]
    assert after_items[RUN_EXAMPLE_ID] == before_items[RUN_EXAMPLE_ID]
    assert _bindings_pins(client, headers, project_id) == expected_pins
    assert NEW_CLASS_IRI in _own_term_iris(client, headers, project_id)

    api = DmwApiClient(TestClientTransport(client))
    api.log_in(ADMINISTRATOR_EMAIL, PASSWORD)
    pins_content = read_item_file(api.item_file(after_items[PINS_ID])).content
    pins = UpstreamModules.model_validate(pins_content.content)  # type: ignore[union-attr]
    for draft_id in (PROCESS_DRAFT_ID, TERMS_DRAFT_ID):
        expected_sha = hashlib.sha256(api.item_file(after_items[draft_id])).hexdigest()
        assert pins.pin_of(draft_id).item_sha256 == expected_sha  # type: ignore[union-attr]

    checks = client.get(f"/api/projects/{project_id}/content/ontology/checks", headers=headers)
    assert checks.status_code == 200, checks.text
    body = checks.json()
    assert [r for r in body["results"] if r["status"] != "pass"] == []
    assert [r for r in body["process"]["results"] if r["status"] in OPEN_CHECK_STATUSES] == []
    assert sum(1 for r in body["results"] if r["kind"] == "competency_question") == 22
    return api


def _verify_repeatability_and_local_edit_refusal(
    client: TestClient,
    headers: dict[str, str],
    api: DmwApiClient,
    *,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    project_id: str,
) -> None:
    base_process = released_ontology("dmw-process")
    next_turtle = (
        base_process.turtle + b'\ndmwp:Workflow skos:altLabel "next release workflow"@en , '
        b'"Folgeversion-Workflow"@de .\n'
    )

    def _next_release(name: str) -> ReleasedOntology:
        return (
            dataclasses.replace(base_process, turtle=next_turtle)
            if name == "dmw-process"
            else released_ontology(name)
        )

    monkeypatch.setattr("dmw.seeding.process_seed.released_ontology", _next_release)
    code5, out5, err5 = _run_cli(client, monkeypatch, capsys, project_id)
    assert code5 == 0, f"next release update failed:\nout={out5}\nerr={err5}"
    assert "Items in items/: 0 added, 1 replaced, 31 already there" in out5
    assert "Draft pins: 1 drafts recorded" in out5
    updated_ref = _items_by_id(client, headers, project_id)[PROCESS_DRAFT_ID]
    assert b"next release workflow" in api.item_file(updated_ref)

    curated_bytes = (
        api.item_file(updated_ref) + b"\n<https://w3id.org/hisqu/dmw/process#Workflow> "
        b"<http://www.w3.org/2004/02/skos/core#altLabel> "
        b'"curator note"@en , "Kuratorhinweis"@de .\n'
    )
    curated_item = read_item_file(curated_bytes)
    curated_cs = api.propose_change_set(
        project_id,
        "Curator local tweak",
        [
            {
                "operation": "replace",
                "item_id": PROCESS_DRAFT_ID,
                "content": curated_item.content.model_dump(mode="json", by_alias=True),
                "based_on": updated_ref.split("@")[1],
            }
        ],
    )
    curated_review = api.review(curated_cs.change_set.change_set_id)
    api.merge(curated_cs.change_set.change_set_id, curated_review.review.head, "Fictional edit.")
    curator_ref = _items_by_id(client, headers, project_id)[PROCESS_DRAFT_ID]

    third_turtle = (
        base_process.turtle
        + b'\ndmwp:Workflow skos:altLabel "third release workflow"@en , "Dritte Version"@de .\n'
    )

    def _third_release(name: str) -> ReleasedOntology:
        return (
            dataclasses.replace(base_process, turtle=third_turtle)
            if name == "dmw-process"
            else released_ontology(name)
        )

    monkeypatch.setattr("dmw.seeding.process_seed.released_ontology", _third_release)
    code6, _out6, err6 = _run_cli(client, monkeypatch, capsys, project_id)
    assert code6 == 1
    assert (
        f"edited outside a seed load; nothing was loaded: dmw-process is at {curator_ref}" in err6
    )
    assert _change_sets(client, headers, project_id, "open") == []
    assert _items_by_id(client, headers, project_id)[PROCESS_DRAFT_ID] == curator_ref


@pytest.mark.mongo_integration
@pytest.mark.library_install
def test_dmw_process_ontology_project_updates_repeatably_from_previous_release(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    with upgraded_store(tmp_path) as store:
        with store.previous() as previous_client:
            administrator, _ = _administrator_with_project(previous_client)
            library = _installed(previous_client, administrator)
            store.load_previous_seed(
                "dmw-process-ontology",
                project=PROCESS_ONTOLOGY_PROJECT,
                email=ADMINISTRATOR_EMAIL,
                password=PASSWORD,
            )
            project_id = _project_named(previous_client, administrator, PROCESS_ONTOLOGY_PROJECT)

        with caplog.at_level(logging.INFO, logger=_LIBRARY_LOGGER), store.candidate() as client:
            headers = _log_in_headers(client)
            assert _installed(client, headers) == library
            shipped = _latest(client, headers, library)
            _wait_for(
                partial(_pin_moved, client, headers, project_id, {library: shipped}, caplog),
                within=_RECONCILED_WITHIN_SECONDS,
                failure=f"Project did not pin {shipped}.",
            )
            assert _open_offers(client, headers, project_id) == []

            before_items = _items_by_id(client, headers, project_id)
            assert len(before_items) == 21
            assert NEW_CLASS_IRI not in _own_term_iris(client, headers, project_id)
            before_version = str(
                client.get(f"/api/projects/{project_id}/content", headers=headers).json()[
                    "latest_version"
                ]
            )

            cs1_id, review1 = _expect_conflict_stop(
                client, headers, *_run_cli(client, monkeypatch, capsys, project_id)
            )
            _verify_scrap(
                client,
                headers,
                project_id,
                cs_id=cs1_id,
                review_body=review1,
                before_version=before_version,
                before_items=before_items,
            )

            cs2_id, review2 = _expect_conflict_stop(
                client, headers, *_run_cli(client, monkeypatch, capsys, project_id)
            )
            assert cs2_id != cs1_id
            _merge_with_acknowledgement(client, headers, cs2_id, review2)

            code3, out3, err3 = _run_cli(client, monkeypatch, capsys, project_id)
            assert code3 == 0, f"expected clean completion:\nout={out3}\nerr={err3}"
            assert err3 == ""
            assert out3 == (
                f"Project {project_id!r} ({project_id}): found\n"
                "Curator of: nothing new\n"
                "Corpus: none in this seed\n"
                "Items in items/: 0 added, 0 replaced, 32 already there\n"
                "Merged change sets: none needed\n"
                f"Library pinned: DMW library at {shipped}\n"
                "Draft pins: 2 drafts recorded\n"
            )

            merged_after_run3 = _change_sets(client, headers, project_id, "merged")
            code4, out4, err4 = _run_cli(client, monkeypatch, capsys, project_id)
            assert code4 == 0, f"expected idempotent no-op:\nout={out4}\nerr={err4}"
            assert err4 == ""
            assert out4 == (
                f"Project {project_id!r} ({project_id}): found\n"
                "Curator of: nothing new\n"
                "Corpus: none in this seed\n"
                "Items in items/: 0 added, 0 replaced, 32 already there\n"
                "Merged change sets: none needed\n"
                f"Library pinned: DMW library at {shipped}\n"
                "Draft pins: 0 drafts recorded\n"
            )
            assert _change_sets(client, headers, project_id, "merged") == merged_after_run3
            assert _change_sets(client, headers, project_id, "open") == []

            api = _verify_updated_project(
                client, headers, project_id, before_items, {library: shipped}
            )
            _verify_repeatability_and_local_edit_refusal(
                client,
                headers,
                api,
                monkeypatch=monkeypatch,
                capsys=capsys,
                project_id=project_id,
            )
