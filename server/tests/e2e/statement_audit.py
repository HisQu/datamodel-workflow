"""The statement audit's evidence (docs/evaluation/statement-audit/): every graph the server
serves about one project's accepted results, read through its public API as a reader would,
loaded into one Oxigraph store, and the SPARQL queries of the evaluation run over it. Nothing
is written by hand: each quad comes from a server response. Fictional data only."""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Final
from urllib.parse import urlparse

import pyoxigraph

from dmw.kernel.json_forms import readable_json_bytes
from tests.support import at, each

if TYPE_CHECKING:
    from pydantic import JsonValue

    from tests.api.threads_setup import ApiWorld

EVALUATION: Final = Path(__file__).resolve().parents[3] / "docs" / "evaluation" / "statement-audit"
QUERIES: Final = EVALUATION / "queries"
EXPECTED: Final = EVALUATION / "expected"
N_QUADS: Final = "application/n-quads"
_PLACEHOLDER: Final = re.compile(r"\{([a-z_]+)\}")


@dataclass
class Evidence:
    """The graphs read from the server, by where they came from, and the store that holds
    them all."""

    graphs: dict[str, bytes] = field(default_factory=dict)
    store: pyoxigraph.Store = field(default_factory=pyoxigraph.Store)

    def add(self, name: str, body: bytes, media_type: str) -> None:
        self.graphs[name] = body
        if media_type == N_QUADS:
            self.store.bulk_load(body, pyoxigraph.RdfFormat.N_QUADS)
        else:  # a process graph: N-Triples in the content version's own named graph
            graph = pyoxigraph.NamedNode(name.split(" ", 1)[1])
            self.store.bulk_load(body, pyoxigraph.RdfFormat.N_TRIPLES, to_graph=graph)

    def select(self, name: str) -> list[dict[str, str]]:
        """The answer of the evaluation's query `name`, one dict per solution, each bound
        variable's value as text (an IRI without brackets, a literal's lexical form)."""
        text = (QUERIES / f"{name}.rq").read_text(encoding="utf-8")
        solutions = self.store.query(text, use_default_graph_as_union=True)
        assert isinstance(solutions, pyoxigraph.QuerySolutions)
        names = [variable.value for variable in solutions.variables]
        return [
            {name: term.value for name, term in zip(names, solution, strict=True) if term}
            for solution in solutions
        ]

    def save(self, directory: Path, answers: dict[str, list[dict[str, str]]]) -> None:
        """Every graph as the server sent it, and every answer, for the method note."""
        directory.mkdir(parents=True, exist_ok=True)
        for number, (name, body) in enumerate(sorted(self.graphs.items()), 1):
            (directory / f"{number:03d}.nq").write_bytes(body)
            with (directory / "graphs.tsv").open("a", encoding="utf-8") as listing:
                listing.write(f"{number:03d}\t{name}\t{body.count(b'\n')}\n")
        (directory / "answers.json").write_bytes(readable_json_bytes(answers))
        (directory / "quads.txt").write_text(f"{len(self.store)}\n", encoding="utf-8")


def evidence_directory(default: Path) -> Path:
    """Where a run keeps its evidence: the fleet job's results when it runs as one."""
    results = os.environ.get("FLEET_OUT")
    return Path(results) / "statement-audit" if results else default


