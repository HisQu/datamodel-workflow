"""Conservative, review-only shape hints from explicitly supported RDFS triples."""

from __future__ import annotations

from rdflib import Graph, URIRef
from rdflib.namespace import OWL, RDF, RDFS, XSD

from datamodel_workflow.datamodel.validation.models import ShapeSuggestion

_UNSUPPORTED = (
    OWL.onProperty,
    OWL.cardinality,
    OWL.minCardinality,
    OWL.maxCardinality,
    OWL.qualifiedCardinality,
    OWL.minQualifiedCardinality,
    OWL.maxQualifiedCardinality,
    OWL.unionOf,
    OWL.intersectionOf,
    OWL.complementOf,
    OWL.oneOf,
)


def derive_shape_suggestions(
    tbox: Graph,
) -> tuple[tuple[ShapeSuggestion, ...], tuple[str, ...]]:
    """Suggest range checks only; domain/range never imply required values.

    OWL restrictions and anonymous class expressions need separate human modelling.
    These hints are neither added to SHACL nor treated as reviewed contracts.
    """
    classes = {str(subject) for subject in tbox.subjects(RDF.type, OWL.Class)} | {
        str(subject) for subject in tbox.subjects(RDF.type, RDFS.Class)
    }
    datatypes = {str(subject) for subject in tbox.subjects(RDF.type, RDFS.Datatype)}
    notes = {
        f"unsupported OWL construct {predicate} on {subject}"
        for predicate in _UNSUPPORTED
        for subject in tbox.subjects(predicate, None)
    }
    suggestions: set[ShapeSuggestion] = set()
    for prop, domain in tbox.subject_objects(RDFS.domain):
        if not isinstance(prop, URIRef) or not isinstance(domain, URIRef):
            notes.add(f"unsupported anonymous domain on {prop}")
            continue
        if str(domain) not in classes:
            notes.add(f"domain class not declared in closure: {domain}")
            continue
        for range_term in tbox.objects(prop, RDFS.range):
            if not isinstance(range_term, URIRef):
                notes.add(f"unsupported anonymous range on {prop}")
            elif str(range_term) in classes:
                suggestions.add(
                    ShapeSuggestion(str(domain), str(prop), value_class=str(range_term))
                )
            elif str(range_term) in datatypes or str(range_term).startswith(str(XSD)):
                suggestions.add(
                    ShapeSuggestion(str(domain), str(prop), datatype=str(range_term))
                )
            else:
                notes.add(f"range not declared as class or datatype: {range_term}")
    return tuple(
        sorted(
            suggestions,
            key=lambda item: (
                item.target_class,
                item.path,
                item.value_class or "",
                item.datatype or "",
            ),
        )
    ), tuple(sorted(notes))
