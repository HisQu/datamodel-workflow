"""The DMW process ontology moves with DMW (Johannes, 28 Oct: "Make sure the ontology model
for the DMW is ALWAYS updated also with the rest of the DMW itself"; V22: the runtime
declarations are the source and the graph their lossless projection, and the ontology never
describes something that doesn't work).

Both directions, as a ratchet:

- Every enum and every `kind` union that the process item formats reach, and each runtime
  concept in `_RUNTIME_CONCEPTS`, maps each of its values to a term of the ontology through
  the one mapping that owns it (`_PROJECTIONS`). Where the ontology has a class for exactly
  those values, the terms under that class are the mapping's terms, no more and no fewer.
- Every `dmwp:` term has a meaning in code: server or web app code names it through
  `DMWP.term("X")`, `processTerm("X")` or the namespace, a mapping in `_PROJECTIONS` gives it
  to a value, or it is the class, the super-term, the inverse or the concept scheme of such a
  term, or another vocabulary's property read the other way. A quoted word alone is no
  meaning (DR-B-09). A deprecated term is kept for what was written before, so it needs none,
  and code names it nowhere: DMW writes only its replacement.

Today's gaps are in `process_model_terms_baseline.toml`, each with a reason. A listed concept
may not gain a value, and an entry that is closed or gone must be removed, so the list only
shrinks.

When it fails, change the ontology in the same commit as the code: the term in
`dmw-process.ttl` in its house style and the value in the mapping that owns it. The
development project "DMW process ontology" loads that file, so it has no second copy to edit.
A rename or a removal deprecates the old term (VR-9). Between releases the file is a
pre-release, such as 1.2.0-dev, that `kernel/released-ontologies.toml` names (`development`),
so its digest needs no update; the first change after a release sets it (W-12). The version
moves once per release, which Johannes authorises (F29, V14).
"""

from __future__ import annotations

import enum
import re
import tomllib
import types
import typing
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import TYPE_CHECKING, Final

from pydantic import BaseModel

from dmw.content.corpus.import_input import ImportMode
from dmw.content.process.artifacts import ArtifactMediaType
from dmw.content.process.bindings import ModuleKind, ProjectBindings
from dmw.content.process.capability_overrides import OverrideRouteKind
from dmw.content.process.datatypes.base_types import stored_type
from dmw.content.process.definition_files import PROCESS_CONTENT_TYPES
from dmw.content.process.graph.item_classes import (
    KIND_CLASSES,
    LIFECYCLE_STATES,
    MODULE_CLASSES,
    PROPOSAL_CLASSES,
    ROUTE_KIND_CLASSES,
    STEP_KIND_CLASSES,
    WORK_AREAS,
    WORKFLOW_PURPOSE_CLASSES,
)
from dmw.content.process.graph.item_terms import (
    ANNOTATION_DESTINATION_CLASSES,
    ARTIFACT_SCHEMA_CLASSES,
    IMPORT_MODES,
    MEDIA_TYPES,
    MODEL_USES,
    RESPONSE_KINDS,
    SELECTOR_KINDS,
    SESSION_MODES,
    START_MODES,
    STEP_ROLES,
)
from dmw.content.process.graph.outcome_triples import CHECK_OUTCOMES, OUTCOME_CONDITION_CLASSES
from dmw.content.process.graph.vocabulary import DMWP, PROCESS_NAMESPACE
from dmw.content.process.lifecycle import LifecycleState
from dmw.content.process.requirements import CapabilityKey
from dmw.content.process.selectors import Selector
from dmw.content.process.step_responses import HumanResponse
from dmw.content.process.steps import AnnotationDestination, SessionMode, StepDefinition
from dmw.content.process.tool_steps import AnyProposalTarget
from dmw.content.process.tools import ModelUse
from dmw.content.process.value_kinds import ValueKind
from dmw.content.process.work_areas import WorkArea
from dmw.content.process.workflow_outcomes import OutcomeCondition
from dmw.content.process.workflow_purposes import WorkflowPurpose
from dmw.content.process.workflows import StepStart, WorkflowRole
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax
from dmw.content.rdf.terms import Iri as SyntaxIri
from dmw.content.reviews.marks import MarkVerdict
from dmw.content.reviews.model import ReviewDecisionKind
from dmw.content.search.attached import AttachedKind, AttachedState
from dmw.kernel.checks import CheckStatus
from dmw.kernel.rdf import Iri
from dmw.threads.domain.lifecycles import StepProgressState

from .test_process_vocabulary import REPOSITORY

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Mapping

