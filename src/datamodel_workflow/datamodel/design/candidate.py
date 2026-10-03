"""Build one reviewable Mode A candidate from explicit, owned RDF graph patches.

The self-contained model snippet is never treated as a replacement file. Its
unchanged declarations are references; additions and explicit removals affect
only the selected writable source. This builder grants no publication authority.
"""

from __future__ import annotations

from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    stored_data_errors,
)

import hashlib
from dataclasses import dataclass
from typing import Literal

from ontology_merging.patch import PatchPlan
from ontology_merging.apply import apply_patch
from ontology_merging.model import OntologyDocument, OntologyDocumentPart
from rdflib import BNode, Graph, URIRef
from rdflib.compare import isomorphic
from rdflib.namespace import OWL, RDF
from rdflib.term import Node

from datamodel_workflow.rdf.graphs import (
    canonical_rdf_input,
    combined_rdf_input,
    declared_terms,
    is_schema_axiom_predicate,
    parse_rdf,
    verify_file,
)
from datamodel_workflow.datamodel.validation.models import RdfInput
from datamodel_workflow.datamodel.design.artifacts import SHACLProposal, TBoxProposal
from datamodel_workflow.datamodel.design.proposals import ModelProposal

_MAX_TRIPLES = 100_000
Triple = tuple[Node, Node, Node]
# The candidate contract permits one previously authorized writable graph.
# Durable patches store its triples, while source files retain path/hash identity.
CANDIDATE_TARGET_DOCUMENT_ID = "candidate-target"


def candidate_patch_plan(additions: set[Triple], removals: set[Triple]) -> PatchPlan:
    """Bind live and restored candidate triples to their single logical target."""
    return PatchPlan(
        staged_additions_by_document={CANDIDATE_TARGET_DOCUMENT_ID: additions}
        if additions
        else {},
        staged_removals_by_document={CANDIDATE_TARGET_DOCUMENT_ID: removals}
        if removals
        else {},
    )


def _apply_target_patch(patch: PatchPlan, target: Graph) -> Graph:
    """Apply an owned candidate patch to a copy of the selected graph only."""
    changed_documents = set(patch.staged_additions_by_document) | set(
        patch.staged_removals_by_document
    )
    if not changed_documents <= {CANDIDATE_TARGET_DOCUMENT_ID}:
        raise IntegrityViolation(
            "candidate patch must address only its selected target"
        )
    document = OntologyDocument.from_parts(
        (
            OntologyDocumentPart(
                document_id=CANDIDATE_TARGET_DOCUMENT_ID,
                graph=target,
            ),
        )
    )
    result_graphs: dict[str, Graph] = apply_patch(
        target_document=document, patch_plan=patch
    ).graphs
    return result_graphs[CANDIDATE_TARGET_DOCUMENT_ID]


@dataclass(frozen=True)
class CandidateArtifacts:
    """Exact source bytes plus combined shapes for the shared offline checker."""

    modules: tuple[RdfInput, ...]
    shape_modules: tuple[RdfInput, ...]
    shapes: RdfInput | None
    tbox_patch: PatchPlan
    shape_patch: PatchPlan
    tbox_additions_nt: str
    tbox_removals_nt: str
    shape_additions_nt: str
    shape_removals_nt: str


@dataclass(frozen=True)
class TBoxCandidate:
    modules: tuple[RdfInput, ...]
    patch: PatchPlan
    additions_nt: str
    removals_nt: str


@dataclass(frozen=True)
class ShapeCandidate:
    shape_modules: tuple[RdfInput, ...]
    shapes: RdfInput | None
    patch: PatchPlan
    additions_nt: str
    removals_nt: str


def _verified_graph(value: RdfInput, max_triples: int = _MAX_TRIPLES) -> Graph:
    with stored_data_errors():
        verify_file(value)
        return parse_rdf(value, max_triples)


def _parse_proposal(
    path: str,
    content: str,
    *,
    format: Literal["turtle", "nt"],
    max_triples: int = _MAX_TRIPLES,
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
        max_triples,
    )


def _source_index(
    sources: tuple[RdfInput, ...],
    target_path: str,
    *,
    allow_new: bool,
    max_triples: int = _MAX_TRIPLES,
) -> tuple[Graph, tuple[Graph, ...], int | None]:
    paths = [source.path for source in sources]
    if len(paths) != len(set(paths)):
        raise IntegrityViolation("source paths must be unique")
    graphs = tuple(_verified_graph(source, max_triples) for source in sources)
    index = paths.index(target_path) if target_path in paths else None
    if index is None and not allow_new:
        raise IntegrityViolation(f"writable source is absent: {target_path}")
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


