"""Key-value metadata on files as RDF (processes.md, File metadata): a query finds a file by a
key and value, whoever stated it, and learns which step run stated it. The questions are the
First Provenance Challenge's queries 5 and 8 (a header field a step read; an input a person
annotated). Fictional IRIs only."""

from __future__ import annotations

from typing import Final

import pyoxigraph

from dmw.data.knowledge.graphs.file_metadata import file_metadata_quads
from dmw.kernel.rdf import Iri, canonical_n_quads

BASE: Final = "http://dmw.example.invalid/id/threads/t1"
GRAPH: Final = Iri(f"{BASE}/provenance")
START: Final = Iri(f"{BASE}/steps/start/runs/1")
SCAN_RUN: Final = Iri(f"{BASE}/steps/scanheader/runs/4")
IMAGE: Final = Iri(f"{BASE}/steps/start/runs/1/inputs/anatomy1_image")
HEADER: Final = Iri(f"{BASE}/steps/start/runs/1/inputs/anatomy1_header")
SCAN_OUTPUT: Final = Iri(f"{BASE}/entries/5")

PREFIXES: Final = """
PREFIX oa: <http://www.w3.org/ns/oa#>
PREFIX prov: <http://www.w3.org/ns/prov#>
PREFIX schema: <https://schema.org/>
"""


def _store() -> pyoxigraph.Store:
    quads = [
        # A person gave the image with where it was made, when the run started.
        *file_metadata_quads(IMAGE, START, {"center": "UChicago"}, GRAPH),
        # The scanheader step read a field out of the header it was given.
        *file_metadata_quads(
            SCAN_OUTPUT, SCAN_RUN, {"global maximum": "4095"}, GRAPH, describes=HEADER
        ),
    ]
    store = pyoxigraph.Store()
    store.load(canonical_n_quads(quads), pyoxigraph.RdfFormat.N_QUADS)
    return store


def _rows(store: pyoxigraph.Store, query: str) -> set[tuple[str, ...]]:
    solutions = store.query(PREFIXES + query, use_default_graph_as_union=True)
    assert isinstance(solutions, pyoxigraph.QuerySolutions)
    return {tuple(term.value for term in solution if term is not None) for solution in solutions}


def test_a_file_is_found_by_the_key_and_value_a_person_gave_with_it() -> None:
    """Challenge query 8: inputs annotated center=UChicago."""
    rows = _rows(
        _store(),
        """SELECT ?file ?statedBy WHERE {
            ?annotation oa:hasTarget ?file ; oa:hasBody ?body ;
                        prov:wasGeneratedBy ?statedBy .
            ?body schema:propertyID "center" ; schema:value "UChicago" .
        }""",
    )
    assert rows == {(IMAGE.value, START.value)}


def test_a_value_a_step_read_from_a_file_describes_the_file_it_was_given() -> None:
    """Challenge query 5: the header with global maximum=4095 is the input the step read,
    not the step's own output value, and the scanheader run stated it."""
    rows = _rows(
        _store(),
        """SELECT ?file ?statedBy WHERE {
            ?annotation oa:hasTarget ?file ; oa:hasBody ?body ;
                        oa:motivatedBy oa:describing ; prov:wasGeneratedBy ?statedBy .
            ?body schema:propertyID "global maximum" ; schema:value "4095" .
        }""",
    )
    assert rows == {(HEADER.value, SCAN_RUN.value)}
