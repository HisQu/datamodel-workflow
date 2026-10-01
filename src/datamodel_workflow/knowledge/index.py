"""Pure, source-aware RDF term index over a pinned import closure graph."""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from collections.abc import Mapping

from rdflib import Graph, Literal, URIRef
from rdflib.namespace import OWL, RDF, RDFS

from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.core.errors import IntegrityViolation
from .config import KnowledgeConfig, ModuleOwnership


@dataclass(frozen=True)
class Term:
    iri: str
    label: str
    definition: str | None
    examples: tuple[str, ...]
    kind: str
    module_id: str | None
    source_repository: str | None
    source_path: str | None

    @property
    def owned(self) -> bool:
        return self.module_id is not None


@dataclass(frozen=True)
class KnowledgeIndex:
    terms: Mapping[str, Term]
    neighbors: Mapping[str, tuple[tuple[str, str], ...]]
    relations: Mapping[str, tuple[tuple[str, str], ...]]
    config: KnowledgeConfig
    closure_sha256: str
    identity_sha256: str


def _local_name(iri: str) -> str:
    return iri.rsplit("#", 1)[-1].rsplit("/", 1)[-1] or iri


def _literal(graph: Graph, subject: URIRef, predicates: tuple[str, ...]) -> str | None:
    for predicate in predicates:
        values = sorted(
            (
                value
                for value in graph.objects(subject, URIRef(predicate))
                if isinstance(value, Literal)
            ),
            key=lambda value: (value.language or "", str(value)),
        )
        if values:
            return str(values[0])
    return None


def _closure_and_ownership(
    module_graphs: Mapping[str, Graph],
    modules: Mapping[str, ModuleOwnership],
    declaration_predicates: set[str],
    term_types: set[str],
) -> tuple[Graph, dict[str, ModuleOwnership]]:
    """Merge the closure while attributing declarations only to their exact own source."""
    declared_by: dict[str, ModuleOwnership] = {}
    graph = Graph()
    for module_id, source_graph in sorted(module_graphs.items()):
        graph += source_graph
        module = modules.get(module_id)
        if module is None:
            continue
        for subject, predicate, obj in source_graph:
            if not isinstance(subject, URIRef):
                continue
            iri = str(subject)
            if not any(
                iri.startswith(namespace) for namespace in module.owned_namespaces
            ):
                continue
            predicate_iri = str(predicate)
            declaration = predicate_iri in declaration_predicates or (
                predicate == RDF.type
                and isinstance(obj, URIRef)
                and str(obj) in term_types
            )
            if declaration:
                prior = declared_by.setdefault(iri, module)
                if prior.module_id != module_id:
                    raise IntegrityViolation(
                        f"term {iri} is declared by both {prior.module_id} and {module_id}"
                    )
    return graph, declared_by


def build_index(
    module_graphs: Mapping[str, Graph],
    *,
    config: KnowledgeConfig,
    closure_sha256: str,
) -> KnowledgeIndex:
    """Index named RDF terms with ownership from their exact declaring source."""
    if len(closure_sha256) != 64 or any(
        char not in "0123456789abcdef" for char in closure_sha256
    ):
        raise IntegrityViolation("closure_sha256 must be lowercase SHA-256")
    modules = {module.module_id: module for module in config.modules}
    if not set(modules) <= set(module_graphs):
        raise IntegrityViolation("source graph missing for a configured own module")
    label_predicates = set(config.label_predicates)
    definition_predicates = set(config.definition_predicates)
    example_predicates = set(config.example_predicates)
    edge_predicates = set(config.edge_predicates)
    term_types = set(config.term_types)
    identifiers: set[str] = set()
    property_iris: set[str] = set()
    adjacency: dict[str, set[tuple[str, str]]] = {}
    directed: dict[str, set[tuple[str, str]]] = {}
    graph, declared_by = _closure_and_ownership(
        module_graphs,
        modules,
        label_predicates | definition_predicates | example_predicates | edge_predicates,
        term_types,
    )
    for subject, predicate, obj in graph:
        if not isinstance(subject, URIRef):
            continue
        subject_iri, predicate_iri = str(subject), str(predicate)
        if predicate == RDF.type and isinstance(obj, URIRef) and str(obj) in term_types:
            identifiers.add(subject_iri)
        if (
            predicate_iri
            in label_predicates | definition_predicates | example_predicates
        ):
            identifiers.add(subject_iri)
        if predicate_iri in edge_predicates and isinstance(obj, URIRef):
            identifiers.update((subject_iri, str(obj)))
            adjacency.setdefault(subject_iri, set()).add((str(obj), predicate_iri))
            adjacency.setdefault(str(obj), set()).add((subject_iri, predicate_iri))
            directed.setdefault(subject_iri, set()).add((str(obj), predicate_iri))
        if predicate_iri in declared_by:
            identifiers.add(predicate_iri)
            property_iris.add(predicate_iri)

    terms: dict[str, Term] = {}
    for iri in sorted(identifiers):
        reference = URIRef(iri)
        owner = declared_by.get(iri)
        kinds = {
            str(obj)
            for obj in graph.objects(reference, RDF.type)
            if isinstance(obj, URIRef)
        }
        kind = (
            "class"
            if kinds & {str(OWL.Class), str(RDFS.Class)}
            else "property"
            if iri in property_iris or kinds & term_types
            else "term"
        )
        examples = tuple(
            sorted(
                {
                    str(value)
                    for predicate in config.example_predicates
                    for value in graph.objects(reference, URIRef(predicate))
                    if isinstance(value, Literal)
                }
            )
        )
        terms[iri] = Term(
            iri=iri,
            label=_literal(graph, reference, config.label_predicates)
            or _local_name(iri),
            definition=_literal(graph, reference, config.definition_predicates),
            examples=examples,
            kind=kind,
            module_id=owner.module_id if owner else None,
            source_repository=owner.repository if owner else None,
            source_path=owner.path if owner else None,
        )
    neighbors = {
        iri: tuple(
            sorted(
                (target, predicate) for target, predicate in adjacent if target in terms
            )
        )
        for iri, adjacent in adjacency.items()
        if iri in terms
    }
    relations = {
        iri: tuple(
            sorted(
                (target, predicate) for target, predicate in edges if target in terms
            )
        )
        for iri, edges in directed.items()
        if iri in terms
    }
    identity_payload = {
        "closure_sha256": closure_sha256,
        "config": config.model_dump(mode="json"),
        "terms": [term.__dict__ for term in terms.values()],
        "neighbors": {iri: list(edges) for iri, edges in sorted(neighbors.items())},
        "relations": {iri: list(edges) for iri, edges in sorted(relations.items())},
    }
    identity = json_sha256(identity_payload)
    return KnowledgeIndex(
        terms=MappingProxyType(terms),
        neighbors=MappingProxyType(neighbors),
        relations=MappingProxyType(relations),
        config=config,
        closure_sha256=closure_sha256,
        identity_sha256=identity,
    )
