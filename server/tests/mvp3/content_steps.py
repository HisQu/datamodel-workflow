"""MVP3 build-plan round-trip steps 1-6, using one shared live state.

M3-11 has one shared project workspace, one mount per source and policy per mount.
Two mirrors of the same upstream demonstrate automatic versus on-demand movement,
departing from the plan's per-connector wording. Moving only between turns belongs
to connector logic, tested in connector/test/workspaces/hostedWorkspace.test.ts.
Both PCs belong to the administrator: Q-124 makes the person who connects a source
host its update Threads, and connecting requires curator management. The same owner
hosts extraction Threads. Cora curates; Hanna contributes through ResearchSpace.
"""

from __future__ import annotations

import hashlib
from typing import TYPE_CHECKING

from tests.api.threads_setup import SEGMENTATION
from tests.data.knowledge.test_real_exchange import query
from tests.mvp3.fake_connector import FakeConnector
from tests.mvp3.live_stack import LIVE_ENV, Release, Result
from tests.mvp3.upstream import (
    bind_library,
    create_upstream,
    documents_at,
    extract,
    extraction_path,
    read_result,
)
from tests.source_control.live_git import commit_file, fetch_upstream, git
from tests.support import at, each
from tests.threads.tool_run_support import input_value

if TYPE_CHECKING:
    from pydantic import JsonValue

    from tests.mvp3.live_stack import RoundTrip

__all__ = ["accept_result", "extraction_path", "publish_version", "read_result"]


def _mirror(state: RoundTrip, name: str) -> str:
    assert state.upstream is not None
    source = state.post(f"/api/projects/{state.project_id}/sources", {"name": name}, status=201)
    source_id = str(source["repository_id"])
    configured = state.client.put(
        f"/api/sources/{source_id}/mirror",
        json={
            "remote": str(state.upstream.directory),
            "branches": ["main"],
            "interval_seconds": None,
        },
        headers=state.administrator_headers,
    )
    assert configured.status_code == 204, configured.text
    fetched = fetch_upstream(state.client, state.administrator_headers, state.project_id, source_id)
    assert fetched["failure"] is None
    events = state.client.get(
        f"/api/repositories/{source_id}/ref-events", headers=state.administrator_headers
    )
    assert events.status_code == 200, events.text
    main = [e["new"] for e in events.json() if e["ref"] == "refs/heads/main"]
    assert main == [state.upstream.commit_a]
    return source_id


def _converted(state: RoundTrip, commit: str) -> dict[str, JsonValue]:
    """Wait for the real two-second source-update sweep; never start its Workflow manually."""
    connector = state.connectors[0]
    start = connector.wait_for("turn.start", lambda p: at(p, "step_key") == "convert")
    assert str(at(input_value(start, "source"), "source")) == f"{state.source_id}@{commit}"
    connector.convert(start, commit)
    entries = state.wait_until(
        lambda: state.get(f"/api/threads/{start['thread_id']}/entries"),
        lambda body: any(
            at(e, "payload", "kind") == "step_output"
            and at(e, "payload", "output", "output_kind") == "change_set"
            for e in each(body, "entries")
        ),
        "converter corpus proposal",
    )
    outputs = [
        at(e, "payload", "output")
        for e in each(entries, "entries")
        if at(e, "payload", "kind") == "step_output"
        and at(e, "payload", "output", "output_kind") == "change_set"
    ]
    assert len(outputs) == 1, outputs
    return state.get(f"/api/content/corpus-change-sets/{at(outputs[0], 'change_set_id')}")


def _merge(state: RoundTrip, view: dict[str, JsonValue], *, acknowledge: bool = False) -> str:
    body: dict[str, JsonValue] = {
        "reviewed_head": view["head"],
        "reason": "Reviewed fictional source.",
    }
    if acknowledge:
        body["impact_acknowledgement"] = {"note": "Changed evidence will be re-extracted."}
    state.post(
        f"/api/content/corpus-change-sets/{at(view, 'change_set', 'change_set_id')}/merge",
        body,
        headers=state.curator_headers,
    )
    return str(state.get(f"/api/corpora/{state.corpus_id}")["latest_version"])


