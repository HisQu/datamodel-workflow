"""Pure, indexed RDF subsets of exact frozen modules, including blank-node axioms."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from typing import cast

from ..core.errors import InvalidRequest
from ..rdf import RdfInput, RdfParseError, canonical_rdf_input, parse_rdf, verify_file


@dataclass(frozen=True)
class RdfSelection:
    content: str
    paths: tuple[str, ...]
    total_triples: int
    omitted_triples: int


@dataclass(frozen=True)
class FrozenOntology:
    """Canonical triples and adjacency built once, never a per-term closure cache."""

    triples: tuple[tuple[str, str, str], ...]
    nodes: dict[str, tuple[int, ...]]
    modules: dict[str, tuple[int, ...]]

    def select(
        self,
        *,
        paths: tuple[str, ...] = (),
        iris: tuple[str, ...] = (),
        max_characters: int,
    ) -> RdfSelection:
        if max_characters <= 0 or set(paths) - self.modules.keys():
            raise InvalidRequest(
                "Invalid ontology subset", code="knowledge.subset.invalid"
            )
        if any(f"<{iri}>" not in self.nodes for iri in iris):
            raise InvalidRequest(
                "Unknown ontology term", code="knowledge.subset.unknown_term"
            )
        selected = set(range(len(self.triples))) if not paths and not iris else set()
        for path in paths:
            selected.update(self.modules[path])
        for iri in iris:
            selected.update(self.nodes[f"<{iri}>"])
        pending = list(selected)
        visited: set[str] = set()
        while pending:
            for node in self.triples[pending.pop()]:
                if not node.startswith("_:") or node in visited:
                    continue
                visited.add(node)
                added = set(self.nodes[node]) - selected
                selected.update(added)
                pending.extend(added)
        lines: list[str] = []
        used = 0
        for index in sorted(selected):
            line = " ".join(self.triples[index]) + " .\n"
            if used + len(line) > max_characters:
                break
            lines.append(line)
            used += len(line)
        return RdfSelection(
            "".join(lines),
            tuple(
                path
                for path, indices in self.modules.items()
                if selected.intersection(indices)
            ),
            len(selected),
            len(selected) - len(lines),
        )


def frozen_ontology(
    sources: tuple[RdfInput, ...],
    max_triples: int,
    *,
    bases: Mapping[str, str] | None = None,
) -> FrozenOntology:
    """Verify and parse within existing RDF limits; keep file-scoped blank nodes."""
    by_path: dict[str, set[tuple[str, str, str]]] = {}
    all_triples: set[tuple[str, str, str]] = set()
    for ordinal, source in enumerate(sorted(sources, key=lambda item: item.path)):
        verify_file(source)
        if source.path in by_path:
            raise InvalidRequest(
                "Duplicate ontology module", code="knowledge.subset.duplicate_module"
            )
        canonical = canonical_rdf_input(
            source.path,
            parse_rdf(source, max_triples, public_id=(bases or {}).get(source.path)),
            format="nt",
        )
        triples = {
            cast(
                tuple[str, str, str],
                tuple(
                    f"_:m{ordinal}_{term[2:]}" if term.startswith("_:") else term
                    for term in line.removesuffix(" .").split(" ", 2)
                ),
            )
            for line in canonical.content.decode("utf-8").splitlines()
            if line
        }
        by_path[source.path] = triples
        all_triples.update(triples)
        if len(all_triples) > max_triples:
            raise RdfParseError("combined RDF source modules exceed triple limit")
    ordered = tuple(sorted(all_triples))
    indices = {triple: index for index, triple in enumerate(ordered)}
    adjacency: dict[str, list[int]] = defaultdict(list)
    for index, triple in enumerate(ordered):
        for node in set(triple):
            adjacency[node].append(index)
    return FrozenOntology(
        ordered,
        {node: tuple(values) for node, values in adjacency.items()},
        {
            path: tuple(sorted(indices[triple] for triple in triples))
            for path, triples in by_path.items()
        },
    )
