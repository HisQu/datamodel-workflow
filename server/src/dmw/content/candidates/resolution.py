"""`term_resolution_edits`: the edits that resolve one candidate proposal, as one commit
(curation-ui.md CU-6). Pure: the service reads the items and commits the edits.

- **Keep new**: no edit, or the new term becomes a narrower term of the target, or moves
  into another ontology module (v1's add with its target document).
- **Merge into the target**: the new term's declaration goes; each of its other
  statements follows the field choice of its predicate (add, replace, skip); every use of
  its IRI in the change set's own items is rewritten to the target's: ontology modules,
  shapes, example output graphs, competency-question SPARQL and label-list term links.
- **Drop new**: every statement that names the new term goes from the change set's own
  RDF items, and its label-list links go. A competency question of the change set that
  asks about the term refuses the drop: its query needs a term (merge, or edit it).

Uses outside the change set cannot name a term it adds; the conflict check reports any
other change set's uses once this one is merged. Statements removed without a
replacement are listed in the report (v1 only counted them).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final

from dmw.content.candidates.model import (
    FieldAction,
    FieldChoice,
    ResolutionKind,
    ResolutionReport,
    RewrittenItem,
)
from dmw.content.candidates.statements import Statement, statements, triples_of
from dmw.content.ontology.model_graph import (
    LABEL_PREDICATES,
    RDFS_SUBCLASS_OF,
    RDFS_SUBPROPERTY_OF,
)
from dmw.content.process.selectors import OntologyTermKind
from dmw.content.project.edit_operations import ReplaceItem
from dmw.content.project.item_contents import (
    CompetencyQuestionContent,
    FewShotExampleContent,
)
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.rdf.canonical_graphs import CanonicalGraph
from dmw.content.rdf.sparql_terms import rewritten_sparql, sparql_terms
from dmw.content.rdf.terms import RDF_TYPE, SKOS_NAMESPACE, Iri, Literal, RdfTriple, n_triples_line
from dmw.content.rdf.turtle_writer import turtle_text
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.content.candidates.model import ResolutionRequest
    from dmw.content.ontology.model_graph import OntologyTerm
    from dmw.content.process.label_lists import LabelListContent
    from dmw.content.project.edit_operations import ItemEdit
    from dmw.content.project.item_contents import OntologyModuleContent, ShapesContent
    from dmw.kernel.ids import ItemId
    from dmw.kernel.refs import GitObjectId

SKOS_ALT_LABEL: Final = Iri(f"{SKOS_NAMESPACE}altLabel")
_NARROWER_PREDICATE: Final = {
    OntologyTermKind.CLASS: RDFS_SUBCLASS_OF,
    OntologyTermKind.OBJECT_PROPERTY: RDFS_SUBPROPERTY_OF,
    OntologyTermKind.DATATYPE_PROPERTY: RDFS_SUBPROPERTY_OF,
    OntologyTermKind.ANNOTATION_PROPERTY: RDFS_SUBPROPERTY_OF,
}


@dataclass(frozen=True, slots=True)
class RdfItemState:
    """An ontology module, shapes graph or few-shot example at the head, with its triples
    (an example's are its output graph's)."""

    item_id: ItemId
    kind: ProjectItemKind
    name: str
    blob: GitObjectId
    content: OntologyModuleContent | ShapesContent | FewShotExampleContent
    triples: frozenset[RdfTriple]
    prefixes: Mapping[str, str]
    in_change_set: bool


@dataclass(frozen=True, slots=True)
class TextItemState:
    """A competency question or label list the change set touches."""

    item_id: ItemId
    name: str
    blob: GitObjectId
    content: CompetencyQuestionContent | LabelListContent


@dataclass(frozen=True, slots=True)
class FieldDefaults:
    by_predicate: Mapping[str, FieldAction]
    other: FieldAction

    def of(self, predicate: str) -> FieldAction:
        return self.by_predicate.get(predicate, self.other)


@dataclass(frozen=True, slots=True)
class ResolutionInputs:
    term: OntologyTerm
    target: OntologyTerm
    rdf_items: tuple[RdfItemState, ...]
    """Every ontology module at the head, and the change set's shapes and examples."""
    text_items: tuple[TextItemState, ...]
    field_defaults: FieldDefaults
    maximum_listed_triples: int


