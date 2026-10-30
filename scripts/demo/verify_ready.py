"""Spec: the owner's ready-to-present point is A, two accepted results, no release.

Read-only integration assertions against the fictional dedicated demo. Run after
demo-reset; these checks deliberately fail on the used B rehearsal state.
"""

import json
import subprocess
from contextlib import closing

import httpx2
from bootstrap import PUBLICATION
from prepare import DEMO, ROOT, api, request

A = "b5b325e810ce45c02a770bd26ef4c4d36f752cfa"
GUIDELINE = "01a15806-d722-75c5-a78e-28c778ca98ac@16ff594eb0f3f3e45e08df70ed56a585cd2a8721"


def main():
    ids = json.loads((DEMO / "ids.json").read_text())
    report = {}
    with closing(api()) as client:
        users = request(client, "GET", "/accounts/users")
        assert {(u["email"], u["state"]) for u in users} == {
            ("cora.curator@example.invalid", "active"),
            ("hanna.historian@example.invalid", "active"),
        }
        connectors = request(client, "GET", "/connectors")
        assert len(connectors) == 2 and all(
            c["state"] == "active" and c["status"]["online"] for c in connectors
        )
        assert len({c["device"]["key_fingerprint"] for c in connectors}) == 2
        report["connectors"] = [
            {"id": c["connector_id"], "fingerprint": c["device"]["key_fingerprint"]}
            for c in connectors
        ]
        connections = request(client, "GET", f"/sources/{ids['source']}/connections")
        assert len(connections) == 1
        connection = connections[0]
        assert connection["upstream"] == connection["imported"] == A
        assert connection["state"] == "up_to_date" and connection["requests"] == []
        report["connection"] = connection
        corpus = request(client, "GET", f"/corpora/{ids['corpus']}")
        corpus_ref = corpus["latest_version"]
        documents = request(
            client,
            "GET",
            f"/corpora/{corpus_ref.split('@')[0]}/versions/{corpus_ref.split('@')[1]}/documents?limit=1",
        )
        assert documents["total_document_count"] == 72070
        workspace = request(client, "GET", f"/projects/{ids['project']}/workspace")
        assert len(workspace["mounts"]) == 1
        assert workspace["mounts"][0]["source_id"] == ids["source"]
        datasets = request(client, "GET", f"/projects/{ids['project']}/datasets")
        assert datasets["items"] == [], "The clean start must have no dataset/release"
        items = request(client, "GET", f"/projects/{ids['project']}/content/items?limit=100")[
            "items"
        ]
        assert (
            next(i["reference"] for i in items if i["name"] == "Annotation guideline") == GUIDELINE
        )
        results = request(client, "GET", f"/projects/{ids['project']}/knowledge-data/extractions")[
            "items"
        ]
        accepted = [r for r in results if r["state"] == "accepted"]
        assert {r["source"] for r in accepted} == {ids["changed_result"], ids["unchanged_result"]}
        assert len(results) == 4, (
            "Only the two agent outputs and their human confirmations belong here"
        )
        for kind in ("changed", "unchanged"):
            thread = request(client, "GET", f"/threads/{ids[kind + '_thread']}")
            facts = thread["facts"]
            assert facts["state"] == "saved" and facts["detail"].get("open_turn") is None
            result = ids[kind + "_result"].split("#")
            view = request(client, "GET", f"/knowledge-data/extractions/{result[0]}/{result[1]}")
            text = json.dumps(view["facts"])
            assert "1451-02-27" not in text
            if kind == "changed":
                assert "1451-02-26" in text
            report[kind] = {
                "result": ids[kind + "_result"],
                "assertion_digest": view["assertion_digest"],
            }
    assert (
        subprocess.check_output(
            ["git", "-C", str(DEMO / "RG_data"), "rev-parse", "main"], text=True
        ).strip()
        == A
    )
    manifest = json.loads((ROOT / ".local/researchspace/manifest.json").read_text())
    assert manifest["publication"] == PUBLICATION
    assert manifest["separately_supplied_shapes_graphs"] == ["urn:dmw:m39:FIXTURE:shapes"]
    query = "SELECT DISTINCT ?g WHERE { GRAPH ?g { ?s ?p ?o } }"
    response = httpx2.get(
        "http://127.0.0.1:10216",
        params={"query": query},
        headers={"Accept": "application/sparql-results+json"},
        timeout=60,
    )
    response.raise_for_status()
    graphs = [row["g"]["value"] for row in response.json()["results"]["bindings"]]
    assert PUBLICATION in graphs
    assert not any(
        "/extractions/" in graph or "/datasets/" in graph or "reset-probe" in graph
        for graph in graphs
    )
    report["qlever_graphs"] = graphs
    (DEMO.parent / "ready-verification.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8"
    )
    print(
        "PASS: A baseline, current guideline, accepted results, saved Threads, "
        "no release, bootstrap-only ResearchSpace."
    )


if __name__ == "__main__":
    main()
