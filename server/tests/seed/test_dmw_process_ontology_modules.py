"""The DMW process ontology's two modules (package ontology-modules, the orchestrator's design
contract of 9 Dec 2026; built provisionally, awaiting Johannes's review): every term belongs to
exactly one of the core and the platform module, the main artefact at the namespace document
holds every term under the ontology's one header (so every term's IRI resolves to a document
that holds it, as PROV's namespace document does), and the core as a release writes it stands
alone, consistent under OWL 2 RL. That the core never depends on the platform module is shape
VS-30 of the project's quality shapes (`test_dmw_process_ontology_quality_shapes.py`); that the
core and the platform module together keep the examples' results is
`test_dmw_process_ontology_examples.py`'s."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest
from rdflib import RDF, Graph, URIRef
from rdflib.namespace import OWL, RDFS

from dmw.content.process.graph.vocabulary import DMWP, PROCESS_NAMESPACE, PROCESS_ONTOLOGY
from dmw.content.rdf.terms import RDF_TYPE, Iri, RdfTriple, n_triples_line
from dmw.data.module import build_check_engine
from dmw.kernel.checks import CheckKind, CheckRequest, CheckStatus, RdfGraphSource
from dmw.kernel.config import load_settings
from tests.seed.dmw_process_ontology_examples import released_parts

if TYPE_CHECKING:
    from rdflib.term import Node

CORE: Final = URIRef(PROCESS_ONTOLOGY)
PLATFORM: Final = URIRef(f"{PROCESS_ONTOLOGY}/platform")
IS_DEFINED_BY_IRI: Final = Iri(str(RDFS.isDefinedBy))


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


def test_a_reused_term_only_the_platform_module_needs_is_declared_there() -> None:
    """F34: the core carries no declaration of a reused term only platform terms name, such as
    schema:PropertyValueSpecification, the range of dmwp:toolParameter; the platform module,
    which imports the core, declares it."""
    parts = released_parts()
    assert parts.core is not None
    (platform,) = parts.modules
    documents = {Iri(PROCESS_ONTOLOGY), Iri(platform.iri)}
    own = {
        t.subject for t in parts.main if t.predicate == IS_DEFINED_BY_IRI and t.object in documents
    }
    reused_in_platform = {
        t.subject
        for t in platform.triples
        if isinstance(t.subject, Iri) and t.subject not in own and t.subject.value != platform.iri
    }
    named_by_core = {
        term
        for t in parts.core.triples
        for term in (t.subject, t.predicate, t.object)
        if isinstance(term, Iri)
    }

    assert Iri("https://schema.org/PropertyValueSpecification") in reused_in_platform
    assert reused_in_platform & named_by_core == set()


def test_the_released_core_carries_the_type_system() -> None:
    """A reader of the core alone can tell which classes and datatypes may type an input or
    output (ESWC review round 3, B2): the core defines dmwp:BaseType and dmwp:literalType,
    types each of its own base types and lists the literal types."""
    graph = _graph()
    base_type, literal_type = (
        Iri(f"{PROCESS_NAMESPACE}BaseType"),
        Iri(f"{PROCESS_NAMESPACE}literalType"),
    )
    core_terms = {Iri(str(term)) for term, parts in _terms(graph).items() if parts == {CORE}}
    released_core = released_parts().core
    assert released_core is not None
    core = released_core.triples

    assert {base_type, literal_type} <= core_terms
    typed_in_file = {
        Iri(str(term)) for term in graph.subjects(RDF.type, URIRef(base_type.value))
    } & core_terms
    typed_in_core = {t.subject for t in core if t.predicate == RDF_TYPE and t.object == base_type}
    assert typed_in_file
    assert typed_in_core == typed_in_file
    listed = {t.object for t in core if t.predicate == literal_type}
    assert listed == {Iri(datatype) for datatype in DMWP.literal_types}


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
