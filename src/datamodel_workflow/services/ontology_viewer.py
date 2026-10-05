from __future__ import annotations

import time
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Any, Iterable, Literal

from rdflib import BNode, Graph, Literal as RdfLiteral, URIRef
from rdflib.namespace import OWL, RDF, RDFS, SKOS, XSD

from ..ontology_refs import ttl_sha256

OntologyEntityType = Literal[
    "classes",
    "objectProperties",
    "dataProperties",
    "annotationProperties",
]

CLASS_ROOT = str(OWL.Thing)
OBJECT_PROPERTY_ROOT = str(OWL.topObjectProperty)
DATA_PROPERTY_ROOT = str(OWL.topDataProperty)
# synthetic since OWL does not define a top-level annotation property
ANNOTATION_PROPERTY_ROOT = "urn:datamodel-workflow:ontology-viewer:topAnnotationProperty"

CLASSIFICATION_EXPLICIT_NORMALIZED = "explicit_normalized"
VIEWER_CACHE_MAX = 16
VIEWER_CACHE_TTL_SECONDS = 15 * 60
VIEWER_CACHE: OrderedDict[str, dict[str, Any]] = OrderedDict()
VIEWER_CACHE_TIMESTAMPS: dict[str, float] = {}


# Store only relevant information to display in the ontology viewer. Those include parents and children for the graph structure, type for the grouping based on that, domain and range for properties we want to show and labels and definitions for display.
@dataclass
class EntityDraft:
    iri: str
    type: OntologyEntityType
    label: list[dict[str, str]] = field(default_factory=list)
    definition: list[dict[str, str]] = field(default_factory=list)
    parents: set[str] = field(default_factory=set)
    children: set[str] = field(default_factory=set)
    domain: set[str] = field(default_factory=set)
    range: set[str] = field(default_factory=set)


ROOTS: dict[OntologyEntityType, str] = {
    "classes": CLASS_ROOT,
    "objectProperties": OBJECT_PROPERTY_ROOT,
    "dataProperties": DATA_PROPERTY_ROOT,
    "annotationProperties": ANNOTATION_PROPERTY_ROOT,
}

ROOT_LABELS: dict[str, str] = {
    CLASS_ROOT: "owl:Thing",
    OBJECT_PROPERTY_ROOT: "owl:topObjectProperty",
    DATA_PROPERTY_ROOT: "owl:topDataProperty",
    ANNOTATION_PROPERTY_ROOT: "Annotation Properties",
}


def clear_viewer_cache() -> None:
    VIEWER_CACHE.clear()
    VIEWER_CACHE_TIMESTAMPS.clear()


def parse_and_union_ttl_contents(ttl_contents: Iterable[str]) -> Graph:
    """Parse each Turtle document independently and return their RDF graph union."""
    union = Graph()
    for document_index, ttl_content in enumerate(ttl_contents):
        if not ttl_content.strip():
            continue
        parsed = Graph().parse(data=ttl_content, format="turtle")
        blank_nodes = {
            term: BNode(f"viewer_doc_{document_index}_{term}")
            for triple in parsed
            for term in triple
            if isinstance(term, BNode)
        }
        for subject, predicate, object_ in parsed:
            union.add(
                (
                    blank_nodes.get(subject, subject),
                    blank_nodes.get(predicate, predicate),
                    blank_nodes.get(object_, object_),
                )
            )
    return union


def _prune_viewer_cache(*, now: float | None = None) -> None:
    current_time = time.monotonic() if now is None else now
    for cache_key, created_at in list(VIEWER_CACHE_TIMESTAMPS.items()):
        if current_time - created_at > VIEWER_CACHE_TTL_SECONDS:
            VIEWER_CACHE.pop(cache_key, None)
            VIEWER_CACHE_TIMESTAMPS.pop(cache_key, None)

    while len(VIEWER_CACHE) > VIEWER_CACHE_MAX:
        cache_key, _ = VIEWER_CACHE.popitem(last=False)
        VIEWER_CACHE_TIMESTAMPS.pop(cache_key, None)


def _iri(value: Any) -> str | None:
    return str(value) if isinstance(value, URIRef) else None


def _localized_literal(value: Any) -> dict[str, str] | None:
    """
    store literals with their language tag if present
    """
    if not isinstance(value, RdfLiteral):
        return None
    item = {"value": str(value)}
    if value.language:
        item["language"] = value.language
    return item


