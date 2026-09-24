"""Build one reviewable Mode A candidate from explicit, owned RDF graph patches.

The self-contained model snippet is never treated as a replacement file. Its
unchanged declarations are references; additions and explicit removals affect
only the selected writable source. Publication remains WP12's responsibility.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Literal

from ontology_merging.patch import PatchPlan
from rdflib import BNode, Graph, URIRef
from rdflib.compare import isomorphic, to_canonical_graph
from rdflib.namespace import OWL, RDF
from rdflib.term import Node

from ..validation.identity import verify_file
from ..validation.models import RdfInput
from ..validation.rdf import parse_rdf
from .stages.modelling import ModelProposal

_MAX_TRIPLES = 100_000
Triple = tuple[Node, Node, Node]


@dataclass(frozen=True)
class CandidateArtifacts:
    """Exact candidate bytes plus derived combined shapes for the WP10 checker."""

    modules: tuple[RdfInput, ...]
    shape_modules: tuple[RdfInput, ...]
    shapes: RdfInput | None
    tbox_patch: PatchPlan
    shape_patch: PatchPlan
    tbox_additions_nt: str
    tbox_removals_nt: str
    shape_additions_nt: str
    shape_removals_nt: str


def _verified_graph(value: RdfInput) -> Graph:
    verify_file(value)
    return parse_rdf(value, _MAX_TRIPLES)


def _parse_proposal(
    path: str, content: str, *, format: Literal["turtle", "nt"]
) -> Graph:
    if not content.strip():
        return Graph()
    raw = content.encode("utf-8")
    return parse_rdf(
        RdfInput(
            path=path,
            content=raw,
            sha256=hashlib.sha256(raw).hexdigest(),
            format=format,
        ),
        _MAX_TRIPLES,
    )


def _source_index(
    sources: tuple[RdfInput, ...], target_path: str, *, allow_new: bool
) -> tuple[Graph, tuple[Graph, ...], int | None]:
    paths = [source.path for source in sources]
    if len(paths) != len(set(paths)):
        raise ValueError("source paths must be unique")
    graphs = tuple(_verified_graph(source) for source in sources)
    index = paths.index(target_path) if target_path in paths else None
    if index is None and not allow_new:
        raise ValueError(f"writable source is absent: {target_path}")
    target = graphs[index] if index is not None else Graph()
    others = tuple(graph for i, graph in enumerate(graphs) if i != index)
    return target, others, index


def _blank_description(
    graph: Graph, root: tuple[URIRef, URIRef, BNode]
) -> tuple[Graph, set[Triple]]:
    description = Graph()
    description.add(root)
    pending = [root[2]]
    seen: set[BNode] = set()
    triples: set[Triple] = {root}
    while pending:
        node = pending.pop()
        if node in seen:
            continue
        seen.add(node)
        for triple in graph.triples((node, None, None)):
            description.add(triple)
            triples.add(triple)
            if isinstance(triple[2], BNode):
                pending.append(triple[2])
    return description, triples


def _same_blank_branch(
    snippet: Graph,
    source: Graph,
    subject: URIRef,
    predicate: URIRef,
    obj: BNode,
) -> bool:
    proposed, _ = _blank_description(snippet, (subject, predicate, obj))
    return any(
        isomorphic(proposed, _blank_description(source, (subject, predicate, old))[0])
        for old in source.objects(subject, predicate)
        if isinstance(old, BNode)
    )


def _plan(
    target: Graph,
    others: tuple[Graph, ...],
    snippet: Graph,
    removals: Graph,
    owned_namespaces: tuple[str, ...],
) -> PatchPlan:
    other_subjects = {
        subject
        for graph in others
        for subject in graph.subjects()
        if isinstance(subject, URIRef)
    }
    target_subjects = {
        subject for subject in target.subjects() if isinstance(subject, URIRef)
    }
    staged_removals: set[Triple] = set()
    for triple in removals:
        subject, _, obj = triple
        if isinstance(subject, BNode) or isinstance(obj, BNode):
            raise ValueError("blank-node removal needs an explicit stable mapping")  # noqa: TRY004
        if triple not in target or subject in other_subjects:
            raise ValueError("removal is absent from or not owned by the selected source")
        if triple in snippet:
            raise ValueError("a triple cannot be both proposed and removed")
        staged_removals.add(triple)

    staged_additions: set[Triple] = set()
    covered_blank_triples: set[Triple] = set()
    for subject, predicate, obj in snippet:
        if not isinstance(subject, URIRef):
            continue
        if not isinstance(predicate, URIRef):
            raise ValueError("RDF predicate must be an IRI")  # noqa: TRY004
        triple = (subject, predicate, obj)
        branch: set[Triple] = {triple}
        if isinstance(obj, BNode):
            _, branch = _blank_description(snippet, (subject, predicate, obj))
            covered_blank_triples.update(
                item for item in branch if isinstance(item[0], BNode)
            )

        if subject in other_subjects:
            unchanged = (
                any(
                    _same_blank_branch(snippet, graph, subject, predicate, obj)
                    for graph in others
                )
                if isinstance(obj, BNode)
                else any(triple in graph for graph in others)
            )
            if not unchanged:
                raise ValueError(f"non-target module term changed: {subject}")
            continue
        if subject not in target_subjects and not str(subject).startswith(
            owned_namespaces
        ):
            raise ValueError(f"new term is outside owned namespaces: {subject}")
        unchanged = (
            _same_blank_branch(snippet, target, subject, predicate, obj)
            if isinstance(obj, BNode)
            else triple in target
        )
        if not unchanged:
            staged_additions.update(branch)

    orphaned = {
        triple
        for triple in snippet
        if isinstance(triple[0], BNode) and triple not in covered_blank_triples
    }
    if orphaned:
        raise ValueError("unanchored blank-node proposal has no owned named subject")
    if staged_additions & staged_removals:
        raise ValueError("a triple cannot be both added and removed")
    if any(
        predicate in {OWL.imports, OWL.versionIRI}
        or (predicate == RDF.type and obj == OWL.Ontology)
        for _, predicate, obj in staged_additions | staged_removals
    ):
        raise ValueError("ontology identity/import declarations require snapshot review")
    return PatchPlan(
        staged_additions=staged_additions,
        staged_removals=staged_removals,
    )


def canonical_rdf_input(
    path: str, graph: Graph, *, format: Literal["turtle", "nt"] = "turtle"
) -> RdfInput:
    # Canonical blank-node labels and sorted N-Triples make identical retries
    # byte-identical. N-Triples syntax is also valid Turtle source content.
    serialized = to_canonical_graph(graph).serialize(format="nt")
    if not isinstance(serialized, str):
        raise ValueError("RDF serializer did not return text")  # noqa: TRY004
    content = "".join(sorted(serialized.splitlines(keepends=True))).encode("utf-8")
    return RdfInput(
        path=path,
        content=content,
        sha256=hashlib.sha256(content).hexdigest(),
        format=format,
    )


def _patch_nt(triples: set[Triple]) -> str:
    graph = Graph()
    for triple in triples:
        graph.add(triple)
    serialized = to_canonical_graph(graph).serialize(format="nt")
    if not isinstance(serialized, str):
        raise ValueError("RDF patch serializer did not return text")  # noqa: TRY004
    return "".join(sorted(serialized.splitlines(keepends=True)))


def _combined_shapes(sources: tuple[RdfInput, ...]) -> RdfInput | None:
    if not sources:
        return None
    combined = Graph()
    for source in sources:
        combined += _verified_graph(source)
        if len(combined) > _MAX_TRIPLES:
            raise ValueError("combined shapes exceed triple limit")
    return canonical_rdf_input("candidate-combined-shapes.ttl", combined)


def candidate_artifacts(
    model: ModelProposal,
    *,
    base_modules: tuple[RdfInput, ...],
    target_module_path: str,
    owned_namespaces: tuple[str, ...],
    shape_modules: tuple[RdfInput, ...] = (),
    target_shapes_path: str | None = None,
) -> CandidateArtifacts:
    """Compose a candidate without mutating input bytes or approving a patch.

    Only the selected module and selected shape file may change. A missing
    declaration in the snippet never removes a source triple. The returned
    combined shapes are a derived checker input, not a writable source file.
    """
    if not owned_namespaces or any(
        not namespace.endswith(("/", "#")) for namespace in owned_namespaces
    ):
        raise ValueError("owned namespaces must be explicit IRI prefixes")
    target, others, index = _source_index(
        base_modules, target_module_path, allow_new=False
    )
    assert index is not None
    snippet = _parse_proposal("proposed-tbox.ttl", model.tbox, format="turtle")
    removals = _parse_proposal(
        "proposed-tbox-removals.nt", model.tbox_removals_nt, format="nt"
    )
    tbox_patch = _plan(target, others, snippet, removals, owned_namespaces)
    candidate_modules = list(base_modules)
    if tbox_patch.has_changes():
        candidate_modules[index] = canonical_rdf_input(
            target_module_path,
            tbox_patch.apply_to_copy(target),
            format=base_modules[index].format,
        )

    if target_shapes_path is None:
        if model.shapes.strip() or model.shape_removals_nt.strip():
            raise ValueError("shape changes need an explicit writable shape path")
        if shape_modules:
            for source in shape_modules:
                _verified_graph(source)
        shape_patch = PatchPlan()
        candidate_shape_modules = shape_modules
    else:
        shape_target, shape_others, shape_index = _source_index(
            shape_modules, target_shapes_path, allow_new=True
        )
        shape_snippet = _parse_proposal(
            "proposed-shapes.ttl", model.shapes, format="turtle"
        )
        shape_removals = _parse_proposal(
            "proposed-shape-removals.nt", model.shape_removals_nt, format="nt"
        )
        shape_patch = _plan(
            shape_target,
            shape_others,
            shape_snippet,
            shape_removals,
            owned_namespaces,
        )
        candidate_shape_list = list(shape_modules)
        if shape_index is None:
            if shape_patch.has_changes():
                candidate_shape_list.append(
                    canonical_rdf_input(
                        target_shapes_path,
                        shape_patch.apply_to_copy(shape_target),
                    )
                )
        elif shape_patch.has_changes():
            candidate_shape_list[shape_index] = canonical_rdf_input(
                target_shapes_path,
                shape_patch.apply_to_copy(shape_target),
                format=shape_modules[shape_index].format,
            )
        candidate_shape_modules = tuple(candidate_shape_list)

    return CandidateArtifacts(
        modules=tuple(candidate_modules),
        shape_modules=tuple(candidate_shape_modules),
        shapes=_combined_shapes(tuple(candidate_shape_modules)),
        tbox_patch=tbox_patch,
        shape_patch=shape_patch,
        tbox_additions_nt=_patch_nt(tbox_patch.staged_additions),
        tbox_removals_nt=_patch_nt(tbox_patch.staged_removals),
        shape_additions_nt=_patch_nt(shape_patch.staged_additions),
        shape_removals_nt=_patch_nt(shape_patch.staged_removals),
    )