BASELINE: Final = Path(__file__).with_name("process_model_terms_baseline.toml")
_RDF_TYPE: Final = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type"
_SUBCLASS_OF: Final = "http://www.w3.org/2000/01/rdf-schema#subClassOf"
_SUBPROPERTY_OF: Final = "http://www.w3.org/2000/01/rdf-schema#subPropertyOf"
_INVERSE_OF: Final = "http://www.w3.org/2002/07/owl#inverseOf"
_IN_SCHEME: Final = "http://www.w3.org/2004/02/skos/core#inScheme"

_FORMAT_ROOTS: Final = (*PROCESS_CONTENT_TYPES, ProjectBindings)
"""The process item formats, and the bindings artifact's own (PG-5)."""
_RUNTIME_CONCEPTS: Final = (
    CapabilityKey,
    StepProgressState,
    ReviewDecisionKind,
    MarkVerdict,
    AttachedKind,
    AttachedState,
    CheckStatus,
)
"""Process concepts outside the item formats: what a step requires of a model, a step's
status in a Thread, the outcomes of a review, the data attached to documents that the
search filters by (F88), and how a check came out."""

_CODE_ROOTS: Final = ("server/src/dmw", "frontend/src")
_CODE_SUFFIXES: Final = frozenset({".py", ".ts", ".tsx"})
_SKIPPED_FOLDERS: Final = frozenset({"node_modules", "__pycache__", "generated", "upgrades"})
"""The generated vocabulary lists every term, and the first-start upgrade holds old names."""
_NAMED_TERM: Final = re.compile(
    r"""\b(?:DMWP\.term|processTerm)\(\s*["'`]([A-Za-z][A-Za-z0-9]*)["'`]"""
    r"""|PROCESS_NAMESPACE\}([A-Za-z][A-Za-z0-9]*)"""
)


def _name(concept: object) -> str:
    """A concept's name: its enum's or its type alias's module and name."""
    assert isinstance(concept, type | typing.TypeAliasType)
    return f"{concept.__module__}.{concept.__name__}"


@dataclass(frozen=True, slots=True)
class Projection:
    terms: Mapping[str, str]
    """The term of each value, from the mapping the graph writer uses."""
    members_of: str | None
    """The `dmwp:` class whose individuals and direct subclasses are exactly these terms and
    `also`."""
    also: frozenset[str] = frozenset()
    """Further values of `members_of` the writer gives a value of this concept: the kinds of
    the artifact schemas that have one (`ARTIFACT_SCHEMA_CLASSES`, audit Q03)."""


def _projection[Value: str](
    mapping: Mapping[Value, Iri], members_of: str | None = None, also: Iterable[Iri] = ()
) -> Projection:
    return Projection(
        {str(value): iri.value for value, iri in mapping.items()},
        members_of,
        frozenset(iri.value.removeprefix(PROCESS_NAMESPACE) for iri in also),
    )


_PROJECTIONS: Final[Mapping[str, Projection]] = {
    _name(ProjectItemKind): _projection(
        KIND_CLASSES, "ItemVersion", ARTIFACT_SCHEMA_CLASSES.values()
    ),
    _name(StepDefinition): _projection(STEP_KIND_CLASSES, "StepDefinition"),
    _name(AnyProposalTarget): _projection(PROPOSAL_CLASSES),
    _name(LifecycleState): _projection(LIFECYCLE_STATES, "LifecycleState"),
    _name(StepStart): _projection(START_MODES, "StartMode"),
    _name(WorkflowRole): _projection(STEP_ROLES, "StepRole"),
    _name(SessionMode): _projection(SESSION_MODES, "SessionMode"),
    _name(HumanResponse): _projection(RESPONSE_KINDS, "ResponseKind"),
    _name(OutcomeCondition): _projection(OUTCOME_CONDITION_CLASSES, "OutcomeCondition"),
    _name(ImportMode): _projection(IMPORT_MODES, "ImportMode"),
    _name(Selector): _projection(SELECTOR_KINDS, "SelectorKind"),
    _name(ModelUse): _projection(MODEL_USES, "ModelUse"),
    _name(AnnotationDestination): _projection(ANNOTATION_DESTINATION_CLASSES),
    _name(ArtifactMediaType): _projection(MEDIA_TYPES),
    _name(ModuleKind): _projection(MODULE_CLASSES, "Module"),
    _name(WorkflowPurpose): _projection(WORKFLOW_PURPOSE_CLASSES, "Workflow"),
    _name(WorkArea): _projection(WORK_AREAS, "WorkArea"),
    _name(OverrideRouteKind): _projection(ROUTE_KIND_CLASSES, "LlmRoute"),
    _name(ValueKind): _projection({kind: Iri(stored_type(kind).base.value) for kind in ValueKind}),
    _name(AttachedKind): _projection({kind: kind.iri for kind in AttachedKind}),
    _name(AttachedState): _projection(
        {state: state.iri for state in AttachedState}, "AttachmentState"
    ),
    _name(CheckStatus): _projection(CHECK_OUTCOMES, "CheckOutcome"),
}
"""A stored value kind is a short name of a base type (`stored_type`), so its term is the
base type's."""