def step_1_mirror_and_import(state: RoundTrip) -> None:
    """A hosted A starts the pinned library converter and records A as HTTP provenance."""
    bind_library(state)
    state.upstream = create_upstream(state.directory / "upstream")
    state.source_id = _mirror(state, "Fabelbach automatic source")
    state.corpus_id = str(
        state.post(
            f"/api/projects/{state.project_id}/corpora",
            {
                "name": "Fabelbach register",
                "segmentation": SEGMENTATION,
            },
            status=201,
        )["corpus_id"]
    )
    state.connectors.append(FakeConnector(state, "Administrator PC 1"))
    state.post(
        f"/api/sources/{state.source_id}/connections",
        {
            "corpus_id": state.corpus_id,
            "branch": "main",
            "policy": "automatic",
            "workflow": state.library_references["update_source"],
        },
        status=201,
    )
    view = _converted(state, state.upstream.commit_a)
    assert at(view, "provenance", "source_version") == {
        "source_id": state.source_id,
        "old": None,
        "new": state.upstream.commit_a,
    }
    state.corpus_versions["c1"] = _merge(state, view)
    state.documents["c1"] = documents_at(state, state.corpus_versions["c1"])
    assert set(state.documents["c1"]) == {"1", "2"}


def step_2_two_pcs(state: RoundTrip) -> None:
    """Both administrator PCs receive real workspace tokens and the same note and source A."""
    assert state.upstream is not None
    state.on_demand_source_id = _mirror(state, "Fabelbach on-demand source")
    # The workspace came with the project (content.md D-18).
    workspace = state.client.get(
        f"/api/projects/{state.project_id}/workspace", headers=state.administrator_headers
    )
    assert workspace.status_code == 200, workspace.text
    state.workspace_id = str(at(workspace.json(), "repository", "repository_id"))
    for name, source, policy in (
        ("automatic", state.source_id, "automatic"),
        ("on-demand", state.on_demand_source_id, "on_demand"),
    ):
        state.post(
            f"/api/workspaces/{state.workspace_id}/mounts",
            {
                "source_id": source,
                "name": name,
                "policy": policy,
                "selection": ["rg_json/rg1.json"],
            },
            headers=state.administrator_headers,
            status=201,
        )
    first = state.connectors[0].wait_for("workspace.changed", lambda p: len(each(p, "mounts")) == 2)
    token = str(first["git_token"])
    remote = (
        state.origin.replace("http://", f"http://connector:{token}@")
        + f"/git/{state.workspace_id}.git"
    )
    pc1 = state.directory / "pc1"
    cloned = git("clone", remote, str(pc1), cwd=state.directory)
    assert cloned.returncode == 0, cloned.output
    commit_file(pc1, "notes.md", b"Fictional Fabelbach reading note.\n")
    saved = git("push", remote, f"HEAD:refs/heads/{first['user_branch']}", cwd=pc1)
    assert saved.returncode == 0, saved.output
    state.connectors.append(FakeConnector(state, "Administrator PC 2"))
    second = state.connectors[1].wait_for(
        "workspace.changed", lambda p: p["workspace_id"] == state.workspace_id
    )
    remote2 = state.origin.replace("http://", f"http://connector:{second['git_token']}@")
    pc2 = state.directory / "pc2"
    cloned = git(
        "clone",
        "--branch",
        str(second["user_branch"]),
        remote2 + f"/git/{state.workspace_id}.git",
        str(pc2),
        cwd=state.directory,
    )
    assert cloned.returncode == 0, cloned.output
    assert (pc2 / "notes.md").read_bytes() == b"Fictional Fabelbach reading note.\n"
    for mount in each(second, "mounts"):
        assert at(mount, "pinned") == state.upstream.commit_a
        fetched = git(
            "fetch",
            "--depth=1",
            remote2 + f"/git/{at(mount, 'source_id')}.git",
            str(at(mount, "pinned")),
            cwd=pc2,
        )
        assert fetched.returncode == 0, fetched.output
        held = git("show", f"{at(mount, 'pinned')}:rg_json/rg1.json", cwd=pc2)
        assert held.returncode == 0, held.output
        assert "5 March 1431" in held.output
        assert "7 March 1431" not in held.output


