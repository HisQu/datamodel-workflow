"""Pure, indexed RDF subsets of exact frozen modules, including blank-node axioms."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal, Self, cast
from urllib.parse import urlsplit

from pydantic import Field, model_validator

from ..core.models import FrozenModel
from ..core.text_references import TextSha256
from ..core.content_hash import utf8_sha256

from ..core.errors import InvalidRequest
from ..rdf import graphs
from datamodel_workflow.datamodel.snapshots.models import ManifestModule
from datamodel_workflow.datamodel.views.rdf import CorePreviewError
from .config import KnowledgeConfig


def select_snapshot_source_role(
    module: ManifestModule, knowledge: KnowledgeConfig | None
) -> str:
    """Classify exact snapshot source ownership using the authored knowledge policy."""
    if knowledge is None:
        return "unclassified"
    owner = next(
        (item for item in knowledge.modules if item.module_id == module.module_id), None
    )
    if owner is None:
        return "imported"
    if (owner.ontology_iri, owner.repository, owner.path) != (
        module.ontology_iri,
        module.tbox.repository,
        module.tbox.path,
    ):
        raise CorePreviewError(
            f"configured ownership differs from snapshot: {module.module_id}"
        )
    return "owned"


class OntologyPartReference(FrozenModel):
    """The union of whole selected modules and explicit class/property/term slices."""

    revision: Literal["run"] | TextSha256 = "run"
    modules: tuple[str, ...] = ()
    iris: tuple[str, ...] = ()

    @model_validator(mode="after")
    def explicit_members(self) -> Self:
        if not self.modules and not self.iris:
            raise ValueError("An ontology reference needs a module or term selection")
        if any(not value or value != value.strip() for value in self.modules):
            raise ValueError("Ontology module identities must be nonempty and trimmed")
        if len(set(self.modules)) != len(self.modules) or len(set(self.iris)) != len(
            self.iris
        ):
            raise ValueError("Ontology reference members must be distinct")
        if any(
            not urlsplit(iri).scheme
            or any(
                character.isspace() or character in '<>"{}|^`\\' for character in iri
            )
            for iri in self.iris
        ):
            raise ValueError("Ontology terms must be absolute IRIs")
        return self


class ResolvedOntologyPart(FrozenModel):
    rule: OntologyPartReference
    closure_sha256: TextSha256
    content: str
    sha256: TextSha256
    source_hashes: dict[str, TextSha256]
    total_triples: int = Field(ge=0)

    @model_validator(mode="after")
    def exact_bytes(self) -> Self:
        if self.sha256 != utf8_sha256(self.content):
            raise ValueError("Ontology reference differs from its frozen content hash")
        return self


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
    sources: tuple[graphs.RdfInput, ...],
    max_triples: int,
    *,
    bases: Mapping[str, str] | None = None,
) -> FrozenOntology:
    """Verify and parse within existing RDF limits; keep file-scoped blank nodes."""
    by_path: dict[str, set[tuple[str, str, str]]] = {}
    all_triples: set[tuple[str, str, str]] = set()
    for ordinal, source in enumerate(sorted(sources, key=lambda item: item.path)):
        graphs.verify_file(source)
        if source.path in by_path:
            raise InvalidRequest(
                "Duplicate ontology module", code="knowledge.subset.duplicate_module"
            )
        canonical = graphs.canonical_rdf_input(
            source.path,
            graphs.parse_rdf(
                source, max_triples, public_id=(bases or {}).get(source.path)
            ),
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
            raise graphs.RdfParseError(
                "combined RDF source modules exceed triple limit"
            )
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