@dataclass(frozen=True, slots=True)
class Baseline:
    concepts: Mapping[str, frozenset[str]]
    """Each listed concept with the values it had when listed."""
    terms: frozenset[str]
    reasons: Mapping[str, str]
    """Each entry's reason, by name."""


@dataclass(frozen=True, slots=True)
class Ontology:
    terms: frozenset[str]
    """Every IRI a mapping may name: the `dmwp:` terms, the literal types and the external
    terms the file declares."""
    members: Mapping[str, frozenset[str]]
    """Each `dmwp:` term's individuals and direct subclasses, as local names."""
    parents: Mapping[str, frozenset[str]]
    """Each `dmwp:` term's `dmwp:` classes, superclasses and superproperties, its inverse and
    the concept scheme it is in: the terms that have a meaning when it has one."""
    inverses_of_external: frozenset[str]
    """`dmwp:` terms that are another vocabulary's property read the other way, such as
    `dmwp:hasStep` of `p-plan:isStepOfPlan`: the other vocabulary's term gives the meaning."""


@cache
def _ontology() -> Ontology:
    triples = OxigraphRdfSyntax().parse_turtle(DMWP.turtle, maximum_triples=5000).triples
    external: set[str] = set()
    inverses_of_external: set[str] = set()
    members: dict[str, set[str]] = {}
    parents: dict[str, set[str]] = {}
    for triple in triples:
        subject, object_ = triple.subject, triple.object
        if not isinstance(subject, SyntaxIri) or not isinstance(object_, SyntaxIri):
            continue
        predicate = triple.predicate.value
        if predicate == _RDF_TYPE and not subject.value.startswith(PROCESS_NAMESPACE):
            external.add(subject.value)
        both_own = subject.value.startswith(PROCESS_NAMESPACE) and object_.value.startswith(
            PROCESS_NAMESPACE
        )
        own_subject = subject.value.startswith(PROCESS_NAMESPACE)
        if predicate == _INVERSE_OF and own_subject and not both_own:
            inverses_of_external.add(subject.value.removeprefix(PROCESS_NAMESPACE))
        if not both_own:
            continue
        child = subject.value.removeprefix(PROCESS_NAMESPACE)
        parent = object_.value.removeprefix(PROCESS_NAMESPACE)
        if predicate in {_RDF_TYPE, _SUBCLASS_OF, _SUBPROPERTY_OF, _IN_SCHEME, _INVERSE_OF}:
            parents.setdefault(child, set()).add(parent)
        if predicate == _INVERSE_OF:
            parents.setdefault(parent, set()).add(child)
        if predicate in {_RDF_TYPE, _SUBCLASS_OF}:
            members.setdefault(parent, set()).add(child)
    own = {f"{PROCESS_NAMESPACE}{name}" for name in DMWP.declared}
    return Ontology(
        terms=frozenset(own | external | set(DMWP.literal_types)),
        members={name: frozenset(found) for name, found in members.items()},
        parents={name: frozenset(found) for name, found in parents.items()},
        inverses_of_external=frozenset(inverses_of_external),
    )


def _concepts() -> dict[str, frozenset[str]]:
    """Each process concept by name, with its values."""
    found: dict[str, frozenset[str]] = {}
    seen: set[object] = set()

    def walk(annotation: object, alias: typing.TypeAliasType | None = None) -> None:
        if isinstance(annotation, typing.TypeAliasType):
            walk(annotation.__value__, annotation)
            return
        origin = typing.get_origin(annotation)
        arguments = typing.get_args(annotation)
        if origin is typing.Annotated:
            walk(arguments[0], alias)
        elif origin in {typing.Union, types.UnionType}:
            kinds = [kind for member in arguments for kind in _kinds(member)]
            if len(kinds) > 1:
                name = _name(alias) if alias is not None else " | ".join(map(str, arguments))
                found[name] = frozenset(kinds)
            for member in arguments:
                walk(member)
        elif origin is not None:
            for argument in arguments:
                walk(argument)
        elif annotation not in seen and isinstance(annotation, type):
            seen.add(annotation)
            if issubclass(annotation, enum.Enum):
                found[_name(annotation)] = frozenset(str(member.value) for member in annotation)
            elif issubclass(annotation, BaseModel):
                for field in annotation.model_fields.values():
                    walk(field.annotation)

    for root in (*_FORMAT_ROOTS, *_RUNTIME_CONCEPTS):
        walk(root)
    return found


