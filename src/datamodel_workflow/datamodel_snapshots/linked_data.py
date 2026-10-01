"""Read-only discovery of exact external RDF definitions for a frozen closure."""

from __future__ import annotations

from datamodel_workflow.core.execution import BoundedExecutor

import hashlib
import json
import time
from collections import deque
from collections.abc import Callable, Collection, Mapping
from dataclasses import asdict, dataclass, replace
from typing import Literal
from urllib.parse import urldefrag, urlsplit

from rdflib import Graph, URIRef
from rdflib.namespace import OWL, RDF, RDFS, SH, XSD


from ..rdf import canonical_rdf_input, declared_terms, schema_references
from .http_rdf import HttpRdfResponse, LinkedDataRetrievalError


@dataclass(frozen=True)
class LinkedDataPolicy:
    enabled: bool = False
    max_documents: int = 24
    max_total_bytes: int = 8_000_000
    max_document_bytes: int = 2_000_000
    max_triples: int = 100_000
    max_depth: int = 3
    timeout_seconds: float = 8.0
    max_redirects: int = 8
    max_attempts: int = 48
    max_total_seconds: float = 90.0
    refresh_seconds: int = 3600
    document_sources: tuple[tuple[str, str], ...] = ()

    def __post_init__(self) -> None:
        if (
            self.max_documents < 1
            or self.max_total_bytes < 1
            or self.max_document_bytes < 1
            or self.max_triples < 1
            or self.max_depth < 0
            or self.timeout_seconds <= 0
            or self.max_redirects < 0
            or self.max_attempts < 1
            or self.max_total_seconds <= 0
            or self.refresh_seconds < 0
        ):
            raise ValueError(
                "Linked Data bounds must be positive (depth and redirects may be zero)"
            )
        sources = self.document_sources
        if isinstance(sources, Mapping):
            sources = tuple(sources.items())
        if not isinstance(sources, (tuple, list)):
            raise ValueError(
                "document_sources must map document IRIs to retrieval URLs"
            )
        entries: list[tuple[str, str]] = []
        for entry in sources:
            if not isinstance(entry, (tuple, list)) or len(entry) != 2:
                raise ValueError(
                    "document_sources entries must pair a document IRI and retrieval URL"
                )
            document_iri, retrieval_url = entry
            if not isinstance(document_iri, str) or not isinstance(retrieval_url, str):
                raise ValueError("document_sources entries must contain URL strings")
            for url in (document_iri, retrieval_url):
                parts = urlsplit(url)
                if (
                    url != url.strip()
                    or any(character.isspace() for character in url)
                    or parts.scheme not in {"http", "https"}
                    or not parts.hostname
                    or parts.username
                    or parts.password
                    or parts.fragment
                ):
                    raise ValueError(
                        "document_sources require anonymous HTTP(S) document URLs"
                    )
            entries.append((document_iri, retrieval_url))
        if len({document_iri for document_iri, _ in entries}) != len(entries):
            raise ValueError("document_sources document IRIs must be distinct")
        object.__setattr__(self, "document_sources", tuple(sorted(entries)))

    def recorded_policy(self) -> dict[str, bool | int | float | dict[str, str]]:
        """Serialize source selection only when configured to preserve old closure identities."""
        result = asdict(self)
        if self.document_sources:
            result["document_sources"] = dict(self.document_sources)
        else:
            result.pop("document_sources")
        return result


@dataclass(frozen=True)
class LinkedDataDocument:
    requested_url: str
    final_url: str
    media_type: str
    rdf_format: str
    raw: bytes
    raw_sha256: str
    canonical_turtle: bytes
    canonical_sha256: str
    ontology_iris: tuple[str, ...]


@dataclass(frozen=True)
class LinkedDataResolution:
    iri: str
    kind: Literal["term", "import"]
    status: Literal["resolved", "unresolved", "retrieval_failed", "unsupported"]
    document_sha256: str | None
    detail: str


@dataclass(frozen=True)
class LinkedDataDiscovery:
    documents: tuple[LinkedDataDocument, ...]
    resolutions: tuple[LinkedDataResolution, ...]


