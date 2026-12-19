"""Spec (ontology-project-step): a "DMW process ontology" project in live's current state
(loaded on 1f40f1428, upgraded to 503443dc5 and updated by 178a31f7b with draft pins recorded),
upgraded to this release (47c503dda: relations layer, held PROV-O/P-Plan/SKOS, five class
renames with aliases, review-chain terms, 24 CQs), updates cleanly and repeatably through
`dmw-seed-processes --replace-seeded` (`just seed-dmw-process-ontology-update`).

Uses `upgraded_store` (MongoDB + real previous-release subprocesses + real candidate ASGI app).
Fictional people only."""

from __future__ import annotations

import dataclasses
import hashlib
import io
import logging
import sys
from collections import Counter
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
from tests.api.previous_release import PREVIOUS_RELEASE, upgraded_store
from tests.api.process_ontology_upgrade_support import (
    BINDINGS_ID,
    CHANGE_SET_ID_RE,
    LIBRARY_LOGGER,
    RECONCILED_WITHIN_SECONDS,
    bindings_pins,
    items_by_id,
    merge_with_acknowledgement,
    pin_moved,
    stage_live_state,
)
from tests.api.shipped_library import _change_sets
from tests.api.test_dmw_library import _latest, _log_in_headers, _open_offers, _wait_for
from tests.api.test_dmw_library_upgrade import _installed
from tests.content.versioning.test_change_set_routes import ADMINISTRATOR_EMAIL, PASSWORD
from tests.seeding.in_process import TestClientTransport

if TYPE_CHECKING:
    from fastapi.testclient import TestClient

    from dmw.seeding.http_wire import HttpTransport

LIVE_RELEASE: Final = "503443dc57cff13320896e3625b75d0bb0d469ae"
PINS_ID: Final = "01a25845-275d-7201-a033-e0003365f2f8"
PROCESS_DRAFT_ID: Final = "01a1812f-c444-7725-a8a7-438cab785b4b"
TERMS_DRAFT_ID: Final = "01a1812f-c444-7725-a8a7-438d52a62dd8"
PROV_O_ID: Final = "01a25f84-69e7-727a-b1ca-c7736ef0bca6"
P_PLAN_ID: Final = "01a25f84-69e8-7672-a95f-052c1a9e9af2"
SKOS_ID: Final = "01a25ff2-c0da-706d-89b2-10256606a3de"
DEV_SHAPES_ID: Final = "01a18133-0fa7-74d5-8adb-331871978a07"
QUALITY_SHAPES_ID: Final = "01a2587d-8971-795e-882e-e39ffd4e5c4c"
CQ_06_ID: Final = "01a18132-adb8-7616-8db8-d2c167d891cd"
CQ_23_ID: Final = "01a25fff-3b6a-722a-8f53-c5b0c8129dd5"
CQ_26_ID: Final = "01a26071-f80b-708d-ae51-69da8478e106"
CQ_27_ID: Final = "01a261aa-c426-73bd-9d7a-902fa303cad8"
INSTANCE_EXAMPLE_ID: Final = "01a18132-adbe-73c8-bcef-ac69a44bf1ff"
RUN_EXAMPLE_ID: Final = "01a18132-adbe-73c8-bcef-ac6afbe685b5"
ONTOLOGY_PROMPT_ID: Final = "01a26ba6-3f90-71fc-8d80-1509412c016c"
ONTOLOGY_STEP_ID: Final = "01a26ba6-3f90-71fc-8d80-150ab0d46cd8"
IMPROVE_ONTOLOGY_WORKFLOW_ID: Final = "01a26ba6-3f90-71fc-8d80-150b20b4ed7a"
EXPECTED_ADDED: Final = frozenset(
    {
        PROV_O_ID,
        P_PLAN_ID,
        SKOS_ID,
        CQ_26_ID,
        CQ_27_ID,
        ONTOLOGY_PROMPT_ID,
        ONTOLOGY_STEP_ID,
        IMPROVE_ONTOLOGY_WORKFLOW_ID,
    }
)
EXPECTED_MODIFIED: Final = frozenset(
    {
        PROCESS_DRAFT_ID,
        TERMS_DRAFT_ID,
        PINS_ID,
        DEV_SHAPES_ID,
        QUALITY_SHAPES_ID,
        CQ_06_ID,
        CQ_23_ID,
        INSTANCE_EXAMPLE_ID,
    }
)
CURATED_FILE_IRI: Final = f"{PROCESS_NAMESPACE}CuratedFile"
ACCEPTANCE_IRI: Final = f"{PROCESS_NAMESPACE}Acceptance"
RESULT_REFERENCE_IRI: Final = f"{PROCESS_NAMESPACE}ResultReference"
REMOVED_ARTIFACT_IRI: Final = f"{PROCESS_NAMESPACE}Artifact"
SEED_DIRECTORY: Final = Path(__file__).resolve().parents[2] / "seed" / "dmw-process-ontology"