def _kinds(member: object) -> tuple[str, ...]:
    """The `kind` values a model of a discriminated union is told apart by, if it has one:
    a literal or an enum."""
    if typing.get_origin(member) is typing.Annotated:
        member = typing.get_args(member)[0]
    if not (isinstance(member, type) and issubclass(member, BaseModel)):
        return ()
    field = member.model_fields.get("kind")
    annotation = None if field is None else field.annotation
    if typing.get_origin(annotation) is typing.Literal:
        return tuple(str(kind) for kind in typing.get_args(annotation))
    if isinstance(annotation, type) and issubclass(annotation, enum.Enum):
        return tuple(str(kind.value) for kind in annotation)
    return ()


def _baseline() -> Baseline:
    record = tomllib.loads(BASELINE.read_text(encoding="utf-8"))
    concepts = record.get("concept", [])
    terms = record.get("term", [])
    return Baseline(
        concepts={str(entry["name"]): frozenset(map(str, entry["values"])) for entry in concepts},
        terms=frozenset(str(entry["name"]) for entry in terms),
        reasons={str(entry["name"]): str(entry["reason"]) for entry in (*concepts, *terms)},
    )


def test_each_process_concept_maps_to_terms_or_is_a_listed_gap() -> None:
    ontology = _ontology()
    gaps = _baseline().concepts
    problems: list[str] = []
    for name, values in sorted(_concepts().items()):
        projection = _PROJECTIONS.get(name)
        if projection is None:
            listed = gaps.get(name)
            if listed is None:
                problems.append(f"{name}: no terms; map its values {sorted(values)}")
            elif new := values - listed:
                problems.append(f"{name}: listed as a gap, but gained {sorted(new)}")
            continue
        terms = projection.terms
        if set(terms) != values:
            problems.append(f"{name}: maps {sorted(terms)}, has {sorted(values)}")
        problems.extend(
            f"{name}.{value}: {iri} is no term of the ontology"
            for value, iri in sorted(terms.items())
            if iri not in ontology.terms
        )
        if projection.members_of is not None:
            under = _values_under(ontology, projection.members_of)
            mapped = {iri.removeprefix(PROCESS_NAMESPACE) for iri in terms.values()}
            mapped |= projection.also
            if under != mapped:
                problems.append(
                    f"{name}: dmwp:{projection.members_of} holds {sorted(under)}, "
                    f"the mapping {sorted(mapped)}"
                )
    assert problems == []


def _values_under(ontology: Ontology, name: str) -> frozenset[str]:
    """The values a class holds: its individuals and subclasses, but not a subclass that only
    groups some of its values, each typed with the class itself too, as
    `dmwp:ReviewResponseKind` groups the review kinds under `dmwp:ResponseKind` (proposal 0.8,
    O1). Such a subclass is no value of its own."""
    members = ontology.members.get(name, frozenset())
    return frozenset(
        member
        for member in members
        if not (grouped := ontology.members.get(member, frozenset())) or not grouped <= members
    )


def test_the_baseline_lists_only_open_gaps() -> None:
    concepts = _concepts()
    baseline = _baseline()
    stale = [name for name in baseline.concepts if name not in concepts or name in _PROJECTIONS]
    stale.extend(name for name in _PROJECTIONS if name not in concepts)
    stale.extend(name for name in baseline.terms if name not in DMWP.declared)
    assert stale == []
    assert [name for name, reason in baseline.reasons.items() if not reason.strip()] == []


def test_every_term_has_a_meaning_in_code() -> None:
    ontology = _ontology()
    meant = (set(_named_in_code()) & DMWP.declared) | ontology.inverses_of_external
    meant |= {
        iri.removeprefix(PROCESS_NAMESPACE)
        for projection in _PROJECTIONS.values()
        for iri in projection.terms.values()
        if iri.startswith(PROCESS_NAMESPACE)
    }
    pending = list(meant)
    while pending:
        for parent in ontology.parents.get(pending.pop(), frozenset()):
            if parent not in meant:
                meant.add(parent)
                pending.append(parent)
    listed = _baseline().terms
    assert sorted(DMWP.declared - meant - listed - DMWP.deprecated) == []
    assert sorted(listed & meant) == []
    assert sorted(DMWP.deprecated & meant) == []


def _named_in_code() -> Iterator[str]:
    """Names code passes to `DMWP.term` or `processTerm`, or puts after the namespace."""
    for root in _CODE_ROOTS:
        for path in sorted((REPOSITORY / root).rglob("*")):
            if (
                path.suffix not in _CODE_SUFFIXES
                or _SKIPPED_FOLDERS & set(path.relative_to(REPOSITORY).parts)
                or re.search(r"\.test\.[cm]?[jt]sx?$", path.name)
            ):
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
            for match in _NAMED_TERM.finditer(text):
                yield match.group(1) or match.group(2)