def _owned_removals(
    target: Graph,
    snippet: Graph,
    removals: Graph,
    other_subjects: set[URIRef],
) -> set[Triple]:
    """Accept only explicit stable triples owned by this writable source."""
    staged_removals: set[Triple] = set()
    for triple in removals:
        subject, _, obj = triple
        if isinstance(subject, BNode) or isinstance(obj, BNode):
            raise InvalidRequest(
                "blank-node removal needs an explicit stable mapping",
                code="candidate.blank_node_removal",
            )
        if triple not in target or subject in other_subjects:
            raise InvalidRequest(
                "removal is absent from or not owned by the selected source",
                code="candidate.removal_not_owned",
            )
        if triple in snippet:
            raise InvalidRequest(
                "a triple cannot be both proposed and removed",
                code="candidate.proposed_removal_overlap",
            )
        staged_removals.add(triple)

    return staged_removals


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
    staged_removals = _owned_removals(target, snippet, removals, other_subjects)

    staged_additions: set[Triple] = set()
    covered_blank_triples: set[Triple] = set()
    for subject, predicate, obj in snippet:
        if not isinstance(subject, URIRef):
            continue
        if not isinstance(predicate, URIRef):
            raise InvalidRequest(
                "RDF predicate must be an IRI", code="candidate.predicate_not_iri"
            )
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
                raise InvalidRequest(
                    f"non-target module term changed: {subject}",
                    code="candidate.non_target_term_changed",
                )
            continue
        if subject not in target_subjects and not str(subject).startswith(
            owned_namespaces
        ):
            raise InvalidRequest(
                f"new term is outside owned namespaces: {subject}",
                code="candidate.term_not_owned",
            )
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
        raise InvalidRequest(
            "unanchored blank-node proposal has no owned named subject",
            code="candidate.unanchored_blank_node",
        )
    if staged_additions & staged_removals:
        raise InvalidRequest(
            "a triple cannot be both added and removed",
            code="candidate.addition_removal_overlap",
        )
    if any(
        predicate in {OWL.imports, OWL.versionIRI}
        or (predicate == RDF.type and obj == OWL.Ontology)
        for _, predicate, obj in staged_additions | staged_removals
    ):
        raise InvalidRequest(
            "ontology identity/import declarations require snapshot review",
            code="candidate.ontology_identity_change",
        )
    return candidate_patch_plan(staged_additions, staged_removals)


def _patch_nt(triples: set[Triple]) -> str:
    graph = Graph()
    for triple in triples:
        graph.add(triple)
    return canonical_rdf_input(
        "@candidate/patch.nt", graph, format="nt"
    ).content.decode("utf-8")


def _combined_shapes(
    sources: tuple[RdfInput, ...], max_triples: int = _MAX_TRIPLES
) -> RdfInput | None:
    if not sources:
        return None
    return combined_rdf_input(
        "candidate-combined-shapes.ttl",
        sources,
        max_triples=max_triples,
    )


def candidate_tbox(
    proposal: TBoxProposal,
    *,
    base_modules: tuple[RdfInput, ...],
    target_module_path: str,
    owned_namespaces: tuple[str, ...],
    schema_term_mode: Literal["extend_owned", "existing_only"] = "extend_owned",
    max_triples: int = _MAX_TRIPLES,
) -> TBoxCandidate:
    """Build an owned ontology patch without implying ABox or shape validity."""
    if not owned_namespaces or any(
        not namespace.endswith(("/", "#")) for namespace in owned_namespaces
    ):
        raise InvalidRequest(
            "owned namespaces must be explicit IRI prefixes",
            code="candidate.owned_namespace_invalid",
        )
    target, others, index = _source_index(
        base_modules,
        target_module_path,
        allow_new=False,
        max_triples=max_triples,
    )
    assert index is not None
    snippet = _parse_proposal(
        "proposed-tbox.ttl", proposal.tbox, format="turtle", max_triples=max_triples
    )
    removals = _parse_proposal(
        "proposed-tbox-removals.nt",
        proposal.tbox_removals_nt,
        format="nt",
        max_triples=max_triples,
    )
    tbox_patch = _plan(target, others, snippet, removals, owned_namespaces)
    candidate_graph = (
        _apply_target_patch(tbox_patch, target) if tbox_patch.has_changes() else target
    )
    if schema_term_mode == "existing_only":
        base_terms = set().union(
            *(declared_terms(graph) for graph in (target, *others))
        )
        new_terms = declared_terms(candidate_graph) - base_terms
        # A class/property can appear as the subject of a schema axiom without
        # an rdf:type declaration. Do not let that evade the pinned vocabulary.
        new_terms.update(
            str(subject)
            for subject, predicate, obj in tbox_patch.all_staged_additions()
            if isinstance(subject, URIRef)
            and str(subject) not in base_terms
            and (
                is_schema_axiom_predicate(predicate)
                or (predicate == RDF.type and obj == OWL.Restriction)
            )
        )
        if new_terms:
            raise InvalidRequest(
                "existing-only schema policy forbids new schema term: "
                + ", ".join(sorted(new_terms)),
                code="candidate.schema_extension_forbidden",
            )
    candidate_modules = list(base_modules)
    if tbox_patch.has_changes():
        candidate_modules[index] = canonical_rdf_input(
            target_module_path,
            candidate_graph,
            format=base_modules[index].format,
        )

    return TBoxCandidate(
        tuple(candidate_modules),
        tbox_patch,
        _patch_nt(tbox_patch.all_staged_additions()),
        _patch_nt(tbox_patch.all_staged_removals()),
    )


