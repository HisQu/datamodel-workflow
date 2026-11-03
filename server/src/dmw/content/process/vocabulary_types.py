"""Workflows and steps typed with the project's own terms, and their ancestry
(processes.md P-18, P-16; core-skills.md CSK-3, CSK-4). Pure.

A `types` IRI is a class of the project's data model, in the project's namespace, whose
`rdfs:subClassOf` chain reaches the DMW class of the item: `dmwp:Workflow` for a Workflow,
`dmwp:StepDefinition` or the step's own kind class for a step. A Workflow's `derived_from` may list
exact Workflow versions it varies, besides the Thread entry "save as Workflow" records; a
step's lists the exact step versions it was derived from. These fields are optional and left
out of the file when unset, so older files keep their bytes.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, Final

from pydantic import AfterValidator, Field, StringConstraints

from dmw.content.process.definition_values import VersionRefText, is_unset
from dmw.content.process.graph.item_classes import STEP_KIND_CLASSES
from dmw.content.process.graph.vocabulary import DMWP, PROCESS_NAMESPACE
from dmw.content.rdf.terms import OWL_NAMESPACE, RDF_TYPE, RDFS_NAMESPACE, Iri
from dmw.kernel.errors import DmwError
from dmw.kernel.refs import ThreadEntryRef, VersionRef

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Mapping

    from dmw.content.rdf.terms import RdfTriple

MAXIMUM_TYPES: Final = 20
MAXIMUM_DERIVATION_SOURCES: Final = 20
DMW_NAMESPACE_ROOT: Final = "https://w3id.org/hisqu/dmw/"
"""Only DMW's repository mints here (identifiers.md ID-1); a project's types never do."""
WORKFLOW_CLASS: Final = DMWP.term("Workflow").value
STEP_CLASS: Final = DMWP.term("StepDefinition").value
_STEP_KIND_CLASSES: Final = frozenset(iri.value for iri in STEP_KIND_CLASSES.values())
_CLASS_TYPES: Final = frozenset({Iri(f"{OWL_NAMESPACE}Class"), Iri(f"{RDFS_NAMESPACE}Class")})
_SUBCLASS_OF: Final = Iri(f"{RDFS_NAMESPACE}subClassOf")

type ClassParents = Mapping[str, tuple[str, ...]]
"""Every class of a model by IRI, with its direct `rdfs:subClassOf` parents (IRIs)."""
type ModelClasses = Callable[[], ClassParents]
"""The classes of the model definitions are checked against, read when first needed."""

TypeIri = Annotated[str, StringConstraints(pattern=r"^[A-Za-z][A-Za-z0-9+.-]*:[^\s<>\"{}|\\^`]+$")]
"""A class's IRI as text, as `types` and an abstract step's `accepts` name it."""


def _distinct[T](values: tuple[T, ...]) -> tuple[T, ...]:
    if len(set(values)) != len(values):
        message = "each entry may appear once"
        raise ValueError(message)
    return values


def _derivation_source(text: str) -> str:
    for parse in (VersionRef.parse, ThreadEntryRef.parse):
        try:
            parse(text)
        except DmwError:
            continue
        return text
    message = "a source is an exact item version (<item>@<blob>) or a Thread entry"
    raise ValueError(message)


ProjectTypes = Annotated[
    Annotated[
        tuple[TypeIri, ...],
        Field(min_length=1, max_length=MAXIMUM_TYPES),
        AfterValidator(_distinct),
    ]
    | None,
    Field(exclude_if=is_unset),
]
"""The `types` field of a Workflow or a step definition: `None` is left out of the file."""

DerivationSources = Annotated[
    tuple[Annotated[str, AfterValidator(_derivation_source)], ...],
    Field(min_length=1, max_length=MAXIMUM_DERIVATION_SOURCES),
    AfterValidator(_distinct),
]
"""A Workflow's `derived_from` as a list: exact Workflow versions and Thread entries."""

StepDerivation = Annotated[
    Annotated[
        tuple[VersionRefText, ...],
        Field(min_length=1, max_length=MAXIMUM_DERIVATION_SOURCES),
        AfterValidator(_distinct),
    ]
    | None,
    Field(exclude_if=is_unset),
]
"""A step definition's `derived_from`: the exact step versions it was derived from (P-16),
as a project's copy of a library step records its source (PK-12). `None` is left out of the
file, so steps written before it keep their bytes."""

KIND_OF_FIELD: Final = "kind_of"
"""The field, and the header key of Markdown items and tools."""
KindOf = Annotated[VersionRefText | None, Field(exclude_if=is_unset)]
"""`kind_of`: the exact version of the more general item this one is a more specific kind of
(processes.md P-19). The process graph states it on the item, `rdfs:subClassOf` the general
item; `None` is left out of the file."""


def no_model_classes() -> ClassParents:
    """Where no model is read: every type is then unknown."""
    return {}


def class_parents(triples: Iterable[RdfTriple]) -> ClassParents:
    """The classes the triples declare (`owl:Class`, `rdfs:Class`) and their parents."""
    triple_list = tuple(triples)
    classes = {
        triple.subject.value
        for triple in triple_list
        if triple.predicate == RDF_TYPE
        and triple.object in _CLASS_TYPES
        and isinstance(triple.subject, Iri)
    }
    parents: dict[str, set[str]] = {iri: set() for iri in classes}
    for triple in triple_list:
        if (
            triple.predicate == _SUBCLASS_OF
            and isinstance(triple.subject, Iri)
            and triple.subject.value in parents
            and isinstance(triple.object, Iri)
        ):
            parents[triple.subject.value].add(triple.object.value)
    return {iri: tuple(sorted(found)) for iri, found in sorted(parents.items())}


def type_problem(iri: str, accepted: frozenset[str], classes: ClassParents) -> str | None:
    """Why `iri` cannot type an item whose DMW classes are `accepted`; `None` if it can."""
    if iri.startswith(DMW_NAMESPACE_ROOT):
        return (
            "A type is a term of the project's own namespace; DMW's classes already type "
            "every item."
        )
    if iri not in classes:
        return "No class of the project's model at this version has this IRI."
    reached = ancestors(iri, classes)
    wrong_kind = sorted((reached & _STEP_KIND_CLASSES) - accepted)
    if wrong_kind:
        return f"The class extends {_curie(wrong_kind[0])}, which is another kind of item."
    if not reached & accepted:
        wanted = " or ".join(_curie(name) for name in sorted(accepted))
        return f"The class does not extend {wanted} in the project's model."
    return None


def ancestors(iri: str, classes: ClassParents) -> frozenset[str]:
    seen: set[str] = set()
    pending = list(classes.get(iri, ()))
    while pending:
        parent = pending.pop()
        if parent in seen:
            continue
        seen.add(parent)
        pending.extend(classes.get(parent, ()))
    return frozenset(seen)


def _curie(iri: str) -> str:
    return iri.replace(PROCESS_NAMESPACE, "dmwp:")