def _ensure_entity(
    entities: dict[OntologyEntityType, dict[str, EntityDraft]],
    entity_type: OntologyEntityType,
    iri: str,
) -> EntityDraft:
    """
    Ensure that an entity draft exists for the given IRI and type, creating it and adding it to the `entities` dictionary if it does not already exist. Return the entity draft.
    """
    bucket = entities[entity_type]
    draft = bucket.get(iri)
    if draft is None:
        draft = EntityDraft(iri=iri, type=entity_type)
        bucket[iri] = draft
    return draft


def _ensure_roots(entities: dict[OntologyEntityType, dict[str, EntityDraft]]) -> None:
    """
    Ensure that the ontology viewer model contains the root entities (owl:Thing, ...) with appropriate labels.
    """
    for entity_type, root_iri in ROOTS.items():
        root = _ensure_entity(entities, entity_type, root_iri)
        if not root.label:
            root.label.append({"value": ROOT_LABELS[root_iri]})


def _declared_type_for_property(
    graph: Graph,
    property_iri: URIRef,
) -> OntologyEntityType | None:
    """
    Check if the property has an explicit RDF type declaration of owl:ObjectProperty, owl:DatatypeProperty or owl:AnnotationProperty and return the corresponding entity type if so.
    """
    if (property_iri, RDF.type, OWL.ObjectProperty) in graph:
        return "objectProperties"
    if (property_iri, RDF.type, OWL.DatatypeProperty) in graph:
        return "dataProperties"
    if (property_iri, RDF.type, OWL.AnnotationProperty) in graph:
        return "annotationProperties"
    return None


def _range_suggests_data_property(range_iri: str | None) -> bool:
    """
    Check if the range IRI suggests that the property is a data property 
    (i.e., if the range is rdfs:Literal or an XSD datatype).
    """
    if range_iri is None:
        return False
    return (
        range_iri == str(RDFS.Literal)
        or range_iri.startswith(str(XSD))
    )


def _property_type_hint_from_usage(
    graph: Graph,
    property_ref: URIRef,
) -> OntologyEntityType | None:
    """Infer a property type from usage only when the usage is decisive."""
    for range_ref in graph.objects(property_ref, RDFS.range):
        if _range_suggests_data_property(_iri(range_ref)):
            return "dataProperties"

    return None


def _infer_property_type_from_usage(
    graph: Graph,
    property_ref: URIRef,
) -> OntologyEntityType:
    """
    Resolve property type from explicit declarations, then usage hints.

    If neither path is decisive, default to object properties so the property
    remains visible in the viewer.
    """
    declared = _declared_type_for_property(graph, property_ref)
    if declared is not None:
        return declared

    hint = _property_type_hint_from_usage(graph, property_ref)
    if hint is not None:
        return hint

    return "objectProperties"


def _existing_property_type(
    entities: dict[OntologyEntityType, dict[str, EntityDraft]],
    iri: str,
) -> OntologyEntityType | None:
    """
    Check if the property already exists in one of the entity buckets and return its type if so.
    """
    for entity_type in (
        "objectProperties",
        "dataProperties",
        "annotationProperties",
    ):
        if iri in entities[entity_type]:
            return entity_type
    return None


def _resolve_subproperty_type(
    graph: Graph,
    child: URIRef,
    parent: URIRef,
) -> OntologyEntityType:
    """
    Resolve the bucket for a sub-property edge.

    Declarations win. If declarations are missing, a decisive range hint on
    either side can classify the edge; for example, a parent with
    `rdfs:range xsd:string` makes an undeclared child a data property too.
    """
    return (
        _declared_type_for_property(graph, child)
        or _declared_type_for_property(graph, parent)
        or _property_type_hint_from_usage(graph, child)
        or _property_type_hint_from_usage(graph, parent)
        or "objectProperties"
    )


def _add_relation(
    entities: dict[OntologyEntityType, dict[str, EntityDraft]],
    entity_type: OntologyEntityType,
    child_iri: str,
    parent_iri: str,
) -> None:
    """
    Add a parent-child relation between two entities, ensuring that both entities exist in the `entities` dictionary. If the child and parent IRIs are the same, do nothing.
    """
    child = _ensure_entity(entities, entity_type, child_iri)
    parent = _ensure_entity(entities, entity_type, parent_iri)
    if child_iri == parent_iri:
        return
    child.parents.add(parent_iri)
    parent.children.add(child_iri)