def accept_result(state: RoundTrip, result: Result) -> None:
    path, _, query_string = extraction_path(result.key).partition("?")
    state.post(
        path + "/decisions?" + query_string,
        {"kind": "accept", "comment": "Curated fictional evidence."},
        headers=state.curator_headers,
    )


def publish_version(state: RoundTrip, number: int, members: list[Result]) -> None:
    """Release `members` from the Ontology page's route (K-12); the first creates the dataset."""
    released = state.post(
        f"/api/projects/{state.project_id}/releases",
        {
            "metadata": {
                "title": "Fabelbach register people and petitions",
                "description": "Invented acceptance data.",
                "licence": "CC0-1.0",
                "keywords": ["fictional", "Fabelbach"],
            },
            "members": [r.key for r in members],
            "expected_latest_version": number - 1,
        },
        status=201,
        headers=state.curator_headers,
    )
    state.dataset_id = str(released["dataset_id"])
    versions = f"/api/datasets/{state.dataset_id}/versions"
    version = released["version"]
    assert isinstance(version, dict)
    package = state.client.get(f"{versions}/{number}/package", headers=state.curator_headers)
    assert package.status_code == 200, package.text
    digest = str(version["package_digest"])
    assert digest == "sha256:" + hashlib.sha256(package.content).hexdigest()
    state.releases[number] = Release(str(version["iri"]), digest, package.content)
    exported = state.post(
        f"{versions}/{number}/exports",
        {"target_id": "researchspace-qlever"},
        status=201,
        headers=state.curator_headers,
    )
    assert exported["state"] == "succeeded", exported
    # Read the real QLever, writing only through DMW's exporter.
    graphs = query(
        "qlever",
        LIVE_ENV["DMW_TEST_QLEVER_URL"],
        "SELECT DISTINCT ?g WHERE { GRAPH ?g { ?s ?p ?o } }",
    )
    held = {row["g"]["value"] for row in graphs}
    package_graphs = {
        line.rsplit(" ", 2)[1].strip("<>") for line in package.text.splitlines() if line.strip()
    }
    assert package_graphs <= held

    def item_graph(reference: str) -> str:
        item, commit = reference.split("@")
        return f"http://127.0.0.1:8000/id/items/{item}/versions/{commit}"

    assert item_graph(state.ontology_reference) in package_graphs
    corpus = "c1" if number == 1 else "c2"
    assert {item_graph(state.documents[corpus][key]) for key in ("1", "2")} <= package_graphs
    assert str(version["iri"]) in package_graphs


def step_3_extract_and_release(state: RoundTrip) -> None:
    """Three reviewed results freeze in release 1 with model, source and release graphs."""
    for label, key in (("a", "1"), ("b", "1"), ("c", "2")):
        result = extract(state, label, state.corpus_versions["c1"], state.documents["c1"][key])
        state.results[label] = result
        accept_result(state, result)
    publish_version(state, 1, [state.results[k] for k in ("a", "b", "c")])


def step_4_move_upstream(state: RoundTrip) -> None:
    """Exactly one A→B event; both PCs hear automatic movement, on-demand stays at A."""
    assert state.upstream is not None
    state.commit_b = state.upstream.advance()
    for source in (state.source_id, state.on_demand_source_id):
        fetched = fetch_upstream(
            state.client, state.administrator_headers, state.project_id, source
        )
        assert fetched["failure"] is None
    response = state.client.get(
        f"/api/repositories/{state.source_id}/ref-events", headers=state.administrator_headers
    )
    assert response.status_code == 200, response.text
    movements = [
        e
        for e in response.json()
        if e["ref"] == "refs/heads/main"
        and e["old"] == state.upstream.commit_a
        and e["new"] == state.commit_b
    ]
    assert len(movements) == 1, response.text
    notifier = state.resources.workspace_notifier
    assert notifier is not None
    # There is no HTTP route for the background notifier sweep.
    state.run_on_server(notifier.sweep_once)
    for connector in state.connectors:
        move = connector.wait_for(
            "workspace.source_moved",
            lambda p: p["source_id"] == state.source_id and p["new"] == state.commit_b,
        )
        assert (move["old"], move["policy"]) == (state.upstream.commit_a, "automatic")
    workspace = state.get(f"/api/projects/{state.project_id}/workspace")
    mounts = {str(at(m, "source_id")): m for m in each(workspace, "mounts")}
    assert at(mounts[state.source_id], "pinned") == state.commit_b
    assert at(mounts[state.on_demand_source_id], "pinned") == state.upstream.commit_a
    assert at(mounts[state.on_demand_source_id], "update_available") is True


