"""The type model: the data types of one pinned closure and how they relate (ADR-0032 D1;
built provisionally, awaiting acceptance). Pure.

The core vocabulary's classes come first (`core_types`). `extended` adds the classes of a
pinned closure's ontology modules: the project's own and its libraries' (PG-5, ADR-0029
V-c). Extensions only add: a module's statements about a core term are left out. A class
is a data type when its `rdfs:subClassOf` chain reaches `dmwp:Data`, so a domain class such
as a person or a place stays out of every type question. `vocabulary_types.py` owns the
subclass walk; this module reads it.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import cache
from typing import TYPE_CHECKING, Final

from dmw.content.process.datatypes.base_types import DATA_CLASS, BaseType
from dmw.content.process.graph.item_classes import KIND_CLASSES
from dmw.content.process.graph.vocabulary import DMWP, PROCESS_NAMESPACE
from dmw.content.process.vocabulary_types import ancestors, class_parents
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax
from dmw.kernel.rdf import Iri

if TYPE_CHECKING:
    from collections.abc import Iterable

    from dmw.content.process.vocabulary_types import ClassParents
    from dmw.content.project.item_kinds import ProjectItemKind
    from dmw.content.rdf.terms import RdfTriple

_MAXIMUM_CORE_TRIPLES: Final = 5000
_BASES: Final = frozenset(BaseType)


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
    """The classes of the core and of one pinned closure, each with its direct parents."""

    parents: ClassParents
    _reached: dict[str, frozenset[str]] = field(default_factory=dict, repr=False)

    def classes_of(self, iri: str) -> frozenset[str]:
        """The class and every class it extends."""
        reached = self._reached.get(iri)
        if reached is None:
            reached = ancestors(iri, self.parents) | {iri}
            self._reached[iri] = reached
        return reached

    def is_a(self, given: str, wanted: str) -> bool:
        """Whether `given` is `wanted` or extends it."""
        return wanted in self.classes_of(given)

    def is_data_type(self, iri: str) -> bool:
        return iri in self.parents and self.is_a(iri, DATA_CLASS)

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
            for iri, parents in class_parents(triples).items()
            if not iri.startswith(PROCESS_NAMESPACE)
        }
        merged = dict(self.parents)
        for iri, parents in added.items():
            merged[iri] = tuple(sorted({*merged.get(iri, ()), *parents}))
        return TypeModel(parents=merged)


@cache
def core_types() -> TypeModel:
    """The core vocabulary's classes, read once."""
    parsed = OxigraphRdfSyntax().parse_turtle(DMWP.turtle, maximum_triples=_MAXIMUM_CORE_TRIPLES)
    return TypeModel(parents=class_parents(parsed.triples))


def stated_classes(class_: Iri) -> tuple[Iri, ...]:
    """The class and every class the core vocabulary puts it under, as the process graph
    states them so a consumer needs no reasoner (process-governance.md PG-1). A class the
    core does not declare, such as a project's type, stands alone."""
    return tuple(Iri(iri) for iri in sorted(core_types().classes_of(class_.value)))


def item_class(kind: ProjectItemKind) -> str:
    """The class of an item kind's versions (`graph/item_classes.py` owns the mapping)."""
    return KIND_CLASSES[kind].value