def _extract_annotations(
    graph: Graph,
    entities: dict[OntologyEntityType, dict[str, EntityDraft]],
) -> None:
    """
    Extract rdfs:label and skos:definition annotations for all entities and add them to the corresponding entity drafts.
    """
    for entity_type, bucket in entities.items():
        for draft in bucket.values():
            for label in graph.objects(URIRef(draft.iri), RDFS.label):
                localized = _localized_literal(label)
                if localized is not None and localized not in draft.label:
                    draft.label.append(localized)
            for definition in graph.objects(URIRef(draft.iri), SKOS.definition):
                localized = _localized_literal(definition)
                if localized is not None and localized not in draft.definition:
                    draft.definition.append(localized)


def _normalize_roots(
    entities: dict[OntologyEntityType, dict[str, EntityDraft]],
) -> None:
    """
    Ensure that all entities have at least one parent, and if not, assign them to the appropriate root entity (owl:Thing, ...).
    """
    for entity_type, root_iri in ROOTS.items():
        root = _ensure_entity(entities, entity_type, root_iri)
        for draft in list(entities[entity_type].values()):
            if draft.iri == root_iri or draft.parents:
                continue
            draft.parents.add(root_iri)
            root.children.add(draft.iri)


def _sorted_entities(bucket: dict[str, EntityDraft]) -> list[dict[str, Any]]:
    def sort_key(draft: EntityDraft) -> tuple[str, str]:
        label = draft.label[0]["value"] if draft.label else ""
        return (label.casefold(), draft.iri)

    return [
        {
            "iri": draft.iri,
            "type": draft.type,
            "label": draft.label,
            "definition": draft.definition,
            "parents": sorted(draft.parents),
            "children": sorted(draft.children),
            "domain": sorted(draft.domain),
            "range": sorted(draft.range),
        }
        for draft in sorted(bucket.values(), key=sort_key)
    ]


def build_ontology_viewer_model_from_graph(
    *,
    graph: Graph,
    branch: str,
    version: str,
    ttl_content: str = "",
    ttl_hash: str | None = None,
) -> dict[str, Any]:
    """
    Build a viewer presentation model from an already parsed RDFLib graph.

    This is useful for workflows that need shared parsing behavior before
    building the viewer model, such as merge review snippets that may require
    prefix repair using target ontology context.
    """
    resolved_ttl_hash = ttl_hash or ttl_sha256(ttl_content)
    warnings: list[str] = []
    # set up entity buckets that get populated with the entities of interest, 
    # keyed by IRI
    entities: dict[OntologyEntityType, dict[str, EntityDraft]] = {
        "classes": {},
        "objectProperties": {},
        "dataProperties": {},
        "annotationProperties": {},
    }

    # fill in generic roots
    _ensure_roots(entities)

    # scan graph for explicit RDF type declarations that we are looking for, 
    # and add them as entitydrafts to the appropriate bucket
    for subject in graph.subjects(RDF.type, OWL.Class):
        subject_iri = _iri(subject)
        if subject_iri:
            _ensure_entity(entities, "classes", subject_iri)
    for subject in graph.subjects(RDF.type, RDFS.Class):
        subject_iri = _iri(subject)
        if subject_iri:
            _ensure_entity(entities, "classes", subject_iri)
    for subject in graph.subjects(RDF.type, OWL.ObjectProperty):
        subject_iri = _iri(subject)
        if subject_iri:
            _ensure_entity(entities, "objectProperties", subject_iri)
    for subject in graph.subjects(RDF.type, OWL.DatatypeProperty):
        subject_iri = _iri(subject)
        if subject_iri:
            _ensure_entity(entities, "dataProperties", subject_iri)
    for subject in graph.subjects(RDF.type, OWL.AnnotationProperty):
        subject_iri = _iri(subject)
        if subject_iri:
            _ensure_entity(entities, "annotationProperties", subject_iri)

    # extract subclass and subproperty relations, and add them to the 
    # appropriate entity drafts; i.e. 
    # :Student rdfs:subClassOf :Person creates
    # Student.parents = [Person] and Person.children = [Student]
    for child, parent in graph.subject_objects(RDFS.subClassOf):
        child_iri = _iri(child)
        parent_iri = _iri(parent)
        if child_iri and parent_iri:
            _add_relation(entities, "classes", child_iri, parent_iri)
        elif child_iri:
            warnings.append(
                f"Ignored non-IRI superclass relation target for {child_iri}."
            )

    # infer property type from explicit RDF type declarations, or from usage in the graph and add subproperty relations to the appropriate entity drafts
    for child, parent in graph.subject_objects(RDFS.subPropertyOf):
        child_iri = _iri(child)
        parent_iri = _iri(parent)
        if not child_iri or not parent_iri:
            if child_iri:
                warnings.append(
                    f"Ignored non-IRI super-property relation target for {child_iri}."
                )
            continue
        entity_type = _resolve_subproperty_type(graph, child, parent)
        _add_relation(entities, entity_type, child_iri, parent_iri)

    # Domain/range metadata may appear after a sub-property edge already
    # classified an undeclared property. Reuse that existing bucket first to
    # avoid duplicating the same property under the object-property fallback.
    for property_ref, domain_ref in graph.subject_objects(RDFS.domain):
        property_iri = _iri(property_ref)
        domain_iri = _iri(domain_ref)
        if not property_iri or not domain_iri:
            continue
        entity_type = _existing_property_type(
            entities, property_iri
        ) or _infer_property_type_from_usage(graph, property_ref)
        _ensure_entity(entities, "classes", domain_iri)
        _ensure_entity(entities, entity_type, property_iri).domain.add(domain_iri)

    for property_ref, range_ref in graph.subject_objects(RDFS.range):
        property_iri = _iri(property_ref)
        range_iri = _iri(range_ref)
        if not property_iri or not range_iri:
            continue
        entity_type = _existing_property_type(
            entities, property_iri
        ) or _infer_property_type_from_usage(graph, property_ref)
        if not _range_suggests_data_property(range_iri):
            _ensure_entity(entities, "classes", range_iri)
        _ensure_entity(entities, entity_type, property_iri).range.add(range_iri)

    _extract_annotations(graph, entities)
    _normalize_roots(entities)

    model = {
        "source": {
            "branch": branch,
            "version": version,
            "ttlSha256": resolved_ttl_hash,
            "classification": CLASSIFICATION_EXPLICIT_NORMALIZED,
            "warnings": warnings,
        },
        "entitiesByType": {
            entity_type: _sorted_entities(bucket)
            for entity_type, bucket in entities.items()
        },
    }
    return model