def step_5_automatic_update(state: RoundTrip) -> None:
    """B automatically proposes entry 3 and exactly one changed segment of entry 1."""
    view = _converted(state, state.commit_b)
    state.update_change_set = view
    assert at(view, "provenance", "source_version") == {
        "source_id": state.source_id,
        "old": state.upstream.commit_a if state.upstream else None,
        "new": state.commit_b,
    }
    changes = {str(at(d, "key")): d for d in each(view, "documents")}
    assert set(changes) == {"1", "3"}
    assert at(changes["3"], "change") == "added"
    assert at(changes["1"], "change") == "modified"
    root = (
        f"/api/content/corpus-change-sets/{at(view, 'change_set', 'change_set_id')}"
        f"/documents/{at(changes['1'], 'item_id')}"
    )
    segments = state.get(root + f"/segments?reviewed_head={view['head']}")
    modified = [s for s in each(segments, "segments") if at(s, "change") != "unchanged"]
    assert [at(s, "path") for s in modified] == ["subentry.1"]
    diff = state.get(root + f"/text-diff?reviewed_head={view['head']}&path=subentry.1")
    assert (diff["removed"], diff["added"]) == ("5", "7")
    proposed = state.client.get(
        f"/api/projects/{state.project_id}/corpus-change-sets?state=open",
        headers=state.administrator_headers,
    )
    assert proposed.status_code == 200, proposed.text
    assert len(proposed.json()) == 1, proposed.text


def step_6_impact_and_release(state: RoundTrip) -> None:
    """Changed evidence is re-run; unchanged evidence carries the same entities to v2."""
    view = state.update_change_set
    root = f"/api/content/corpus-change-sets/{at(view, 'change_set', 'change_set_id')}"
    report = state.get(root + "/impact")
    by_result = {
        label: [
            f
            for f in each(report, "findings")
            if str(at(f, "identifier")).startswith(result.key + "~")
        ]
        for label, result in state.results.items()
    }
    assert by_result["a"]
    assert all(at(f, "impact") == "changed" for f in by_result["a"])
    assert by_result["b"]
    assert all(at(f, "impact") == "unchanged" for f in by_result["b"])
    assert by_result["c"] == []
    state.corpus_versions["c2"] = _merge(state, view, acknowledge=True)
    state.documents["c2"] = documents_at(state, state.corpus_versions["c2"])
    assert state.documents["c1"]["2"] == state.documents["c2"]["2"]
    carried = state.client.post(root + "/impact/carry-forward", headers=state.curator_headers)
    assert carried.status_code == 200, carried.text
    recorded = state.client.post(
        root + "/impact/decisions",
        json={
            "decisions": [
                {
                    "identifier": str(at(f, "identifier")),
                    "decision": "re_run",
                    "note": "Re-extract the changed date.",
                }
                for f in by_result["a"]
            ]
        },
        headers=state.curator_headers,
    )
    assert recorded.status_code == 200, recorded.text
    assert all(d["decision"] == "re_run" for d in recorded.json())
    old_b = state.results["b"]
    state.results["b_revision"] = read_result(state, old_b.key + "/r1")
    assert state.results["b_revision"].entity_iris == old_b.entity_iris
    state.results["a_prime"] = extract(
        state, "a_prime", state.corpus_versions["c2"], state.documents["c2"]["1"], date="1431-03-07"
    )
    for label in ("b_revision", "a_prime"):
        accept_result(state, state.results[label])
    publish_version(state, 2, [state.results[k] for k in ("b_revision", "c", "a_prime")])
    original = state.releases[1]
    response = state.client.get(
        f"/api/datasets/{state.dataset_id}/versions/1/package", headers=state.curator_headers
    )
    assert response.status_code == 200, response.text
    assert response.content == original.package
    assert response.headers["etag"] == f'"{original.digest}"'