def _parse_linked_rdf(
    raw: bytes,
    rdf_format: str,
    base_url: str,
    max_triples: int,
) -> tuple[bytes, tuple[str, ...]]:
    if rdf_format == "xml":
        # RDF/XML commonly uses a local DTD for namespace abbreviations.
        # Keep those, but disable external general/parameter entities in
        # RDFLib's SAX parser so file and network entity URLs cannot load.
        from xml.sax.handler import feature_external_ges, feature_external_pes
        from xml.sax.xmlreader import XMLReader

        from rdflib.parser import InputSource
        from rdflib.plugins.parsers import rdfxml

        create_parser = rdfxml.create_parser

        def safe_parser(target: InputSource, store: Graph) -> XMLReader:
            parser = create_parser(target, store)
            parser.setFeature(feature_external_ges, False)
            parser.setFeature(feature_external_pes, False)
            return parser

        rdfxml.create_parser = safe_parser
    if rdf_format == "json-ld":

        def unsafe_context(value: object) -> bool:
            if isinstance(value, dict):
                return any(
                    key == "@import"
                    or (
                        key == "@context"
                        and (not isinstance(item, dict) or unsafe_context(item))
                    )
                    or unsafe_context(item)
                    for key, item in value.items()
                )
            if isinstance(value, list):
                return any(unsafe_context(item) for item in value)
            return False

        if unsafe_context(json.loads(raw)):
            raise ValueError("remote or imported JSON-LD contexts are not accepted")
    graph = Graph().parse(data=raw, format=rdf_format, publicID=base_url)
    if len(graph) > max_triples:
        raise ValueError("RDF document exceeds triple limit")
    canonical = canonical_rdf_input(base_url, graph).content
    ontology_iris = tuple(
        sorted(
            str(s)
            for s in graph.subjects(RDF.type, OWL.Ontology)
            if isinstance(s, URIRef)
        )
    )
    return canonical, ontology_iris


def canonicalize_linked_document(
    response: HttpRdfResponse,
    policy: LinkedDataPolicy,
    *,
    bounded_executor: BoundedExecutor,
) -> LinkedDataDocument:
    """Re-derive canonical RDF from exact cached bytes without network access."""
    if len(response.raw) > policy.max_document_bytes:
        raise LinkedDataRetrievalError("RDF document exceeds byte limit")
    try:
        canonical, ontology_iris = bounded_executor(
            _parse_linked_rdf,
            (response.raw, response.rdf_format, response.final_url, policy.max_triples),
            seconds=policy.timeout_seconds,
            label="Linked Data RDF parsing",
        )
    except ValueError as error:
        raise LinkedDataRetrievalError(
            f"RDF parsing failed: {str(error)[:500]}"
        ) from error
    if len(canonical) > policy.max_document_bytes:
        raise LinkedDataRetrievalError("canonical RDF document exceeds byte limit")
    return LinkedDataDocument(
        response.requested_url,
        response.final_url,
        response.media_type,
        response.rdf_format,
        response.raw,
        hashlib.sha256(response.raw).hexdigest(),
        canonical,
        hashlib.sha256(canonical).hexdigest(),
        ontology_iris,
    )


def _is_http_iri(iri: str) -> bool:
    parts = urlsplit(iri)
    return parts.scheme in {"http", "https"} and bool(parts.netloc)


def _imports(graph: Graph) -> set[str]:
    return {
        str(iri) for iri in graph.objects(None, OWL.imports) if isinstance(iri, URIRef)
    }


def _term_urls(iri: str, graphs: Collection[Graph]) -> tuple[str, ...]:
    defined_by = sorted(
        str(value)
        for graph in graphs
        for value in graph.objects(URIRef(iri), RDFS.isDefinedBy)
        if isinstance(value, URIRef) and _is_http_iri(str(value))
    )
    return tuple(dict.fromkeys(urldefrag(value).url for value in (*defined_by, iri)))


