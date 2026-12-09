"""How one item changed between two versions, and what that means. Pure.

`change_reasons` reads both versions of an item and names each way it changed. Two
judgements share those reasons, so they can never disagree:

- `change_class` is ADR-0028-D2's kind of change, which decides who may merge;
- `version_bump` is ADR-0033-D3's proposed bump (built provisionally, awaiting acceptance):
  patch when the class is `editorial`; minor when something was only added, or the method
  may have changed (a prompt, a step's method, a tool's code); major when something was
  removed or renamed, a signature changed, an input became required, or an input or output
  changed kind.

Each kind's own fields are judged in `process_reasons`; what each reason weighs is in
`reasons`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.content.conflicts.model import TermChangeKind
from dmw.content.conflicts.term_changes import module_term_changes
from dmw.content.process.artifacts import ArtifactContent
from dmw.content.process.bindings import BINDINGS_SCHEMA
from dmw.content.process.definition_files import parse_definition
from dmw.content.process.lifecycle import LifecycleState
from dmw.content.process.skills import SkillContent
from dmw.content.process.steps import StepContent
from dmw.content.project.competency_question_files import parse_competency_question
from dmw.content.project.derivation_rule_files import parse_derivation_rule
from dmw.content.project.few_shot_example_files import parse_few_shot_example
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.rdf.canonical_graphs import canonical_graph
from dmw.content.rdf.terms import (
    DASH_NAMESPACE,
    RDF_TYPE,
    RDFS_NAMESPACE,
    SHACL_NAMESPACE,
    SKOS_NAMESPACE,
    Iri,
)
from dmw.content.rdf.triple_diff import diff_graphs
from dmw.content.versions.process_reasons import process_reasons
from dmw.content.versions.reasons import ChangeReason
from dmw.content.versions.semantic_versions import VersionBump, largest_bump
from dmw.kernel.config import ChangeKind

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.content.process.definition_files import ProcessContent
    from dmw.content.project.rdf_item_files import RdfItemCodec, StoredRdfItem
    from dmw.content.rdf.canonical_graphs import CanonicalGraph
    from dmw.content.rdf.ports import RdfSyntax
    from dmw.content.rdf.terms import RdfTriple


_CLASS_ORDER: Final = (
    ChangeKind.EDITORIAL,
    ChangeKind.PROCESS,
    ChangeKind.DATA_MODEL,
    ChangeKind.EXECUTABLE,
    ChangeKind.GOVERNANCE,
)
"""ADR-0028-D2: an item's class is the highest that applies."""

_ANNOTATION_PREDICATES: Final = frozenset(
    {
        Iri(f"{RDFS_NAMESPACE}label"),
        Iri(f"{RDFS_NAMESPACE}comment"),
        Iri("http://purl.org/dc/terms/description"),
        Iri("http://purl.obolibrary.org/obo/IAO_0000115"),
        *(
            Iri(f"{SKOS_NAMESPACE}{name}")
            for name in (
                "prefLabel",
                "altLabel",
                "hiddenLabel",
                "note",
                "definition",
                "scopeNote",
                "editorialNote",
                "historyNote",
                "changeNote",
                "example",
            )
        ),
    }
)
"""ADR-0028-D2's annotation triples: labels, comments, SKOS labels and notes, descriptions."""

_DISPLAY_HINTS: Final = frozenset(
    {
        *(Iri(f"{SHACL_NAMESPACE}{name}") for name in ("name", "description", "order", "group")),
        *(Iri(f"{DASH_NAMESPACE}{name}") for name in ("viewer", "editor")),
    }
)
"""ADR-0028-D2's display hints in a shapes graph (amended 28 Oct): SHACL's non-validating
characteristics and DASH's viewers and editors, which validators ignore."""
_SHACL_PROPERTY_GROUP: Final = Iri(f"{SHACL_NAMESPACE}PropertyGroup")