def candidate_shapes(
    proposal: SHACLProposal,
    *,
    shape_modules: tuple[RdfInput, ...],
    target_shapes_path: str | None,
    owned_namespaces: tuple[str, ...],
    max_triples: int = _MAX_TRIPLES,
) -> ShapeCandidate:
    """Build an owned shape patch; the combined graph is derived checker input."""
    if not owned_namespaces or any(
        not namespace.endswith(("/", "#")) for namespace in owned_namespaces
    ):
        raise InvalidRequest(
            "owned namespaces must be explicit IRI prefixes",
            code="candidate.owned_namespace_invalid",
        )
    if target_shapes_path is None:
        if proposal.shapes.strip() or proposal.shape_removals_nt.strip():
            raise InvalidRequest(
                "shape changes need an explicit writable shape path",
                code="candidate.shape_target_required",
            )
        for source in shape_modules:
            _verified_graph(source, max_triples)
        return ShapeCandidate(
            shape_modules,
            _combined_shapes(shape_modules, max_triples),
            PatchPlan(),
            "",
            "",
        )
    shape_target, shape_others, shape_index = _source_index(
        shape_modules,
        target_shapes_path,
        allow_new=True,
        max_triples=max_triples,
    )
    shape_snippet = _parse_proposal(
        "proposed-shapes.ttl",
        proposal.shapes,
        format="turtle",
        max_triples=max_triples,
    )
    shape_removals = _parse_proposal(
        "proposed-shape-removals.nt",
        proposal.shape_removals_nt,
        format="nt",
        max_triples=max_triples,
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
                    _apply_target_patch(shape_patch, shape_target),
                )
            )
    elif shape_patch.has_changes():
        candidate_shape_list[shape_index] = canonical_rdf_input(
            target_shapes_path,
            _apply_target_patch(shape_patch, shape_target),
            format=shape_modules[shape_index].format,
        )
    candidate_shape_modules = tuple(candidate_shape_list)
    return ShapeCandidate(
        candidate_shape_modules,
        _combined_shapes(candidate_shape_modules, max_triples),
        shape_patch,
        _patch_nt(shape_patch.all_staged_additions()),
        _patch_nt(shape_patch.all_staged_removals()),
    )


def candidate_artifacts(
    model: ModelProposal,
    *,
    base_modules: tuple[RdfInput, ...],
    target_module_path: str,
    owned_namespaces: tuple[str, ...],
    shape_modules: tuple[RdfInput, ...] = (),
    target_shapes_path: str | None = None,
    schema_term_mode: Literal["extend_owned", "existing_only"] = "extend_owned",
    max_triples: int = _MAX_TRIPLES,
) -> CandidateArtifacts:
    """Compose exact owned RDF patches without mutating pinned input bytes."""
    tbox = candidate_tbox(
        TBoxProposal(
            summary=model.summary,
            tbox=model.tbox,
            tbox_removals_nt=model.tbox_removals_nt,
        ),
        base_modules=base_modules,
        target_module_path=target_module_path,
        owned_namespaces=owned_namespaces,
        schema_term_mode=schema_term_mode,
        max_triples=max_triples,
    )
    shapes = candidate_shapes(
        SHACLProposal(
            summary=model.summary,
            shapes=model.shapes,
            shape_removals_nt=model.shape_removals_nt,
        ),
        shape_modules=shape_modules,
        target_shapes_path=target_shapes_path,
        owned_namespaces=owned_namespaces,
        max_triples=max_triples,
    )

    return CandidateArtifacts(
        modules=tbox.modules,
        shape_modules=shapes.shape_modules,
        shapes=shapes.shapes,
        tbox_patch=tbox.patch,
        shape_patch=shapes.patch,
        tbox_additions_nt=tbox.additions_nt,
        tbox_removals_nt=tbox.removals_nt,
        shape_additions_nt=shapes.additions_nt,
        shape_removals_nt=shapes.removals_nt,
    )
