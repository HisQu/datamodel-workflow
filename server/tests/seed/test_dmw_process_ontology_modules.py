"""The DMW process ontology's two modules (package ontology-modules, the orchestrator's design
contract of 9 Dec 2026; built provisionally, awaiting Johannes's review): every term belongs to
exactly one of the core and the platform module, the core never depends on the platform
module, the main artefact at the namespace document holds every term under the ontology's one
header (so every term's IRI resolves to a document that holds it, as PROV's namespace document
does), and the core as a release writes it stands alone, consistent under OWL 2 RL. That the
core and the platform module together keep the examples' results is
`test_dmw_process_ontology_examples.py`'s."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest
from rdflib import RDF, Graph, URIRef
from rdflib.namespace import OWL, RDFS

from dmw.content.process.graph.vocabulary import DMWP, PROCESS_NAMESPACE, PROCESS_ONTOLOGY
from dmw.content.rdf.terms import Iri, RdfTriple, n_triples_line
from dmw.data.module import build_check_engine
from dmw.kernel.checks import CheckKind, CheckRequest, CheckStatus, RdfGraphSource
from dmw.kernel.config import load_settings
from tests.seed.dmw_process_ontology_examples import released_parts

if TYPE_CHECKING:
    from rdflib.term import Node

CORE: Final = URIRef(PROCESS_ONTOLOGY)
PLATFORM: Final = URIRef(f"{PROCESS_ONTOLOGY}/platform")
AXIOMS: Final = (
    RDFS.subClassOf,
    RDFS.subPropertyOf,
    RDFS.domain,
    RDFS.range,
    OWL.equivalentClass,
    OWL.equivalentProperty,
    OWL.inverseOf,
    OWL.disjointWith,
    OWL.propertyDisjointWith,
)
"""The axioms that would make a core term mean something only with the platform module."""
SYMMETRIC: Final = (OWL.equivalentClass, OWL.equivalentProperty, OWL.inverseOf)
"""Of those, the ones that say as much about their object as about their subject."""


def _graph() -> Graph:
    return Graph().parse(data=DMWP.turtle, format="turtle")


def _terms(graph: Graph) -> dict[Node, set[Node]]:
    """Each declared `dmwp:` term with the documents it is `rdfs:isDefinedBy`."""
    return {
        term: set(graph.objects(term, RDFS.isDefinedBy))
        for term in set(graph.subjects(RDF.type, None))
        if isinstance(term, URIRef) and str(term).startswith(PROCESS_NAMESPACE)
    }


def test_every_term_is_defined_by_the_core_or_the_platform_module() -> None:
    terms = _terms(_graph())

    assert {term: parts for term, parts in terms.items() if parts not in ({CORE}, {PLATFORM})} == {}
    assert {CORE, PLATFORM} == {next(iter(parts)) for parts in terms.values()}


def test_no_axiom_of_a_core_term_names_a_platform_term() -> None:
    # The platform module may add statements about core terms; the core never needs it.
    graph = _graph()
    terms = _terms(graph)
    platform = {term for term, parts in terms.items() if parts == {PLATFORM}}

    assert [
        (subject, axiom, value)
        for axiom in AXIOMS
        for subject, value in graph.subject_objects(axiom)
        if terms.get(subject) == {CORE} and value in platform
    ] == []
    assert [
        (subject, axiom, value)
        for axiom in SYMMETRIC
        for subject, value in graph.subject_objects(axiom)
        if subject in platform and terms.get(value) == {CORE}
    ] == []


def _headers(triples: tuple[RdfTriple, ...]) -> list[str]:
    return [
        t.subject.value
        for t in triples
        if t.object == Iri(f"{OWL}Ontology") and isinstance(t.subject, Iri)
    ]


def test_the_main_artefact_holds_every_term_under_the_ontologys_one_header() -> None:
    main = released_parts().main
    subjects = {t.subject for t in main}

    assert _headers(main) == [PROCESS_ONTOLOGY]
    assert {Iri(str(term)) for term in _terms(_graph())} - subjects == set()


def test_the_released_core_names_no_platform_term() -> None:
    graph = _graph()
    platform = {Iri(str(term)) for term, parts in _terms(graph).items() if parts == {PLATFORM}}
    platform.add(Iri(str(PLATFORM)))
    parts = released_parts()
    assert parts.core is not None

    assert [module.iri for module in parts.modules] == [str(PLATFORM)]
    assert _headers(parts.core.triples) == [f"{PROCESS_ONTOLOGY}/core"]
    assert [t for t in parts.core.triples if {t.subject, t.predicate, t.object} & platform] == []


@pytest.mark.asyncio
async def test_the_released_core_alone_is_consistent() -> None:
    released_core = released_parts().core
    assert released_core is not None
    core = "\n".join(n_triples_line(t) for t in released_core.triples).encode()
    engine = build_check_engine(load_settings(local_configuration_file=None).data.checks)
    engine.start()
    try:
        report = await engine.run_checks(
            CheckRequest(
                model=(RdfGraphSource(name="dmw-process core", turtle=core),),
                data=(),
                shapes_checks=(),
                competency_question_checks=(),
                run_consistency_checks=True,
            )
        )
    finally:
        await engine.stop()

    reasoning = {
        result.kind: result.status
        for result in report.results
        if result.kind in {CheckKind.CONSISTENCY, CheckKind.UNSATISFIABLE_CLASSES}
    }
    assert reasoning == {
        CheckKind.CONSISTENCY: CheckStatus.PASSED,
        CheckKind.UNSATISFIABLE_CLASSES: CheckStatus.PASSED,
    }