_TERM_REASONS: Final[Mapping[TermChangeKind, ChangeReason]] = {
    TermChangeKind.ADDED: ChangeReason.TERMS_ADDED,
    TermChangeKind.REMOVED: ChangeReason.TERMS_REMOVED,
    TermChangeKind.RENAMED: ChangeReason.TERMS_RENAMED,
    TermChangeKind.SIGNATURE_CHANGED: ChangeReason.TERM_SIGNATURES_CHANGED,
    TermChangeKind.HIERARCHY_CHANGED: ChangeReason.TERM_HIERARCHY_CHANGED,
    TermChangeKind.LABEL_CHANGED: ChangeReason.EDITORIAL,
    TermChangeKind.DEFINITION_CHANGED: ChangeReason.EDITORIAL,
    TermChangeKind.OTHER_CHANGED: ChangeReason.STATEMENTS_CHANGED,
}
_STRUCTURAL_TERM_CHANGES: Final = frozenset(
    {
        TermChangeKind.ADDED,
        TermChangeKind.REMOVED,
        TermChangeKind.RENAMED,
        TermChangeKind.SIGNATURE_CHANGED,
    }
)
_EDITORIAL_FIELDS: Final = frozenset({"name", "description"})


@dataclass(frozen=True, slots=True)
class BumpProposal:
    """What DMW proposes for one changed subject, and why (ADR-0033 D3)."""

    bump: VersionBump
    reasons: tuple[ChangeReason, ...]
    """Largest bump first, then by name."""

    @property
    def may_change_method(self) -> bool:
        return any(reason.may_change_method for reason in self.reasons)


def change_reasons(
    kind: ProjectItemKind, base: bytes, head: bytes, *, rdf: RdfItemCodec
) -> frozenset[ChangeReason]:
    """Each way the item changed from `base` to `head`; empty if nothing that counts did."""
    if kind.is_rdf_graph:
        return _rdf_reasons(kind, rdf.parse(base), rdf.parse(head), rdf.syntax)
    if kind is ProjectItemKind.COMPETENCY_QUESTION:
        before = parse_competency_question(base).content.model_dump()
        after = parse_competency_question(head).content.model_dump()
        return frozenset({ChangeReason.CONTENT_CHANGED}) if before != after else frozenset()
    if kind is ProjectItemKind.FEW_SHOT_EXAMPLE:
        return _field_reasons(
            parse_few_shot_example(base).content.model_dump(),
            parse_few_shot_example(head).content.model_dump(),
        )
    if kind is ProjectItemKind.DERIVATION_RULE:
        return _field_reasons(
            parse_derivation_rule(base).content.model_dump(),
            parse_derivation_rule(head).content.model_dump(),
        )
    return _definition_reasons(parse_definition(base).content, parse_definition(head).content)


def change_class(
    kind: ProjectItemKind, base: bytes | None, head: bytes | None, *, rdf: RdfItemCodec
) -> ChangeKind:
    """ADR-0028-D2's class of one touched item. An added or removed item is never
    editorial. The kind's class is read from both sides, so a skill that stops being
    executable or an artifact that stops being a bindings item keeps that class; an
    editorial change of an ontology or process item stays editorial."""
    kind_class = highest_change_class(
        *(_kind_class(kind, side) for side in (base, head) if side is not None)
    )
    if base is None or head is None:
        return kind_class
    return _class_of(kind_class, change_reasons(kind, base, head, rdf=rdf))


def highest_change_class(first: ChangeKind, *more: ChangeKind) -> ChangeKind:
    """ADR-0028-D2: of several classes that apply, the highest."""
    return max((first, *more), key=_CLASS_ORDER.index)