def build_ontology_viewer_model(
    *,
    ttl_content: str,
    branch: str,
    version: str,
) -> dict[str, Any]:
    """
    Parse TTL content, collect ontology entities and their relations (subclass,
    subproperty, domain, range) as well as labels/definitions. Then return a structured
    model with owl:Thing, owl:topObjectProperty, owl:topDataProperty and a synthetic top-level annotation property as roots and the extracted entities as children
    spanning the ontology
    """
    ttl_hash = ttl_sha256(ttl_content) # cache by content hash to avoid re-parsing
    cache_key = ttl_hash
    _prune_viewer_cache()
    cached = VIEWER_CACHE.get(cache_key)
    if cached is not None:
        VIEWER_CACHE.move_to_end(cache_key)
        return {
            **cached,
            "source": {
                **cached["source"],
                "branch": branch,
                "version": version,
            },
        }

    graph = Graph().parse(data=ttl_content, format="turtle")
    model = build_ontology_viewer_model_from_graph(
        graph=graph,
        ttl_content=ttl_content,
        ttl_hash=ttl_hash,
        branch=branch,
        version=version,
    )
    VIEWER_CACHE[cache_key] = {
        **model,
        "source": {
            **model["source"],
            "branch": "",
            "version": "",
        },
    }
    VIEWER_CACHE_TIMESTAMPS[cache_key] = time.monotonic()
    _prune_viewer_cache()
    return model

# Output: ~
#{
#   source: {...},
#   entitiesByType: {
#     classes: [
#       {
#         iri: "http://example.org/ontology#Person",
#         type: "classes",
#         label: [{"value": "Person", "language": "en"}],
#         definition: [{"value": "A human being", "language": "en"}],
#         parents: ["http://example.org/ontology#Mammal"],
#         children: ["http://example.org/ontology#Student"],
#         domain: [],
#         range: [],
#       },...
#     ],
#     objectProperties: [...],
#     dataProperties: [...],
#     annotationProperties: [...]
#   }
# }