def _linked_fetcher(
    policy: LinkedDataPolicy,
    reader: Callable[[str, LinkedDataPolicy], HttpRdfResponse],
    documents: dict[tuple[str, str], LinkedDataDocument],
    graphs: dict[tuple[str, str], Graph],
    attempted: dict[str, tuple[str, str] | None],
    deadline: float,
    *,
    bounded_executor: BoundedExecutor,
) -> Callable[[str], tuple[LinkedDataDocument | None, str]]:
    """One retrieval session owns the cumulative byte/triple counters."""
    total_bytes = 0
    total_triples = 0

    document_sources = dict(policy.document_sources)

    def fetch(url: str) -> tuple[LinkedDataDocument | None, str]:
        nonlocal total_bytes, total_triples
        retrieval_url = document_sources.get(url, url)
        if retrieval_url in attempted:
            identity = attempted[retrieval_url]
            return documents.get(
                identity
            ) if identity else None, "previous retrieval failed" if not identity else ""
        if len(documents) >= policy.max_documents:
            return None, "Linked Data document limit reached"
        if len(attempted) >= policy.max_attempts:
            return None, "Linked Data retrieval attempt limit reached"
        if time.monotonic() >= deadline:
            return None, "Linked Data discovery deadline reached"
        try:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise LinkedDataRetrievalError("Linked Data discovery deadline reached")
            bounded_policy = replace(
                policy,
                timeout_seconds=min(policy.timeout_seconds, remaining),
                max_total_seconds=remaining,
            )
            response = reader(retrieval_url, bounded_policy)
            doc = canonicalize_linked_document(
                response, bounded_policy, bounded_executor=bounded_executor
            )
            if (
                total_bytes + len(doc.raw) + len(doc.canonical_turtle)
                > policy.max_total_bytes
            ):
                raise LinkedDataRetrievalError("Linked Data total byte limit reached")
            graph = Graph().parse(data=doc.canonical_turtle, format="nt")
            if total_triples + len(graph) > policy.max_triples:
                raise LinkedDataRetrievalError("Linked Data total triple limit reached")
            if any(
                prior.final_url == doc.final_url and prior.raw_sha256 != doc.raw_sha256
                for prior in documents.values()
            ):
                raise LinkedDataRetrievalError(
                    "same final URL returned conflicting RDF bytes"
                )
        except (LinkedDataRetrievalError, TimeoutError, ValueError) as exc:
            attempted[retrieval_url] = None
            return None, str(exc)[:500]
        identity = (doc.canonical_sha256, doc.final_url)
        attempted[retrieval_url] = identity
        if identity not in documents:
            documents[identity] = doc
            total_bytes += len(doc.raw) + len(doc.canonical_turtle)
            total_triples += len(graph)
            graphs[identity] = graph
        return documents[identity], ""

    return fetch


def _existing_document(
    documents: Mapping[tuple[str, str], LinkedDataDocument],
    graphs: Mapping[tuple[str, str], Graph],
    kind: Literal["term", "import"],
    canonical: str,
) -> LinkedDataDocument | None:
    return next(
        (
            doc
            for identity, doc in documents.items()
            if _declares_reference(doc, graphs[identity], kind, canonical)
        ),
        None,
    )


def _repair_resolutions(
    resolutions: dict[tuple[Literal["term", "import"], str], LinkedDataResolution],
    import_map: Mapping[str, str],
    documents: Mapping[tuple[str, str], LinkedDataDocument],
    graphs: Mapping[tuple[str, str], Graph],
) -> None:
    # A later explicit import can supply a term first reported missing locally.
    for key, record in tuple(resolutions.items()):
        if record.status == "resolved":
            continue
        kind, iri = key
        canonical = import_map.get(iri, iri) if kind == "import" else iri
        found = _existing_document(documents, graphs, kind, canonical)
        if found is not None:
            resolutions[key] = LinkedDataResolution(
                iri,
                kind,
                "resolved",
                found.canonical_sha256,
                "exact IRI declared in discovered dependency",
            )


def _enqueue_dependencies(
    graph: Graph,
    iri: str,
    kind: Literal["term", "import"],
    depth: int,
    builtin: tuple[str, ...],
    pending: deque[tuple[str, Literal["term", "import"], int]],
    candidates: list[str],
) -> None:
    for imported in sorted(_imports(graph)):
        pending.appendleft((imported, "import", depth + 1))
    for term in sorted(schema_references(graph, Graph()) - declared_terms(graph)):
        if _is_http_iri(term) and not term.startswith(builtin):
            pending.append((term, "term", depth + 1))
    if kind == "term":
        for alternate in _term_urls(iri, (graph,)):
            if alternate not in candidates:
                candidates.append(alternate)


def _declares_reference(
    doc: LinkedDataDocument,
    graph: Graph,
    kind: Literal["term", "import"],
    canonical: str,
) -> bool:
    return (
        canonical in doc.ontology_iris
        if kind == "import"
        else canonical in declared_terms(graph)
    )