@dataclass(frozen=True, slots=True)
class ResolutionPlan:
    edits: tuple[ItemEdit, ...]
    report: ResolutionReport


@dataclass(slots=True)
class _ItemWork:
    item: RdfItemState
    kept: list[Statement]
    added: list[Statement] = field(default_factory=list)
    uses: int = 0

    def triples(self) -> frozenset[RdfTriple]:
        return triples_of([*self.kept, *self.added])


def require_compatible(term: OntologyTerm, target: OntologyTerm) -> None:
    """A merge target must be of the same kind (v1 refactor `merge/decisions.py`: a class
    onto a class, an object property onto an object property). v1 also allowed object
    onto datatype properties; v2 does not, since OWL keeps the two apart."""
    if term.kind is not target.kind:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            f"Incompatible kinds: a {term.kind.value} cannot merge into a {target.kind.value}.",
            details={
                "field": "target",
                "term_kind": term.kind.value,
                "target_kind": target.kind.value,
            },
        )


def term_resolution_edits(inputs: ResolutionInputs, request: ResolutionRequest) -> ResolutionPlan:
    match request.kind:
        case ResolutionKind.KEEP_NEW:
            return _keep_new(inputs, request)
        case ResolutionKind.MERGE_INTO:
            return _merge_into(inputs, request)
        case ResolutionKind.DROP_NEW:
            return _drop_new(inputs)


def _keep_new(inputs: ResolutionInputs, request: ResolutionRequest) -> ResolutionPlan:
    """Keep the term; with `module`, move its statements there (v1's add with a target
    document); with `narrower`, link it under the target in the module it ends up in."""
    term = inputs.term
    works = _works(inputs)
    home = _work_of(works, term.module.item_id)
    if request.module is not None and request.module != term.module.item_id:
        destination = works.get(request.module)
        if destination is None or destination.item.kind is not ProjectItemKind.ONTOLOGY_MODULE:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "The new term can only move into an ontology module of the project.",
                details={"field": "module", "item_id": str(request.module)},
            )
        for work in _own(works):
            if work is not destination and work.item.kind is ProjectItemKind.ONTOLOGY_MODULE:
                destination.added.extend(part for part in work.kept if term.iri in part.subjects)
                work.kept = [part for part in work.kept if term.iri not in part.subjects]
        home = destination
    if request.narrower:
        require_compatible(term, inputs.target)
        predicate = _NARROWER_PREDICATE.get(term.kind)
        if predicate is None:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "Only classes and properties can be narrower terms.",
                details={"field": "narrower", "term_kind": term.kind.value},
            )
        home.added.append(Statement((RdfTriple(Iri(term.iri), predicate, Iri(inputs.target.iri)),)))
    return _plan(inputs, works, text_edits=(), dropped=[], field_outcomes=())


def _merge_into(inputs: ResolutionInputs, request: ResolutionRequest) -> ResolutionPlan:
    term, target = inputs.term, inputs.target
    require_compatible(term, target)
    chosen = {choice.predicate: choice.action for choice in request.field_choices}
    works = _works(inputs)
    outcomes: dict[str, FieldAction] = {}
    replaced: dict[Iri, set[str | None]] = {}
    dropped: list[Statement] = []
    known = _values_of(works, target.iri)
    for work in _own(works):
        kept: list[Statement] = []
        for part in work.kept:
            if not part.mentions(term.iri):
                kept.append(part)
                continue
            predicate = part.predicate_about(term.iri)
            if predicate is None or work.item.kind is not ProjectItemKind.ONTOLOGY_MODULE:
                rewritten, count = part.rewritten(term.iri, target.iri)
                kept.append(rewritten)
                work.uses += count
                continue
            if predicate == RDF_TYPE:
                continue
            action = chosen.get(predicate.value, inputs.field_defaults.of(predicate.value))
            outcomes[predicate.value] = action
            if action is FieldAction.SKIP:
                dropped.append(part)
                continue
            if action is FieldAction.REPLACE:
                replaced.setdefault(predicate, set()).update(_languages(part, term.iri))
            elif predicate in LABEL_PREDICATES:
                if _objects_about(part, term.iri) <= known:
                    continue
                part = part.with_predicate(term.iri, SKOS_ALT_LABEL)  # noqa: PLW2901
            rewritten, count = part.rewritten(term.iri, target.iri)
            kept.append(rewritten)
            work.uses += count
        work.kept = kept
    if replaced:
        _remove_replaced(works, target.iri, replaced)
    text_edits = _rewritten_text_items(inputs, term.iri, target.iri)
    return _plan(
        inputs,
        works,
        text_edits=text_edits,
        dropped=dropped,
        field_outcomes=tuple(FieldChoice(p, a) for p, a in sorted(outcomes.items())),
    )


