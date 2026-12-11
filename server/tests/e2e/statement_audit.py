"""The statement audit's evidence (docs/evaluation/statement-audit/): every graph the server
serves about one project's accepted results, read through its public API as a reader would,
loaded into one Oxigraph store, and the evaluation's SPARQL queries run over it. Nothing is
written by hand: each quad comes from a server response. Fictional data only."""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Final, Protocol
from urllib.parse import urlparse

import pyoxigraph

from dmw.api.resources import ApplicationResources
from dmw.data import PackageFormat, run_provenance_quads, serialise_package
from dmw.kernel.ids import ThreadId
from dmw.kernel.json_forms import readable_json_bytes
from tests.support import at, each

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    import httpx2
    from pydantic import JsonValue

    from dmw.data.knowledge.domain.run_facts import RunFacts
    from tests.api.threads_setup import ApiWorld

EVALUATION: Final = Path(__file__).resolve().parents[3] / "docs" / "evaluation" / "statement-audit"
QUERIES: Final = EVALUATION / "queries"
EXPECTED: Final = EVALUATION / "expected"
CONTENT_VERSION: Final = "urn:dmw-audit:content-version"
"""A DMW-records query's parameter: the content version an audit is read against."""
RESULTS: Final = "<urn:dmw-audit:result>"
"""The parameter of a portable query about given results, in its `VALUES ?result`."""
N_QUADS: Final = "application/n-quads"
_PLACEHOLDER: Final = re.compile(r"\{([a-z0-9_]+)\}")
_PROV: Final = "http://www.w3.org/ns/prov#"
_DMWP: Final = "https://w3id.org/hisqu/dmw/process#"
_DMWT: Final = "https://w3id.org/hisqu/dmw/terms#"
_DCTERMS: Final = "http://purl.org/dc/terms/"
_XSD: Final = "http://www.w3.org/2001/XMLSchema#"
_XSD_STRING: Final = f"{_XSD}string"


class ApiReader(Protocol):
    """Who reads the server for the audit: a test's `ApiWorld` in process, or a person signed
    in to a sandbox's running app (`sandbox_seed.ApiSession`)."""

    @property
    def client(self) -> httpx2.Client: ...

    @property
    def headers(self) -> dict[str, str]: ...


type Row = tuple[tuple[str, str], ...]
"""One solution, its bound variables and their values, sorted by variable."""


@dataclass
class Evidence:
    """The graphs read from the server, by where they came from, and the store holding them."""

    graphs: dict[str, bytes] = field(default_factory=dict)
    store: pyoxigraph.Store = field(default_factory=pyoxigraph.Store)

    def add(self, name: str, body: bytes, *, graph: str | None = None) -> None:
        """N-Quads as served, or N-Triples into `graph` (a process graph: its content
        version's own graph, as the route names it in the triples)."""
        self.graphs[name] = body
        if graph is None:
            self.store.bulk_load(body, pyoxigraph.RdfFormat.N_QUADS)
        else:
            to_graph = pyoxigraph.NamedNode(graph)
            self.store.bulk_load(body, pyoxigraph.RdfFormat.N_TRIPLES, to_graph=to_graph)

    def replaced(self, graph: str, body: bytes) -> Evidence:
        """A copy whose named graph `graph` holds the N-Quads `body` instead."""
        copy = Evidence(dict(self.graphs))
        copy.store.bulk_extend(
            quad for quad in self.store if quad.graph_name != pyoxigraph.NamedNode(graph)
        )
        copy.store.bulk_load(body, pyoxigraph.RdfFormat.N_QUADS)
        return copy

    def select(
        self, name: str, content_version: str = CONTENT_VERSION, results: Sequence[str] = ()
    ) -> list[dict[str, str]]:
        """The answer of the evaluation's query `name` (`answer`)."""
        return answer(self.store, name, content_version=content_version, results=results)

    def save(self, directory: Path, answers: dict[str, list[dict[str, str]]]) -> None:
        """Every graph as the server sent it, and every answer, for the method note."""
        directory.mkdir(parents=True, exist_ok=True)
        listing = [
            f"{number:03d}\t{name}\t{body.count(b'\n')}"
            for number, (name, body) in enumerate(sorted(self.graphs.items()), 1)
        ]
        for number, (_name, body) in enumerate(sorted(self.graphs.items()), 1):
            (directory / f"{number:03d}.nq").write_bytes(body)
        (directory / "graphs.tsv").write_text("\n".join(listing) + "\n", encoding="utf-8")
        (directory / "answers.json").write_bytes(readable_json_bytes(answers))
        (directory / "quads.txt").write_text(f"{len(self.store)}\n", encoding="utf-8")