def collect(world: ApiWorld, library_project_id: str, *, release: list[str]) -> Evidence:
    """Every graph the server serves about the world's project: each extraction result's
    graphs, each Run's provenance, each merged change set's provenance in the project and
    the library it pins, the project's process graph, and a dataset version of `release`
    (result keys), whose metadata holds the curation decisions."""
    evidence = Evidence()
    project = world.project_id
    for record in each(_get(world, f"/api/projects/{project}/knowledge-data/extractions"), "items"):
        thread, number = str(at(record, "source")).split("#")
        body = _get(world, f"/api/knowledge-data/extractions/{thread}/{number}")
        _resolve(world, evidence, str(at(body, "iri")), f"extraction {at(record, 'source')}")
    for listing in _get_list(world, f"/api/projects/{project}/threads?limit=200"):
        thread = str(at(listing, "thread_id"))
        _resolve(world, evidence, f"/id/threads/{thread}", f"run {thread}")
    for owner in (project, library_project_id):
        path = f"/api/projects/{owner}/content/change-sets?state=merged&limit=500"
        for change_set in each(_get(world, path), "items"):
            identifier = str(at(change_set, "change_set_id"))
            path = f"/id/change-sets/{identifier}/provenance"
            _resolve(world, evidence, path, f"merge {identifier}")
    # The process graph of every content version a merge started from or made, and of the
    # project's latest: which item versions each holds, and what each pins.
    collections = {
        str(at(_get(world, f"/api/projects/{owner}/content"), "collection_id")): owner
        for owner in (project, library_project_id)
    }
    latest = at(_get(world, f"/api/projects/{project}/content"), "latest_version")
    versions = {f"{_base(world)}/collections/{_collection(world, project)}/versions/{latest}"}
    versions |= {
        row["version"]
        for row in _rows(
            evidence.store,
            "SELECT ?version WHERE { "
            "?merge <http://purl.org/dc/terms/type> <https://w3id.org/hisqu/dmw/terms#Merge> ; "
            "<http://www.w3.org/ns/prov#used>|<http://www.w3.org/ns/prov#generated> ?version . "
            "?version a <https://w3id.org/hisqu/dmw/process#ContentVersion> }",
        )
    }
    for version in sorted(versions):
        collection, commit = version.split("/collections/")[1].split("/versions/")
        owner = collections[collection]
        graph = _process_graph(world, owner, commit)
        evidence.add(f"process {version}", graph, "n-triples")
    if release:
        dataset = _get(
            world,
            f"/api/projects/{project}/releases",
            {
                "metadata": {"title": "Audited vitae", "licence": "CC-BY-4.0"},
                "members": list(release),
                "expected_latest_version": 0,
            },
        )
        package = world.client.get(
            f"/api/datasets/{at(dataset, 'dataset_id')}/versions/1/package", headers=world.headers
        )
        assert package.status_code == 200, package.text
        evidence.add(f"dataset {at(dataset, 'dataset_id')}/1", package.content, N_QUADS)
    return evidence


def expected_rows(name: str, values: dict[str, str]) -> set[tuple[tuple[str, str], ...]]:
    """The evaluation's expected answer of query `name`, its `{placeholders}` filled from
    `values`, which the test read from the API apart from any graph."""
    rows: list[dict[str, str]] = json.loads((EXPECTED / f"{name}.json").read_text("utf-8"))
    return {
        tuple(
            sorted(
                (key, _PLACEHOLDER.sub(lambda m: values[m[1]], value)) for key, value in row.items()
            )
        )
        for row in rows
    }


def as_rows(answer: list[dict[str, str]]) -> set[tuple[tuple[str, str], ...]]:
    return {tuple(sorted(row.items())) for row in answer}


def _resolve(world: ApiWorld, evidence: Evidence, iri: str, name: str) -> None:
    response = world.client.get(urlparse(iri).path, headers={**world.headers, "Accept": N_QUADS})
    assert response.status_code == 200, (name, response.text)
    assert response.headers["content-type"].startswith(N_QUADS), (name, response.headers)
    evidence.add(name, response.content, N_QUADS)


def _process_graph(world: ApiWorld, project: str, commit: str) -> bytes:
    response = world.client.get(
        f"/api/projects/{project}/content/process-graph?version={commit}", headers=world.headers
    )
    assert response.status_code == 200, (project, commit, response.text)
    return response.content


def _collection(world: ApiWorld, project: str) -> str:
    return str(at(_get(world, f"/api/projects/{project}/content"), "collection_id"))


def _base(world: ApiWorld) -> str:
    """The IRI base the server issues IRIs under, read from the project's IRI."""
    described = world.client.get(f"/id/projects/{world.project_id}", headers=world.headers)
    assert described.status_code == 200, described.text
    iri = str(described.json()["iri"])
    return iri.removesuffix(f"/projects/{world.project_id}")


def _rows(store: pyoxigraph.Store, query: str) -> list[dict[str, str]]:
    solutions = store.query(query, use_default_graph_as_union=True)
    assert isinstance(solutions, pyoxigraph.QuerySolutions)
    names = [variable.value for variable in solutions.variables]
    return [
        {name: term.value for name, term in zip(names, solution, strict=True) if term}
        for solution in solutions
    ]


def _get(
    world: ApiWorld, path: str, body: dict[str, JsonValue] | None = None
) -> dict[str, JsonValue]:
    if body is None:
        response = world.client.get(path, headers=world.headers)
        assert response.status_code == 200, (path, response.text)
    else:
        response = world.client.post(path, headers=world.headers, json=body)
        assert response.status_code == 201, (path, response.text)
    answer: dict[str, JsonValue] = response.json()
    return answer


def _get_list(world: ApiWorld, path: str) -> list[dict[str, JsonValue]]:
    response = world.client.get(path, headers=world.headers)
    assert response.status_code == 200, (path, response.text)
    listing: list[dict[str, JsonValue]] = response.json()
    return listing
