"""Canonical RDF files shared by downloads and immutable graph replacement.

Blank nodes retain their RDF node kind and receive deterministic graph-scoped
labels after RDFLib's canonical labeling. Distinct source graphs cannot
accidentally share blank nodes in the combined N-Quads file.
The manifest describes the accepted internal validation dataset; it makes no
claim about conformance of an unrelated live destination dataset.
"""

import hashlib
import json
from io import BytesIO
from importlib.metadata import version
from zipfile import ZIP_STORED, ZipFile, ZipInfo
from collections.abc import Mapping, Sequence

from rdflib import BNode, Dataset, Graph, URIRef
from rdflib.compare import to_canonical_graph
from rdflib.term import Node

from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.core.errors import IntegrityViolation, stored_data_errors
from ..rdf.graphs import RdfInput, parse_rdf, verify_file
from .models import ExportGraph, ExportPackage, GraphDescriptor


def immutable_graph(
    role: str,
    source: RdfInput,
    *,
    identity: Mapping[str, object],
    max_triples: int,
) -> ExportGraph:
    """Name one exact accepted artifact without a mutable document graph alias."""
    with stored_data_errors():
        verify_file(source)
        parsed = parse_rdf(source, max_triples)
    canonical = to_canonical_graph(parsed)
    canonical_content = _sorted_content(canonical, "nt")
    graph_iri = "urn:dmw:export:graph:" + json_sha256(
        {
            "identity": dict(identity),
            "role": role,
            "canonical_sha256": hashlib.sha256(canonical_content).hexdigest(),
        }
    )

    def scoped_blank(node: Node) -> Node:
        if isinstance(node, BNode):
            return BNode("g" + json_sha256((graph_iri, str(node))))
        return node

    graph = Graph()
    for subject, predicate, obj in canonical:
        graph.add((scoped_blank(subject), scoped_blank(predicate), scoped_blank(obj)))
    content = _sorted_content(graph, "nt")
    dataset = Dataset()
    target = dataset.graph(URIRef(graph_iri))
    for triple in graph:
        target.add(triple)
    nquads = _sorted_content(dataset, "nquads")
    return ExportGraph(
        GraphDescriptor(
            role=role,
            graph_iri=graph_iri,
            path=source.path,
            source_sha256=source.sha256,
            sha256=hashlib.sha256(content).hexdigest(),
            triples=len(graph),
        ),
        content,
        nquads,
    )


def _sorted_content(graph: Graph, format: str) -> bytes:
    serialized = graph.serialize(format=format)
    return "".join(
        sorted(line + "\n" for line in serialized.splitlines() if line)
    ).encode("utf-8")


def export_package(
    graphs: Sequence[ExportGraph],
    *,
    facts: Mapping[str, object],
) -> ExportPackage:
    """Deterministic manifest and sorted N-Quads; NT graph files are valid Turtle."""
    ordered = tuple(sorted(graphs, key=lambda item: item.descriptor.graph_iri))
    if not ordered or len({g.descriptor.graph_iri for g in ordered}) != len(ordered):
        raise IntegrityViolation(
            "export package needs distinct nonempty graph identities"
        )
    for graph in ordered:
        if hashlib.sha256(graph.content).hexdigest() != graph.descriptor.sha256:
            raise IntegrityViolation("export graph content differs from its descriptor")
    nquads = b"".join(
        sorted(
            line + b"\n"
            for graph in ordered
            for line in graph.nquads.splitlines()
            if line
        )
    )
    nq_hash = hashlib.sha256(nquads).hexdigest()
    manifest = json.dumps(
        {
            "schema_version": 1,
            "blank_node_policy": "rdflib-canonical-graph-scoped-label-v1",
            "rdflib_version": version("rdflib"),
            "mode": "immutable_graphs",
            "live_dataset_conformance": False,
            "facts": dict(facts),
            "nquads_sha256": nq_hash,
            "graphs": [
                {
                    **item.descriptor.model_dump(mode="json"),
                    "archive_file": f"graphs/{index:04d}.nt",
                }
                for index, item in enumerate(ordered)
            ],
        },
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")
    return ExportPackage(
        ordered, manifest, hashlib.sha256(manifest).hexdigest(), nquads, nq_hash
    )


def export_archive(package: ExportPackage) -> bytes:
    """A reproducible download without caller-controlled filesystem paths."""
    files = [("manifest.json", package.manifest), ("dataset.nq", package.nquads)]
    files.extend(
        (f"graphs/{index:04d}.nt", graph.content)
        for index, graph in enumerate(package.graphs)
    )
    buffer = BytesIO()
    with ZipFile(buffer, "w", compression=ZIP_STORED) as archive:
        for path, content in files:
            entry = ZipInfo(path, date_time=(1980, 1, 1, 0, 0, 0))
            entry.compress_type = ZIP_STORED
            entry.external_attr = 0o600 << 16
            archive.writestr(entry, content)
    return buffer.getvalue()