def evidence_directory(default: Path) -> Path:
    """Where a run keeps its evidence: the fleet job's results when it runs as one."""
    results = os.environ.get("FLEET_OUT")
    return Path(results) / "statement-audit" if results else default


def collect(
    evidence: Evidence, world: ApiReader, projects: tuple[str, ...], *, release: list[str]
) -> str | None:
    """Every graph the server serves about `projects` (the audited one first, then the
    libraries it pins): each extraction result's graphs, each Run's provenance, each merged
    change set's provenance, the process graph of each content version a merge started from
    or made; and the package of a dataset version of `release` (result keys), whose metadata
    holds the curation decisions. The dataset version's IRI, if one was released."""
    project = projects[0]
    listing = _get(world, f"/api/projects/{project}/knowledge-data/extractions")
    for record in each(listing, "items"):
        thread, number = str(at(record, "source")).split("#")
        body = _get(world, f"/api/knowledge-data/extractions/{thread}/{number}")
        _resolve(world, evidence, str(at(body, "iri")), f"extraction {at(record, 'source')}")
    for run in _get_list(world, f"/api/projects/{project}/threads?limit=200"):
        thread = str(at(run, "thread_id"))
        _resolve(world, evidence, f"/id/threads/{thread}", f"run {thread}")
    collections: dict[str, str] = {}
    for owner in projects:
        collections[str(at(_get(world, f"/api/projects/{owner}/content"), "collection_id"))] = owner
        path = f"/api/projects/{owner}/content/change-sets?state=merged&limit=500"
        for change_set in _get_list(world, path):
            identifier = str(at(change_set, "change_set_id"))
            _resolve(
                world, evidence, f"/id/change-sets/{identifier}/provenance", f"merge {identifier}"
            )
    for version in _merge_ends(evidence.store):
        collection, commit = version.split("/collections/")[1].split("/versions/")
        graph = _process_graph(world, collections[collection], commit)
        evidence.add(f"process {version}", graph, graph=version)
    if not release:
        return None
    release_body: dict[str, JsonValue] = {
        "metadata": {"title": "Audited vitae", "licence": "CC-BY-4.0"},
        "members": list(release),
        "expected_latest_version": 0,
    }
    dataset = _get(world, f"/api/projects/{project}/releases", release_body)
    package = world.client.get(
        f"/api/datasets/{at(dataset, 'dataset_id')}/versions/1/package", headers=world.headers
    )
    assert package.status_code == 200, package.text
    evidence.add(f"dataset {at(dataset, 'dataset_id')}/1", package.content)
    return str(at(dataset, "version", "iri"))


def mutated_run(
    world: ApiWorld, thread_id: str, change: Callable[[RunFacts], RunFacts]
) -> tuple[str, bytes]:
    """The run provenance graph DMW's own writer makes from the Run's recorded facts with
    `change` applied: its graph name and N-Quads. Only the facts are altered, never a quad."""
    resources = world.client.app_state["application_resources"]
    assert isinstance(resources, ApplicationResources)
    assert world.client.portal is not None
    facts = world.client.portal.call(
        resources.threads.knowledge.handoff.run_facts, ThreadId.parse(thread_id)
    )
    iris = resources.knowledge.iris
    quads = run_provenance_quads(change(facts), iris)
    graph = str(iris.run_provenance_graph(ThreadId.parse(thread_id)).value)
    return graph, serialise_package(quads, PackageFormat.N_QUADS)


def query_text(name: str) -> str:
    return (QUERIES / f"{name}.rq").read_text(encoding="utf-8")


def portable(name: str) -> bool:
    """Whether query `name` says it needs only the core terms, PROV-O and P-Plan; every
    other one says it needs DMW's own records."""
    return "\n# Portable:" in query_text(name)