def _drop_new(inputs: ResolutionInputs) -> ResolutionPlan:
    iri = inputs.term.iri
    asking = [
        item
        for item in inputs.text_items
        if isinstance(item.content, CompetencyQuestionContent)
        and item.content.sparql is not None
        and iri in sparql_terms(item.content.sparql)
    ]
    if asking:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "Competency questions of this change set ask about the term; merge it into an "
            "existing term, or edit the questions first.",
            details={"field": "resolution", "used_by": [str(item.item_id) for item in asking]},
        )
    works = _works(inputs)
    dropped: list[Statement] = []
    for work in _own(works):
        removed = [part for part in work.kept if part.mentions(iri)]
        dropped.extend(part for part in removed if iri not in part.subjects)
        work.kept = [part for part in work.kept if not part.mentions(iri)]
        work.uses += sum(part.mention_count(iri) for part in removed)
    text_edits = _rewritten_text_items(inputs, iri, None)
    return _plan(inputs, works, text_edits=text_edits, dropped=dropped, field_outcomes=())


def _objects_about(part: Statement, about: str) -> set[object]:
    return {
        triple.object
        for triple in part.triples
        if isinstance(triple.subject, Iri) and triple.subject.value == about
    }


def _values_of(works: Mapping[ItemId, _ItemWork], iri: str) -> set[object]:
    """The target's labels and alternative labels in any ontology module."""
    return {
        triple.object
        for work in works.values()
        if work.item.kind is ProjectItemKind.ONTOLOGY_MODULE
        for triple in work.item.triples
        if isinstance(triple.subject, Iri)
        and triple.subject.value == iri
        and (triple.predicate in LABEL_PREDICATES or triple.predicate == SKOS_ALT_LABEL)
    }


def _languages(part: Statement, about: str) -> set[str | None]:
    return {
        triple.object.language
        for triple in part.triples
        if isinstance(triple.subject, Iri)
        and triple.subject.value == about
        and isinstance(triple.object, Literal)
    } or {None}


def _remove_replaced(
    works: Mapping[ItemId, _ItemWork], target: str, replaced: Mapping[Iri, set[str | None]]
) -> None:
    """The target's own values of replaced predicates, in the replaced languages, in any
    ontology module (an untouched one joins the change set)."""
    for work in works.values():
        if work.item.kind is not ProjectItemKind.ONTOLOGY_MODULE:
            continue
        work.kept = [part for part in work.kept if not _replaced(part, target, replaced)]


def _replaced(part: Statement, target: str, replaced: Mapping[Iri, set[str | None]]) -> bool:
    predicate = part.predicate_about(target)
    if predicate is None or predicate not in replaced:
        return False
    languages = replaced[predicate]
    objects = [triple.object for triple in part.triples if triple.predicate == predicate]
    return any(
        not isinstance(value, Literal) or value.language in languages or None in languages
        for value in objects
    )


