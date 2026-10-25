"""Explicit named-graph reads for one immutable release, including result provenance."""

from dataclasses import dataclass

from rdflib import DCTERMS, PROV, Dataset, URIRef


@dataclass(frozen=True)
class ReleaseScope:
    publication: str
    graphs: tuple[str, ...]

    def pattern(self, body: str, graph: str = "?releaseGraph") -> str:
        # The release's own membership list selects the graphs: constant query size,
        # one source of truth, and no fallback to QLever's union default graph.
        members = f"<{self.publication}> <{DCTERMS.hasPart}> {graph}"
        return f"GRAPH <{self.publication}> {{ {members} }} GRAPH {graph} {{ {body} }}"

    def provenance_query(self) -> str:
        assertion = self.pattern("?? ?property ?value .", "?assertion")
        provenance = self.pattern(
            f"?assertion <{PROV.has_provenance}> ?provenance ; "
            f"<{DCTERMS.source}> ?result ; <{PROV.generatedAtTime}> ?when ; "
            f"<{PROV.wasGeneratedBy}> ?activity . "
            f"?activity <{PROV.wasAssociatedWith}> ?who .",
            "?provenance",
        )
        return (
            f"SELECT DISTINCT ?who ?result ?when WHERE {{ {assertion} {provenance} }} "
            "ORDER BY ?when ?result ?who"
        )

    def missing_provenance(self, data: Dataset) -> list[str]:
        return sorted(
            {
                str(provenance)
                for graph in data.graphs()
                for result, provenance in graph.subject_objects(PROV.has_provenance)
                if str(result) in self.graphs and str(provenance) not in self.graphs
            }
        )


def release_scope(data: Dataset, publication: str) -> ReleaseScope:
    members = set(data.graph(URIRef(publication)).objects(URIRef(publication), DCTERMS.hasPart))
    if not members:
        raise ValueError("Configured release must list its named graphs with dcterms:hasPart")
    if any(not isinstance(member, URIRef) for member in members):
        raise ValueError("Release dcterms:hasPart members must be graph IRIs")
    return ReleaseScope(publication, tuple(sorted(str(member) for member in members)))