def _run_cli(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    project_id: str,
) -> tuple[int, str, str]:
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


def _own_term_iris(client: TestClient, headers: dict[str, str], project_id: str) -> set[str]:
    """What the ontology browser's default 'All' view fetches (`OntologyVersionView.tsx:44`)."""
    response = client.get(
        f"/api/projects/{project_id}/content/ontology/terms",
        params=[("module", PROCESS_DRAFT_ID), ("module", TERMS_DRAFT_ID)],
        headers=headers,
    )
    assert response.status_code == 200, response.text
    return {str(term["iri"]) for term in response.json()["terms"]}


def _expect_conflict_stop(
    client: TestClient, headers: dict[str, str], code: int, out: str, err: str
) -> tuple[str, dict[str, object]]:
    assert code == 1, f"expected stop on conflicts:\nout={out!r}\nerr={err!r}"
    assert out == "", f"expected empty stdout on stop:\nout={out!r}\nerr={err!r}"
    match = CHANGE_SET_ID_RE.search(err)
    assert match is not None, err
    cs_id = match.group(1)
    review = client.get(f"/api/content/change-sets/{cs_id}/review", headers=headers)
    assert review.status_code == 200, review.text
    body: dict[str, object] = review.json()
    findings = body["open_findings"]
    conflict_check = body["conflict_check"]
    blocks = body["merge_blocks"]
    review_view = body["review"]
    assert isinstance(findings, dict)
    assert isinstance(conflict_check, dict)
    assert isinstance(blocks, dict)
    assert isinstance(review_view, dict)
    conflicts = [f for f in conflict_check["findings"] if f["level"] == "conflict"]
    conflict_kinds = Counter(str(f["kind"]) for f in conflicts)
    diff_items = review_view["items"]
    by_change = {
        change: frozenset(str(i["item_id"]) for i in diff_items if i["change"] == change)
        for change in ("added", "modified", "removed")
    }
    diagnostic = {
        "open_findings": findings,
        "conflict_kinds": dict(conflict_kinds),
        "merge_blocks": blocks,
        "added": sorted(by_change["added"]),
        "modified": sorted(by_change["modified"]),
        "removed": sorted(by_change["removed"]),
    }
    assert findings["failing_check_ids"] == [], diagnostic
    assert findings["not_runnable_check_ids"] == [], diagnostic
    assert findings["open_candidate_count"] == 0, diagnostic
    assert blocks["blocked"] is False, diagnostic
    assert blocks["inconsistency_check_ids"] == [], diagnostic
    shape_violations = blocks["shape_violations"]
    assert isinstance(shape_violations, dict)
    assert shape_violations["introduced"] == [], diagnostic
    assert (findings["conflict_finding_count"], dict(conflict_kinds)) == (
        14,
        {"term_used": 14},
    ), diagnostic
    assert (by_change["added"], by_change["modified"], by_change["removed"]) == (
        EXPECTED_ADDED,
        EXPECTED_MODIFIED,
        frozenset(),
    ), diagnostic
    assert err == (
        f"Seeding stopped: The seed's change set {cs_id} needs a curator's look before merging: "
        "failing checks none, not runnable none, 14 conflicts, 0 open duplicate candidates. "
        "Open it in Reviews.\n"
    ), diagnostic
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
    review_view = review_body["review"]
    assert isinstance(review_view, dict)
    scrap = client.post(
        f"/api/content/change-sets/{cs_id}/decisions",
        headers=headers,
        json={
            "kind": "scrap",
            "reviewed_head": str(review_view["head"]),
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
    assert items_by_id(client, headers, project_id) == before_items


def _verify_updated_project(
    client: TestClient,
    headers: dict[str, str],
    project_id: str,
    before_items: dict[str, str],
    expected_pins: dict[str, str],
) -> DmwApiClient:
    after_items = items_by_id(client, headers, project_id)
    assert len(after_items) == 40
    assert after_items[BINDINGS_ID] == before_items[BINDINGS_ID]
    assert after_items[RUN_EXAMPLE_ID] == before_items[RUN_EXAMPLE_ID]
    assert {PROV_O_ID, P_PLAN_ID, SKOS_ID}.issubset(after_items)
    assert bindings_pins(client, headers, project_id) == expected_pins
    own_iris = _own_term_iris(client, headers, project_id)
    assert {CURATED_FILE_IRI, ACCEPTANCE_IRI, RESULT_REFERENCE_IRI}.issubset(own_iris)
    assert REMOVED_ARTIFACT_IRI not in own_iris

    api = DmwApiClient(TestClientTransport(client))
    api.log_in(ADMINISTRATOR_EMAIL, PASSWORD)
    pins_content = read_item_file(api.item_file(after_items[PINS_ID])).content
    pins = UpstreamModules.model_validate(pins_content.content)  # type: ignore[union-attr]
    assert {pin.module for pin in pins.modules} == {
        PROCESS_DRAFT_ID,
        TERMS_DRAFT_ID,
        PROV_O_ID,
        P_PLAN_ID,
    }
    for pinned_id in (PROCESS_DRAFT_ID, TERMS_DRAFT_ID, PROV_O_ID, P_PLAN_ID):
        expected_sha = hashlib.sha256(api.item_file(after_items[pinned_id])).hexdigest()
        assert pins.pin_of(pinned_id).item_sha256 == expected_sha  # type: ignore[union-attr]

    checks = client.get(f"/api/projects/{project_id}/content/ontology/checks", headers=headers)
    assert checks.status_code == 200, checks.text
    body = checks.json()
    assert [r for r in body["results"] if r["status"] != "pass"] == []
    assert [r for r in body["process"]["results"] if r["status"] in OPEN_CHECK_STATUSES] == []
    assert sum(1 for r in body["results"] if r["kind"] == "competency_question") == 24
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
    assert "Items in items/: 0 added, 1 replaced, 39 already there" in out5
    assert "Draft pins: 1 drafts recorded" in out5
    updated_ref = items_by_id(client, headers, project_id)[PROCESS_DRAFT_ID]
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
    curator_ref = items_by_id(client, headers, project_id)[PROCESS_DRAFT_ID]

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
    assert items_by_id(client, headers, project_id)[PROCESS_DRAFT_ID] == curator_ref


@pytest.mark.mongo_integration
@pytest.mark.library_install
@pytest.mark.time_limit(3000)
# PROVISIONAL (orchestrator, 19 Dec 2026): a stopgap, not the fix. Exit: this mark goes when the
# test runs under 1000 s on the slowest host, after package proposal-cost (each change set's
# checks run over the whole version) and the staging-snapshot test package (two thirds of this
# test is staging through three old releases).
# Why above the gate's 1500 s: its passes took 1008 to 1490 s on khaleesi-wsl and 572
# to 915 s on Phuoc-Yu and sus-ai (api lanes, 14 to 18 Dec). It was ended at 1500 s and passed on
# rerun in 1263 s on khaleesi-wsl (dmw-gate-server-api-bf9e662e-4681d3b4, 15 Dec) and in 1297 s
# on Phuoc-Yu (-b918216b-ae76e9f8, 16 Dec); on 19 Dec two lanes that overlapped on khaleesi-wsl
# were ended in xdist and again in their reruns, which had reached the fifth of six loader runs
# (-efb5d248-7b22dd9e, -ebbeb40f-9de5ad27). About twice the longest pass. Profiled on khaleesi-wsl
# (19 Dec, 1719 s): 1130 s staging, most of the rest the change sets' checks (SHACL 281 s); no
# call waits without a bound.
def test_dmw_process_ontology_project_updates_repeatably_from_previous_release(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    assert PREVIOUS_RELEASE == LIVE_RELEASE
    with upgraded_store(tmp_path) as store:
        library, project_id = stage_live_state(tmp_path, store)

        with caplog.at_level(logging.INFO, logger=LIBRARY_LOGGER), store.candidate() as client:
            headers = _log_in_headers(client)
            assert _installed(client, headers) == library
            shipped = _latest(client, headers, library)
            _wait_for(
                partial(pin_moved, client, headers, project_id, {library: shipped}, caplog),
                within=RECONCILED_WITHIN_SECONDS,
                failure=f"Project did not pin {shipped}.",
            )
            assert _open_offers(client, headers, project_id) == []

            before_items = items_by_id(client, headers, project_id)
            assert len(before_items) == 32
            assert {PROV_O_ID, P_PLAN_ID, SKOS_ID}.isdisjoint(before_items)
            assert CURATED_FILE_IRI not in _own_term_iris(client, headers, project_id)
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
            merge_with_acknowledgement(client, headers, cs2_id, review2)

            code3, out3, err3 = _run_cli(client, monkeypatch, capsys, project_id)
            assert code3 == 0, f"expected completion:\nout={out3}\nerr={err3}"
            assert err3 == ""
            assert out3 == (
                f"Project {project_id!r} ({project_id}): found\n"
                "Curator of: nothing new\n"
                "Corpus: none in this seed\n"
                "Items in items/: 0 added, 0 replaced, 40 already there\n"
                "Merged change sets: none needed\n"
                f"Library pinned: DMW library at {shipped}\n"
                "Draft pins: 2 drafts recorded\n"
            )

            merged_after_run3 = _change_sets(client, headers, project_id, "merged")
            code4, out4, err4 = _run_cli(client, monkeypatch, capsys, project_id)
            assert code4 == 0, f"expected no-op:\nout={out4}\nerr={err4}"
            assert err4 == ""
            assert out4 == (
                f"Project {project_id!r} ({project_id}): found\n"
                "Curator of: nothing new\n"
                "Corpus: none in this seed\n"
                "Items in items/: 0 added, 0 replaced, 40 already there\n"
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