def _rewritten_text_items(
    inputs: ResolutionInputs, old: str, new: str | None
) -> tuple[tuple[TextItemState, CompetencyQuestionContent | LabelListContent, int], ...]:
    """Questions whose SPARQL names `old`, and label lists that link it, rewritten (or, for
    `new` `None`, the label-list links removed)."""
    rewritten: list[tuple[TextItemState, CompetencyQuestionContent | LabelListContent, int]] = []
    for item in inputs.text_items:
        content = item.content
        if isinstance(content, CompetencyQuestionContent):
            if new is None or content.sparql is None:
                continue
            query, count = rewritten_sparql(content.sparql, old, new)
            if count:
                rewritten.append((item, content.model_copy(update={"sparql": query}), count))
            continue
        count = 0
        labels = []
        for label in content.labels:
            if old not in label.ontology_terms:
                labels.append(label)
                continue
            count += 1
            terms = [
                new if iri == old else iri for iri in label.ontology_terms if new or iri != old
            ]
            labels.append(label.model_copy(update={"ontology_terms": tuple(dict.fromkeys(terms))}))
        if count:
            rewritten.append((item, content.model_copy(update={"labels": tuple(labels)}), count))
    return tuple(rewritten)


def _works(inputs: ResolutionInputs) -> dict[ItemId, _ItemWork]:
    return {
        item.item_id: _ItemWork(item=item, kept=statements(item.triples))
        for item in inputs.rdf_items
    }


def _own(works: Mapping[ItemId, _ItemWork]) -> list[_ItemWork]:
    return [work for work in works.values() if work.item.in_change_set]


def _work_of(works: Mapping[ItemId, _ItemWork], item_id: ItemId) -> _ItemWork:
    work = works.get(item_id)
    if work is None:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "The module that declares the new term is not part of the head.",
            details={"field": "term", "item_id": str(item_id)},
        )
    return work


def _plan(
    inputs: ResolutionInputs,
    works: Mapping[ItemId, _ItemWork],
    *,
    text_edits: tuple[tuple[TextItemState, CompetencyQuestionContent | LabelListContent, int], ...],
    dropped: list[Statement],
    field_outcomes: tuple[FieldChoice, ...],
) -> ResolutionPlan:
    edits: list[ItemEdit] = []
    items: list[RewrittenItem] = []
    for work in works.values():
        before, after = work.item.triples, work.triples()
        if before == after:
            continue
        turtle = turtle_text(CanonicalGraph(after), header_lines=[], prefixes=work.item.prefixes)
        member = (
            "output_turtle" if isinstance(work.item.content, FewShotExampleContent) else "turtle"
        )
        edits.append(
            ReplaceItem(
                item_id=work.item.item_id,
                content=work.item.content.model_copy(update={member: turtle}),
                based_on=work.item.blob,
            )
        )
        items.append(
            RewrittenItem(
                item_id=work.item.item_id,
                kind=work.item.kind.value,
                name=work.item.name,
                rewritten_uses=work.uses,
                removed_triples=len(before - after),
                added_triples=len(after - before),
            )
        )
    for item, content, count in text_edits:
        edits.append(ReplaceItem(item_id=item.item_id, content=content, based_on=item.blob))
        items.append(
            RewrittenItem(
                item_id=item.item_id,
                kind=content.kind,
                name=item.name,
                rewritten_uses=count,
                removed_triples=0,
                added_triples=0,
            )
        )
    lines = sorted(n_triples_line(triple) for part in dropped for triple in part.triples)
    return ResolutionPlan(
        edits=tuple(edits),
        report=ResolutionReport(
            items=tuple(items),
            dropped_triples=tuple(lines[: inputs.maximum_listed_triples]),
            dropped_triple_count=len(lines),
            field_outcomes=field_outcomes,
        ),
    )


def term_rename_edits(inputs: ResolutionInputs, new_iri: str) -> ResolutionPlan:
    """Rename `inputs.term` to `new_iri` everywhere: every ontology module (an untouched
    one joins the change set; the conflict check then reports uses elsewhere), and the
    change set's own shapes, examples, questions and label lists. `inputs.target` is
    unused. A curator's edit on the reviewed head (v1's TBox editing, CU-6)."""
    old = inputs.term.iri
    works = _works(inputs)
    for work in works.values():
        if not work.item.in_change_set and work.item.kind is not ProjectItemKind.ONTOLOGY_MODULE:
            continue
        rewritten = []
        for part in work.kept:
            renamed, count = part.rewritten(old, new_iri)
            rewritten.append(renamed)
            work.uses += count
        work.kept = rewritten
    text_edits = _rewritten_text_items(inputs, old, new_iri)
    return _plan(inputs, works, text_edits=text_edits, dropped=[], field_outcomes=())