def version_bump(
    kind: ProjectItemKind, base: bytes, head: bytes, *, rdf: RdfItemCodec
) -> BumpProposal:
    """ADR-0033-D3's proposal for a modified item: patch when its class is editorial,
    otherwise the largest bump of its reasons, minor if none names one."""
    reasons = change_reasons(kind, base, head, rdf=rdf)
    if _class_of(_kind_class(kind, head), reasons) is ChangeKind.EDITORIAL:
        return BumpProposal(VersionBump.PATCH, (ChangeReason.EDITORIAL,))
    counted = reasons - {ChangeReason.EDITORIAL} or frozenset({ChangeReason.CONTENT_CHANGED})
    return proposal_of(counted)


def proposal_of(reasons: frozenset[ChangeReason]) -> BumpProposal:
    """The largest bump of `reasons`, with the reasons in display order."""
    ordered = tuple(sorted(reasons, key=lambda reason: (-reason.bump.size, reason.value)))
    bump = largest_bump(tuple(reason.bump for reason in ordered)) or VersionBump.PATCH
    return BumpProposal(bump, ordered)


def _class_of(kind_class: ChangeKind, reasons: frozenset[ChangeReason]) -> ChangeKind:
    if reasons <= {ChangeReason.EDITORIAL} and kind_class in {
        ChangeKind.PROCESS,
        ChangeKind.DATA_MODEL,
    }:
        return ChangeKind.EDITORIAL
    classes = {kind_class}
    if ChangeReason.LABEL_TERMS_CHANGED in reasons:
        classes.add(ChangeKind.DATA_MODEL)
    if reasons & {ChangeReason.LIFECYCLE_CHANGED, ChangeReason.RETIRED}:
        classes.add(ChangeKind.GOVERNANCE)
    return highest_change_class(*classes)


def _kind_class(kind: ProjectItemKind, content: bytes | None) -> ChangeKind:
    """The class a non-editorial change of this kind has (ADR-0028-D2's table)."""
    if kind is ProjectItemKind.TOOL:
        return ChangeKind.EXECUTABLE
    if kind is ProjectItemKind.ARTIFACT and content is not None:
        artifact = parse_definition(content).content
        if isinstance(artifact, ArtifactContent) and artifact.schema_name == BINDINGS_SCHEMA:
            return ChangeKind.GOVERNANCE
    if kind is ProjectItemKind.SKILL and content is not None:
        skill = parse_definition(content).content
        if isinstance(skill, SkillContent) and any(
            not str(bundled.path).lower().endswith((".md", ".markdown")) for bundled in skill.files
        ):
            return ChangeKind.EXECUTABLE
    if kind in {
        ProjectItemKind.ONTOLOGY_MODULE,
        ProjectItemKind.SHAPES,
        ProjectItemKind.COMPETENCY_QUESTION,
        ProjectItemKind.DERIVATION_RULE,
    }:
        return ChangeKind.DATA_MODEL
    return ChangeKind.PROCESS


def _rdf_reasons(
    kind: ProjectItemKind, base: StoredRdfItem, head: StoredRdfItem, syntax: RdfSyntax
) -> frozenset[ChangeReason]:
    if kind is ProjectItemKind.SHAPES and (
        base.header.inference,
        base.header.graph,
        base.header.recorded_shapes,
    ) != (head.header.inference, head.header.graph, head.header.recorded_shapes):
        # A shapes item's headers decide what it checks, as its triples do.
        return frozenset({ChangeReason.SHAPES_CHANGED})
    reasons = _triple_reasons(kind, base, head, syntax)
    if kind is ProjectItemKind.ONTOLOGY_MODULE and base.header.graph != head.header.graph:
        # The module now extends the other model (ADR-0029 V-c).
        return reasons | {ChangeReason.GRAPH_CHANGED}
    return reasons