def answer(
    store: pyoxigraph.Store,
    name: str,
    *,
    content_version: str = CONTENT_VERSION,
    results: Sequence[str] = (),
) -> list[dict[str, str]]:
    """The answer of the evaluation's query `name` over `store`, with its parameter filled:
    `results` for a portable query, `content_version` for one of DMW's records. One dict per
    solution of its bound variables (an IRI without brackets, a literal's lexical form)."""
    text = query_text(name).replace(CONTENT_VERSION, content_version)
    return _rows(store, text.replace(RESULTS, " ".join(f"<{result}>" for result in results)))


def expected(name: str, values: dict[str, str], folder: Path = EXPECTED) -> set[Row]:
    """The evaluation's expected answer of query `name` in `folder`, every `{placeholder}`
    filled from `values`, which the test read from the API and the repository or the reuse
    example's records, apart from any graph."""
    rows: list[dict[str, str]] = json.loads((folder / f"{name}.json").read_text("utf-8"))
    return {
        tuple(
            sorted(
                (key, _PLACEHOLDER.sub(lambda m: values[m[1]], text)) for key, text in row.items()
            )
        )
        for row in rows
    }


def as_rows(answer: list[dict[str, str]]) -> set[Row]:
    return {tuple(sorted(row.items())) for row in answer}


def _merge_ends(store: pyoxigraph.Store) -> list[str]:
    """The content versions merges started from or made; not a merged head, which a check
    run used (the process-graph route serves model versions only)."""
    query = (
        f"SELECT DISTINCT ?version WHERE {{ ?merge <{_DCTERMS}type> <{_DMWT}Merge> ; "
        f"<{_PROV}used>|<{_PROV}generated> ?version . ?version a <{_DMWP}ContentVersion> . "
        f"FILTER NOT EXISTS {{ ?check <{_PROV}used> ?version ; <{_PROV}generated> ?report . "
        f"?report a <{_DMWP}CheckReport> }} }}"
    )
    return sorted(row["version"] for row in _rows(store, query))


def _rows(store: pyoxigraph.Store, query: str) -> list[dict[str, str]]:
    solutions = store.query(query, use_default_graph_as_union=True)
    assert isinstance(solutions, pyoxigraph.QuerySolutions)
    names = [variable.value for variable in solutions.variables]
    return [
        {name: _term(term) for name, term in zip(names, solution, strict=True) if term}
        for solution in solutions
    ]


def _term(term: pyoxigraph.NamedNode | pyoxigraph.BlankNode | pyoxigraph.Literal) -> str:
    """An answer's value with its kind: an IRI as it is, a blank node as `_:label`, a literal
    quoted, with its language or a datatype other than a plain string (`"true"^^xsd:boolean`),
    so an IRI and a literal spelt alike never compare equal."""
    if isinstance(term, pyoxigraph.NamedNode):
        return term.value
    if isinstance(term, pyoxigraph.BlankNode):
        return f"_:{term.value}"
    if term.language:
        return f'"{term.value}"@{term.language}'
    datatype = term.datatype.value
    if datatype == _XSD_STRING:
        return f'"{term.value}"'
    if datatype.startswith(_XSD):
        return f'"{term.value}"^^xsd:{datatype.removeprefix(_XSD)}'
    return f'"{term.value}"^^<{datatype}>'


def _resolve(world: ApiReader, evidence: Evidence, iri: str, name: str) -> None:
    response = world.client.get(urlparse(iri).path, headers={**world.headers, "Accept": N_QUADS})
    assert response.status_code == 200, (name, response.text)
    assert response.headers["content-type"].startswith(N_QUADS), (name, response.headers)
    evidence.add(name, response.content)


def _process_graph(world: ApiReader, project: str, commit: str) -> bytes:
    response = world.client.get(
        f"/api/projects/{project}/content/process-graph?version={commit}", headers=world.headers
    )
    assert response.status_code == 200, (project, commit, response.text)
    return response.content


def _get(
    world: ApiReader, path: str, body: dict[str, JsonValue] | None = None
) -> dict[str, JsonValue]:
    if body is None:
        response = world.client.get(path, headers=world.headers)
        assert response.status_code == 200, (path, response.text)
    else:
        response = world.client.post(path, headers=world.headers, json=body)
        assert response.status_code == 201, (path, response.text)
    answer: dict[str, JsonValue] = response.json()
    return answer


def _get_list(world: ApiReader, path: str) -> list[dict[str, JsonValue]]:
    response = world.client.get(path, headers=world.headers)
    assert response.status_code == 200, (path, response.text)
    listing: list[dict[str, JsonValue]] = response.json()
    return listing