def _known_resolution(
    iri: str,
    kind: Literal["term", "import"],
    canonical: str,
    depth: int,
    policy: LinkedDataPolicy,
    documents: Mapping[tuple[str, str], LinkedDataDocument],
    graphs: Mapping[tuple[str, str], Graph],
) -> LinkedDataResolution | None:
    if depth > policy.max_depth:
        return LinkedDataResolution(
            iri, kind, "unresolved", None, "discovery depth limit reached"
        )
    if not _is_http_iri(canonical):
        return LinkedDataResolution(
            iri, kind, "unsupported", None, "IRI is not HTTP(S)"
        )
    existing = _existing_document(documents, graphs, kind, canonical)
    if existing is not None:
        return LinkedDataResolution(
            iri, kind, "resolved", existing.canonical_sha256, "exact IRI declared"
        )
    return None


def discover_linked_data(
    root_graph: Graph,
    *,
    owned_ontology_iris: Collection[str],
    import_map: Mapping[str, str],
    policy: LinkedDataPolicy,
    reader: Callable[[str, LinkedDataPolicy], HttpRdfResponse],
    bounded_executor: BoundedExecutor,
) -> LinkedDataDiscovery:
    """Discover external definitions; never mutate owned graphs or infer imports from prefixes.

    Unresolved terms remain diagnostic. Callers must reject unresolved explicit
    owl:imports before treating a snapshot as complete.
    """
    if not policy.enabled:
        return LinkedDataDiscovery((), ())
    owned = set(owned_ontology_iris)
    declared = declared_terms(root_graph)
    builtin = tuple(map(str, (RDF, RDFS, OWL, SH, XSD)))
    terms = sorted(
        term
        for term in schema_references(root_graph, Graph())
        if term not in declared and not term.startswith(builtin) and _is_http_iri(term)
    )
    pending: deque[tuple[str, Literal["term", "import"], int]] = deque(
        (iri, "import", 0) for iri in sorted(_imports(root_graph))
    )
    pending.extend((iri, "term", 0) for iri in terms)
    documents: dict[tuple[str, str], LinkedDataDocument] = {}
    graphs: dict[tuple[str, str], Graph] = {}
    attempted: dict[str, tuple[str, str] | None] = {}
    resolutions: dict[tuple[Literal["term", "import"], str], LinkedDataResolution] = {}
    deadline = time.monotonic() + policy.max_total_seconds
    fetch = _linked_fetcher(
        policy,
        reader,
        documents,
        graphs,
        attempted,
        deadline,
        bounded_executor=bounded_executor,
    )

    while pending:
        if time.monotonic() >= deadline:
            for remaining_iri, remaining_kind, _ in pending:
                resolutions.setdefault(
                    (remaining_kind, remaining_iri),
                    LinkedDataResolution(
                        remaining_iri,
                        remaining_kind,
                        "retrieval_failed",
                        None,
                        "Linked Data discovery deadline reached",
                    ),
                )
            break
        iri, kind, depth = pending.popleft()
        key = (kind, iri)
        if key in resolutions:
            continue
        canonical = import_map.get(iri, iri) if kind == "import" else iri
        if kind == "import" and canonical in owned:
            continue
        known = _known_resolution(
            iri, kind, canonical, depth, policy, documents, graphs
        )
        if known is not None:
            resolutions[key] = known
            continue
        candidates = (
            [urldefrag(canonical).url]
            if kind == "import"
            else list(_term_urls(iri, (root_graph, *graphs.values())))
        )
        found: LinkedDataDocument | None = None
        problem = "exact IRI not declared in retrieved RDF"
        for url in candidates:
            doc, reason = fetch(url)
            if doc is None:
                problem = reason
                continue
            graph = graphs[(doc.canonical_sha256, doc.final_url)]
            _enqueue_dependencies(graph, iri, kind, depth, builtin, pending, candidates)
            if _declares_reference(doc, graph, kind, canonical):
                found = doc
                break
        if found is None:
            status: Literal["retrieval_failed", "unresolved"] = (
                "retrieval_failed"
                if problem != "exact IRI not declared in retrieved RDF"
                else "unresolved"
            )
            resolutions[key] = LinkedDataResolution(iri, kind, status, None, problem)
        else:
            resolutions[key] = LinkedDataResolution(
                iri, kind, "resolved", found.canonical_sha256, "exact IRI declared"
            )

    _repair_resolutions(resolutions, import_map, documents, graphs)

    return LinkedDataDiscovery(
        tuple(
            sorted(documents.values(), key=lambda doc: (doc.final_url, doc.raw_sha256))
        ),
        tuple(sorted(resolutions.values(), key=lambda item: (item.kind, item.iri))),
    )