def _triple_reasons(
    kind: ProjectItemKind, base: StoredRdfItem, head: StoredRdfItem, syntax: RdfSyntax
) -> frozenset[ChangeReason]:
    diff = diff_graphs(base.graph, head.graph)
    if diff.is_empty:
        renamed = base.header.name != head.header.name
        return frozenset({ChangeReason.EDITORIAL}) if renamed else frozenset()
    changed = (*diff.added_triples, *diff.removed_triples)
    if kind is ProjectItemKind.SHAPES:
        if _constraints(base.graph, syntax) == _constraints(head.graph, syntax):
            return frozenset({ChangeReason.EDITORIAL})
        shapes_at_base = {t.subject for t in base.graph.triples if isinstance(t.subject, Iri)}
        tightened = bool(diff.removed_triples) or any(
            triple.subject in shapes_at_base for triple in diff.added_triples
        )
        return frozenset({ChangeReason.SHAPES_CHANGED if tightened else ChangeReason.SHAPES_ADDED})
    term_kinds = {
        kind
        for change in module_term_changes(base.header.item_id, base.graph, head.graph)
        for kind in change.kinds
    }
    annotations_only = all(triple.predicate in _ANNOTATION_PREDICATES for triple in changed)
    if annotations_only and not term_kinds & _STRUCTURAL_TERM_CHANGES:
        return frozenset({ChangeReason.EDITORIAL})
    reasons = {_TERM_REASONS[term_kind] for term_kind in term_kinds}
    if not annotations_only and reasons <= {ChangeReason.EDITORIAL}:
        # A statement no term covers (the ontology header's version) is no annotation.
        reasons.add(ChangeReason.STATEMENTS_CHANGED)
    return frozenset(reasons)


def _constraints(graph: CanonicalGraph, syntax: RdfSyntax) -> CanonicalGraph:
    """A shapes graph without its display triples, labelled again. A hint inside an anonymous
    shape relabels its whole component, so the triple diff alone can't tell."""
    return canonical_graph(
        (triple for triple in graph.triples if not _is_display_triple(triple)), syntax
    )


def _is_display_triple(triple: RdfTriple) -> bool:
    """An annotation, a display hint or a property group's declaration: a shapes triple no
    validator reads (ADR-0028-D2, amended 28 Oct)."""
    return (
        triple.predicate in _ANNOTATION_PREDICATES
        or triple.predicate in _DISPLAY_HINTS
        or (triple.predicate == RDF_TYPE and triple.object == _SHACL_PROPERTY_GROUP)
    )


def _field_reasons(
    before: Mapping[str, object], after: Mapping[str, object]
) -> frozenset[ChangeReason]:
    changed = {field for field in {*before, *after} if before.get(field) != after.get(field)}
    if not changed:
        return frozenset()
    if changed <= _EDITORIAL_FIELDS:
        return frozenset({ChangeReason.EDITORIAL})
    return frozenset({ChangeReason.CONTENT_CHANGED})


def _definition_reasons(before: ProcessContent, after: ProcessContent) -> frozenset[ChangeReason]:
    old = _fields(before)
    new = _fields(after)
    changed = {field for field in {*old, *new} if old.get(field) != new.get(field)}
    reasons: set[ChangeReason] = set()
    if "lifecycle" in changed:
        lifecycle = new.get("lifecycle")
        state = lifecycle.get("state") if isinstance(lifecycle, dict) else None
        retired = state in {LifecycleState.RETIRED.value, LifecycleState.WITHDRAWN.value}
        reasons.add(ChangeReason.RETIRED if retired else ChangeReason.LIFECYCLE_CHANGED)
    if changed & _EDITORIAL_FIELDS:
        reasons.add(ChangeReason.EDITORIAL)
    rest = changed - _EDITORIAL_FIELDS - {"lifecycle"}
    if rest:
        reasons |= process_reasons(before, after, rest)
    return frozenset(reasons)


def _fields(content: ProcessContent) -> dict[str, object]:
    """Top-level fields of a definition; a step's are its definition's."""
    if isinstance(content, StepContent):
        return content.definition.model_dump()
    return content.model_dump(exclude={"kind"})
