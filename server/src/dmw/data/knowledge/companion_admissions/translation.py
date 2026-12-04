"""CP-5 classification, ownership mapping and statement reconstruction. No I/O."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, Never

from dmw.data.knowledge.companion_admissions.models import (
    CorrectedStatements,
    ProposalRoute,
    UnsupportedReason,
)
from dmw.data.knowledge.graphs.identifiers import ExtractionIri
from dmw.data.knowledge.graphs.instance_assertions import named_triples
from dmw.data.knowledge.graphs.ntriples import read_ntriples
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.instance_iris import LOCAL_ENTITY_NAMESPACE
from dmw.kernel.rdf import Iri, Quad, Term, term_text
from dmw.kernel.rdf_vocabularies import OWL, RDF, RDF_TYPE, RDFS
from dmw.kernel.refs import ThreadEntryRef

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from dmw.data.knowledge.domain.facts import ExtractionFacts, RecordedStatement
    from dmw.data.knowledge.graphs.identifiers import KnowledgeIris
    from dmw.data.knowledge.store.ports import ScratchUpdateResult

type Triple = tuple[Iri, Iri, Term]
_KINDS: Final = frozenset(
    {
        RDFS["Class"],
        RDF["Property"],
        OWL["Class"],
        OWL["ObjectProperty"],
        OWL["DatatypeProperty"],
        OWL["AnnotationProperty"],
        OWL["OntologyProperty"],
        OWL["FunctionalProperty"],
        OWL["InverseFunctionalProperty"],
        OWL["TransitiveProperty"],
        OWL["SymmetricProperty"],
        OWL["AsymmetricProperty"],
        OWL["ReflexiveProperty"],
        OWL["IrreflexiveProperty"],
    }
)
_MODELLING_PREDICATES: Final = frozenset(
    {
        RDFS["subClassOf"],
        RDFS["subPropertyOf"],
        RDFS["domain"],
        RDFS["range"],
    }
)


@dataclass(frozen=True, slots=True)
class MappedEdit:
    route: ProposalRoute
    additions: tuple[Quad, ...]
    deletions: tuple[Quad, ...]


def reject(reason: UnsupportedReason) -> Never:
    raise DmwError(
        ErrorCode.COMPANION_EDIT_UNSUPPORTED,
        "This edit needs another DMW correction surface.",
        details={"reason": reason},
    )


def triple(quad: Quad) -> Triple:
    return quad.subject, quad.predicate, quad.object


def declared_terms(model_quads: Sequence[Quad]) -> frozenset[Iri]:
    return frozenset(
        quad.subject
        for quad in model_quads
        if quad.predicate == RDF_TYPE and isinstance(quad.object, Iri)
    )


def classify(diff: ScratchUpdateResult, model_quads: Sequence[Quad]) -> ProposalRoute:
    if diff.another_graph_changed:
        reject("outside_form_graph")
    if diff.blank_node_appeared:
        reject("blank_node")
    changed = (*diff.deletions, *diff.additions)
    if not changed:
        reject("no_change")
    terms = declared_terms(model_quads)
    kinds = {_is_modelling(quad, terms) for quad in changed}
    if len(kinds) != 1:
        reject("mixed_edit")
    return "modelling" if True in kinds else "instance_correction"


def _is_modelling(quad: Quad, terms: frozenset[Iri]) -> bool:
    return (
        quad.subject in terms
        or quad.predicate in _MODELLING_PREDICATES
        or quad.predicate.value.startswith(OWL[""].value)
        or (quad.predicate == RDF_TYPE and quad.object in _KINDS)
    )


def map_edit(
    diff: ScratchUpdateResult,
    route: ProposalRoute,
    assertion_quads: Sequence[Quad],
    model_quads: Sequence[Quad],
    lineages: Mapping[Iri, str],
) -> MappedEdit:
    base = model_quads if route == "modelling" else assertion_quads
    deletions = tuple(
        _map_quad(quad, base, addition=False, modelling=route == "modelling")
        for quad in diff.deletions
    )
    additions = tuple(
        _map_quad(quad, base, addition=True, modelling=route == "modelling")
        for quad in diff.additions
    )
    if route == "instance_correction":
        graphs = {quad.graph for quad in (*deletions, *additions)}
        if len({lineages[graph] for graph in graphs}) != 1 or len(graphs) != 1:
            # One immutable result supplies the statement list in this MVP.
            reject("ambiguous_target")
    elif len({quad.graph for quad in (*deletions, *additions)}) != 1:
        reject("mixed_edit")
    return MappedEdit(route=route, additions=additions, deletions=deletions)


def _map_quad(quad: Quad, base: Sequence[Quad], *, addition: bool, modelling: bool) -> Quad:
    if addition:
        graphs = {
            candidate.graph
            for candidate in base
            if candidate.subject == quad.subject
            and (not modelling or candidate.predicate == RDF_TYPE)
        }
    else:
        graphs = {candidate.graph for candidate in base if triple(candidate) == triple(quad)}
    if len(graphs) != 1:
        reject("ambiguous_target")
    return Quad(quad.subject, quad.predicate, quad.object, next(iter(graphs)))


def corrected_statements(
    facts: ExtractionFacts, edit: MappedEdit, iris: KnowledgeIris
) -> CorrectedStatements:
    instance = facts.instance_data
    if instance is None:
        reject("needs_evidence")
    named = named_triples(facts, iris)
    recorded_entities = entity_identifiers(facts, iris)
    lineage = ThreadEntryRef.parse(instance.entity_root) if instance.entity_root else facts.source
    entity_namespace = iris.extracted_entity(lineage.thread_id, lineage.entry_number, "").value
    deleted = {triple(quad) for quad in edit.deletions}
    added = [triple(quad) for quad in edit.additions]
    for subject, predicate, value in added:
        for term in (subject, predicate, value):
            _check_new_entity(term, recorded_entities, iris, entity_namespace)
    held = {item for triples in named for item in triples}
    if not deleted <= held:
        reject("needs_evidence")
    replacements: dict[tuple[Iri, Iri], list[Triple]] = {}
    for item in added:
        if not any(old[:2] == item[:2] for old in deleted):
            reject("needs_evidence")
        replacements.setdefault(item[:2], []).append(item)
    statements: list[RecordedStatement] = []
    for statement, triples in zip(instance.statements, named, strict=True):
        lines: list[str] = []
        for line, item in zip(statement.triples, triples, strict=True):
            if item not in deleted:
                lines.append(line)
            else:
                for replacement in replacements.get(item[:2], ()):
                    restored = tuple(
                        recorded_entities.get(term, term) if isinstance(term, Iri) else term
                        for term in replacement
                    )
                    lines.append(" ".join(term_text(term) for term in restored) + " .")
        if lines:
            statements.append(statement.model_copy(update={"triples": tuple(dict.fromkeys(lines))}))
    return CorrectedStatements(
        document=facts.document, model=instance.model, statements=tuple(statements)
    )


def entity_identifiers(facts: ExtractionFacts, iris: KnowledgeIris) -> dict[Iri, Iri]:
    """The inverse of D's minted entity mapping, read from the recorded statements."""
    instance = facts.instance_data
    if instance is None:
        return {}
    return {
        minted: original
        for statement, triples in zip(instance.statements, named_triples(facts, iris), strict=True)
        for line, published in zip(statement.triples, triples, strict=True)
        for original, minted in zip(read_ntriples(line), published, strict=True)
        if isinstance(original, Iri)
        and original.value.startswith(LOCAL_ENTITY_NAMESPACE)
        and isinstance(minted, Iri)
    }


def _check_new_entity(
    term: Term, known: Mapping[Iri, Iri], iris: KnowledgeIris, entity_namespace: str
) -> None:
    if not isinstance(term, Iri) or term in known:
        return
    if term.value.startswith((LOCAL_ENTITY_NAMESPACE, entity_namespace)):
        reject("unsupported_new_entity")
    prefix = iris.base.value + "/"
    if not term.value.startswith(prefix):
        return
    try:
        resolved = iris.resolve(term.value.removeprefix(prefix))
    except DmwError:
        return
    if isinstance(resolved, ExtractionIri) and resolved.part == "entity":
        reject("unsupported_new_entity")
