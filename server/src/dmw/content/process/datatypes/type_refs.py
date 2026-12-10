"""Type references: what a port takes or gives, and what is at hand (ADR-0032 D2, D6; built
provisionally, awaiting acceptance).

A `TypeRef` names a data type by its class IRI, its cardinality (`many`) and the facets
its base allows: the segment type a segment port takes, and the item classes a change set
may hold. Files store it with `many`, `segment_type` and `holds` left out when unset.
Whether the class is a data type of the project's closure is the type model's answer at
fit time; a facet on a core base that lacks it is refused here.

A `GivenType` is what something at hand is known to be: every class it has (an item
version is its kind's class and its P-18 `types`), with the same cardinality and facets.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, Final, Self

from pydantic import BeforeValidator, Field, JsonValue, StringConstraints, model_validator

from dmw.content.corpus.source_scopes import SegmentType
from dmw.content.process.datatypes.base_types import REPRESENTATIONS, BaseType, stored_type
from dmw.content.process.datatypes.type_model import core_types
from dmw.content.process.definition_values import DefinitionModel, is_unset
from dmw.content.process.graph.renamed_classes import current_class_iri

if TYPE_CHECKING:
    from dmw.content.process.value_kinds import ValueKind

MAXIMUM_HELD_CLASSES: Final = 20
MAXIMUM_GIVEN_CLASSES: Final = 21
"""An item version's kind class and its at most 20 P-18 `types`."""


def _current_class(value: object) -> object:
    return current_class_iri(value) if isinstance(value, str) else value


TypeIri = Annotated[
    str,
    StringConstraints(pattern=r"^[A-Za-z][A-Za-z0-9+.-]*:[^\s<>\"{}|\\^`]+$", max_length=2000),
    BeforeValidator(_current_class),
]
"""An absolute IRI: a class of the core vocabulary or of an ontology module. A renamed
class's old IRI is read as its replacement (`renamed_classes.py`)."""


def _not_many(value: bool) -> bool:  # noqa: FBT001 - a field's exclusion test
    return not value


def _no_classes(value: tuple[str, ...]) -> bool:
    return not value


def _omitted_default(schema: dict[str, JsonValue]) -> None:
    """Omitted facets have no wire default: generated clients must keep them optional."""
    schema.pop("default", None)


class _Typed(DefinitionModel):
    many: bool = Field(default=False, exclude_if=_not_many, json_schema_extra=_omitted_default)
    """Several values, in order; one value also fills a port that takes many."""
    segment_type: SegmentType | None = Field(default=None, exclude_if=is_unset)
    """With a segment: the segment type of the bound corpus; `None` takes any."""
    holds: tuple[TypeIri, ...] = Field(
        default=(),
        max_length=MAXIMUM_HELD_CLASSES,
        exclude_if=_no_classes,
        json_schema_extra=_omitted_default,
    )
    """With a change set: the item classes it may hold; empty: any or unknown."""

    def _facets_fit(self, types: tuple[str, ...]) -> None:
        """A facet needs a base that allows it, where the base is a core one."""
        bases = [core_types().base_of(iri) for iri in types]
        for facet, allowed in (
            (self.segment_type is not None, "segment_type"),
            (bool(self.holds), "holds"),
        ):
            if facet and any(
                base is not None and not getattr(REPRESENTATIONS[base], allowed) for base in bases
            ):
                message = f"'{allowed}' qualifies a type whose base does not take it"
                raise ValueError(message)


class TypeRef(_Typed):
    type: TypeIri

    @model_validator(mode="after")
    def _facets_fit_the_base(self) -> Self:
        self._facets_fit((self.type,))
        return self

    @classmethod
    def of_base(cls, base: BaseType, *, many: bool = False) -> TypeRef:
        return cls(type=base.value, many=many)

    @classmethod
    def of_stored(cls, kind: ValueKind) -> TypeRef:
        """The type a stored short name means (W-4, P-2)."""
        stored = stored_type(kind)
        return cls(type=stored.base.value, many=stored.many)


class GivenType(_Typed):
    types: tuple[TypeIri, ...] = Field(min_length=1, max_length=MAXIMUM_GIVEN_CLASSES)

    @model_validator(mode="after")
    def _facets_fit_the_bases(self) -> Self:
        self._facets_fit(self.types)
        return self

    @classmethod
    def of(cls, reference: TypeRef) -> GivenType:
        """What a port gives, as something at hand."""
        return cls(
            types=(reference.type,),
            many=reference.many,
            segment_type=reference.segment_type,
            holds=reference.holds,
        )
