"""A dataset's catalogue (K-5, audit F38): DCAT 3's version relations beside the packages,
computed from the versions' records, with each package's stored digest as its checksum and
no package byte changed. All data is fictional."""

from __future__ import annotations

import hashlib
from typing import TYPE_CHECKING, Final

import pyoxigraph

from dmw.data import DatasetId, DatasetVersion, KnowledgeIris
from dmw.data.knowledge.graphs.catalogue import CataloguedVersion, catalogue_quads
from dmw.data.knowledge.graphs.packages import package_quads
from dmw.kernel.rdf import Iri, canonical_n_quads
from tests.data.knowledge.golden_release import PACKAGE_SHA256, golden_release

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.kernel.rdf import Quad

BASE: Final = "https://dmw.example.invalid/id"
IRIS: Final = KnowledgeIris(BASE)
DATASET: Final = DatasetId.parse("01a257cc-b63f-7335-bd94-30a0ca7a1091")
PREFIXES: Final = (
    "PREFIX dcat: <http://www.w3.org/ns/dcat#>\nPREFIX spdx: <http://spdx.org/rdf/terms#>\n"
)
TWO_VERSIONS: Final = [
    CataloguedVersion(DATASET, number, BASE, f"sha256:{digit * 64}")
    for number, digit in ((2, "2"), (1, "1"))
]


def _store(quads: Sequence[Quad]) -> pyoxigraph.Store:
    store = pyoxigraph.Store()
    store.load(canonical_n_quads(quads), format=pyoxigraph.RdfFormat.N_QUADS)
    return store


def _select(quads: Sequence[Quad], query: str) -> list[str]:
    """The values of the query's one variable, in any graph."""
    solutions = _store(quads).query(PREFIXES + query, use_default_graph_as_union=True)
    assert isinstance(solutions, pyoxigraph.QuerySolutions)
    return sorted(str(solution[0].value) for solution in solutions if solution[0] is not None)


def _ask(quads: Sequence[Quad], query: str) -> bool:
    answer = _store(quads).query(PREFIXES + query, use_default_graph_as_union=True)
    assert isinstance(answer, pyoxigraph.QueryBoolean)
    return bool(answer)


def test_one_pattern_answers_which_version_came_before() -> None:
    second = IRIS.dataset_version(DATASET, 2).value
    answer = _select(
        catalogue_quads(TWO_VERSIONS),
        f"SELECT ?before WHERE {{ <{second}> dcat:previousVersion ?before }}",
    )
    assert answer == [IRIS.dataset_version(DATASET, 1).value]


def test_one_pattern_answers_all_versions_of_the_dataset() -> None:
    dataset = IRIS.dataset(DATASET).value
    answer = _select(
        catalogue_quads(TWO_VERSIONS),
        f"SELECT ?version WHERE {{ <{dataset}> dcat:hasVersion ?version }}",
    )
    assert answer == [
        IRIS.dataset_version(DATASET, 1).value,
        IRIS.dataset_version(DATASET, 2).value,
    ]


def test_the_first_version_has_no_predecessor_and_no_version_is_called_current() -> None:
    quads = catalogue_quads(TWO_VERSIONS)
    first = IRIS.dataset_version(DATASET, 1).value
    assert not _ask(quads, f"ASK {{ <{first}> dcat:previousVersion ?x }}")
    assert not _ask(quads, "ASK { ?d dcat:hasCurrentVersion ?v }")


def test_the_checksum_is_the_stored_package_digest_and_the_package_keeps_its_bytes() -> None:
    golden = golden_release()
    quads = package_quads(golden.release, [golden.facts])
    version = DatasetVersion(
        release=golden.release,
        package_digest=f"sha256:{hashlib.sha256(canonical_n_quads(quads)).hexdigest()}",
        package_quads=len(set(quads)),
    )
    answer = _select(
        catalogue_quads([CataloguedVersion.of(version, None)]),
        "SELECT ?value WHERE { ?v dcat:distribution/spdx:checksum/spdx:checksumValue ?value }",
    )
    assert answer == [PACKAGE_SHA256]
    again = canonical_n_quads(package_quads(golden.release, [golden.facts]))
    assert hashlib.sha256(again).hexdigest() == PACKAGE_SHA256


def test_every_node_the_catalogue_names_is_an_iri_the_server_resolves() -> None:
    for quad in catalogue_quads(TWO_VERSIONS):
        for term in (quad.subject, quad.object, quad.graph):
            if isinstance(term, Iri) and term.value.startswith(f"{BASE}/"):
                IRIS.resolve(term.value.removeprefix(BASE))
