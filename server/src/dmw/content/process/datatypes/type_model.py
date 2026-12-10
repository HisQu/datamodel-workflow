"""The type model: the data types of one pinned closure and how they relate (ADR-0032 D1;
built provisionally, awaiting acceptance). Pure.

The core ontology's classes come first (`core_types`). `extended` adds the classes of a
pinned closure's ontology modules: the project's own and its libraries' (PG-5, ADR-0029
V-c). Extensions only add: a module's statements about a core term are left out. A data
type is a class whose `rdfs:subClassOf` chain reaches `dmwp:Data`, or a plain value's XML
Schema datatype the vocabulary lists (`dmwp:literalType`, V2), so a domain class such as a
person or a place stays out of every type question. `xsd:integer` extends `xsd:decimal`, as
XML Schema derives it, so a whole number fits a number input. `vocabulary_types.py` owns the
subclass walk; this module reads it.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final

from dmw.content.process.datatypes.base_types import DATA_CLASS, BaseType
from dmw.content.process.graph.item_classes import KIND_CLASSES
from dmw.content.process.graph.renamed_classes import current_class_iri
from dmw.content.process.graph.vocabulary import DMWP, PROCESS_NAMESPACE
from dmw.content.process.vocabulary_types import ancestors, class_parents
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax
from dmw.kernel.bounded_cache import BoundedCache

if TYPE_CHECKING:
    from collections.abc import Iterable

    from dmw.content.process.vocabulary_types import ClassParents
    from dmw.content.project.item_kinds import ProjectItemKind
    from dmw.content.rdf.terms import RdfTriple

_MAXIMUM_CORE_TRIPLES: Final = 5000
_CACHED_CORES: Final = 4
_CORE_TYPES: Final[BoundedCache[bytes, TypeModel]] = BoundedCache(_CACHED_CORES)
"""Each core's type model, by its Turtle."""
_BASES: Final = frozenset(BaseType)
_LITERAL_TYPES: Final = frozenset(DMWP.literal_types)
_XSD_DERIVATIONS: Final = {BaseType.INTEGER.value: (BaseType.DECIMAL.value,)}
"""XML Schema's own derivation among the literal types (XML Schema Part 2, 3.3.13)."""


@dataclass(frozen=True, slots=True)
class LineageClass:
    iri: str
    extends: frozenset[str]
    """Every class it extends, itself left out: whether one class of a lineage is more
    specific than another is a lookup here, never a second subclass walk."""


@dataclass(frozen=True, slots=True)
class TypeLineage:
    """A data type's ancestry in one pinned closure (ADR-0032 D8): what the web app's
    presentation fallback and the type contract read take from the type model."""

    type: str
    base: BaseType | None
    """Its most specific base; `None` when it has none or two, so no value can be held."""
    classes: tuple[LineageClass, ...]
    """The type and every data type it extends, more specific before less; empty for a
    class that is no data type of the closure."""


@dataclass(frozen=True, slots=True, eq=False)
class TypeModel:
    """The classes of the core and of one pinned closure, each with its direct parents, all
    by the IRIs they name today (`_current_parents`)."""

    parents: ClassParents
    _reached: dict[str, frozenset[str]] = field(default_factory=dict, repr=False)

    def classes_of(self, iri: str) -> frozenset[str]:
        """The class and every class it extends; a renamed class's old IRI reaches its
        replacement's (`renamed_classes.py`)."""
        iri = current_class_iri(iri)
        reached = self._reached.get(iri)
        if reached is None:
            reached = ancestors(iri, self.parents) | {iri}
            self._reached[iri] = reached
        return reached

    def is_a(self, given: str, wanted: str) -> bool:
        """Whether `given` is `wanted` or extends it."""
        return current_class_iri(wanted) in self.classes_of(given)

    def is_data_type(self, iri: str) -> bool:
        iri = current_class_iri(iri)
        if iri not in self.parents:
            return False
        return self.is_a(iri, DATA_CLASS) or bool(self.classes_of(iri) & _LITERAL_TYPES)

    def base_of(self, iri: str) -> BaseType | None:
        """The most specific base type the class reaches; `None` when it reaches none, or
        two that don't extend one another, which no value can be held as."""
        reached = [BaseType(base) for base in self.classes_of(iri) & _BASES]
        specific = [base for base in reached if all(self.is_a(base, other) for other in reached)]
        return specific[0] if len(specific) == 1 else None

    def lineage(self, iri: str) -> TypeLineage:
        """The class and every data type it extends, each with the classes it extends, more
        specific before less, then by IRI; none for a class that is no data type."""
        reached = (
            [found for found in self.classes_of(iri) if self.is_data_type(found)]
            if self.is_data_type(iri)
            else []
        )
        ordered = sorted(reached, key=lambda found: (-len(self.classes_of(found)), found))
        return TypeLineage(
            type=iri,
            base=self.base_of(iri),
            classes=tuple(
                LineageClass(iri=found, extends=self.classes_of(found) - {found})
                for found in ordered
            ),
        )

    def extended(self, triples: Iterable[RdfTriple]) -> TypeModel:
        """This model with the classes the triples declare, but none of the core's."""
        added = {
            iri: parents
            for iri, parents in _current_parents(class_parents(triples)).items()
            if not iri.startswith(PROCESS_NAMESPACE) and iri not in _LITERAL_TYPES
        }
        merged = dict(self.parents)
        for iri, parents in added.items():
            merged[iri] = tuple(sorted({*merged.get(iri, ()), *parents}))
        return TypeModel(parents=merged)


def core_types(turtle: bytes = DMWP.turtle) -> TypeModel:
    """A core ontology's classes and literal types, each core read once: a pinned
    closure's (`ModelClosure.core`), else the shipped file's."""
    return _CORE_TYPES.get_or_build(turtle, lambda: _parsed_core_types(turtle))


def _parsed_core_types(turtle: bytes) -> TypeModel:
    parsed = OxigraphRdfSyntax().parse_turtle(turtle, maximum_triples=_MAXIMUM_CORE_TRIPLES)
    parents = _current_parents(class_parents(parsed.triples))
    for literal in _LITERAL_TYPES:
        parents[literal] = _XSD_DERIVATIONS.get(literal, ())
    return TypeModel(parents=parents)


def _current_parents(parents: ClassParents) -> dict[str, tuple[str, ...]]:
    """Each class with its parents, every IRI as the class it names today, merged
    (`renamed_classes.py`): a pinned core written before a rename, and a module whose class
    extends an old IRI, read as today's core does (review R3-3)."""
    merged: dict[str, set[str]] = {}
    for iri, found in parents.items():
        merged.setdefault(current_class_iri(iri), set()).update(map(current_class_iri, found))
    return {iri: tuple(sorted(found)) for iri, found in merged.items()}


def item_class(kind: ProjectItemKind) -> str:
    """The class of an item kind's versions (`graph/item_classes.py` owns the mapping)."""
    return KIND_CLASSES[kind].value
