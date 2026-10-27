"""The base types: the core data types whose values the runtime holds (ADR-0032 D1; built
provisionally, awaiting acceptance).

A data type is a class whose `rdfs:subClassOf` chain reaches `dmwp:Data`, in the process
vocabulary or in an ontology module of a project's pinned closure (`type_model.py`). Each
has exactly one most specific base type: a core class, typed `dmwp:BaseType` in
`dmw-process.ttl`, whose values the runtime checks, routes or binds. `BaseType` names the
same set (a test ties the two) and `REPRESENTATIONS` says how each base's values are held.
Projects add meaning by subclassing a base; a new base is a change here and in the
vocabulary, made by the module that owns its destination.

Stored files keep naming types by their short names: a slot's and a tool's `ValueKind`
(W-4, W-6, P-2) and a tool parameter's type. `stored_type` and `parameter_base` read them
as type references, so their bytes stay as they are.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from dmw.content.process.graph.vocabulary import PROCESS_NAMESPACE
from dmw.content.process.value_kinds import ValueKind

if TYPE_CHECKING:
    from collections.abc import Mapping

_P: Final = PROCESS_NAMESPACE
DATA_CLASS: Final = f"{_P}Data"
"""The root of every data type."""


class BaseType(StrEnum):
    """The base types, by class IRI."""

    TEXT = f"{_P}Text"
    CHOICE = f"{_P}Choice"
    NUMBER = f"{_P}Number"
    INTEGER = f"{_P}Integer"
    BOOLEAN = f"{_P}Boolean"
    ANNOTATION = f"{_P}Annotation"
    EXTRACTION_RESULT = f"{_P}ExtractionResult"
    TEXT_UNIT = f"{_P}TextUnit"
    RANKED_REFERENCE = f"{_P}RankedReference"
    TERM_CARD = f"{_P}TermCard"
    CHECK_REPORT = f"{_P}CheckReport"
    DERIVED_DATA = f"{_P}DerivedData"
    WORKSPACE_FILE = f"{_P}WorkspaceFile"
    CORPUS_IMPORT = f"{_P}CorpusImport"
    RELEASE_REQUEST = f"{_P}ReleaseRequest"
    RELEASE = f"{_P}Release"
    HTML_PAGE = f"{_P}HtmlPage"
    SOURCE_VERSION = f"{_P}SourceVersion"
    CHANGE_SET = f"{_P}ChangeSet"
    ITEM_VERSION = f"{_P}ItemVersion"
    CORPUS_ENTRY = f"{_P}CorpusEntry"
    DOCUMENT = f"{_P}Document"
    SEGMENT = f"{_P}Segment"
    CORPUS = f"{_P}Corpus"
    MODEL_ROUTE = f"{_P}ModelRoute"


@dataclass(frozen=True, slots=True)
class Representation:
    """How the runtime holds one value of a base type."""

    value_kind: ValueKind | None = None
    """The value kind whose adapter checks a value (`value_kinds.value_problems`)."""
    listed: bool = False
    """The value kind holds a list of these values: one value is checked as a list of one."""
    parameter_type: str | None = None
    """The tool parameter type (P-2) a plain value of it has, which also checks it."""
    binding: bool = False
    """A Thread binding a selector reads (W-5): filled from the context, never typed in."""
    segment_type: bool = False
    """A port of it may name the segment type it takes."""
    holds: bool = False
    """A port of it may name the item classes it may hold."""


REPRESENTATIONS: Final[Mapping[BaseType, Representation]] = MappingProxyType(
    {
        BaseType.TEXT: Representation(value_kind=ValueKind.TEXT, parameter_type="string"),
        BaseType.CHOICE: Representation(value_kind=ValueKind.CHOICE),
        BaseType.NUMBER: Representation(parameter_type="number"),
        BaseType.INTEGER: Representation(parameter_type="integer"),
        BaseType.BOOLEAN: Representation(parameter_type="boolean"),
        BaseType.ANNOTATION: Representation(value_kind=ValueKind.ANNOTATIONS, listed=True),
        BaseType.EXTRACTION_RESULT: Representation(value_kind=ValueKind.INSTANCE_DATA),
        BaseType.TEXT_UNIT: Representation(value_kind=ValueKind.TEXT_UNITS, listed=True),
        BaseType.RANKED_REFERENCE: Representation(value_kind=ValueKind.ITEM_REFS, listed=True),
        BaseType.TERM_CARD: Representation(value_kind=ValueKind.TERM_CARDS, listed=True),
        BaseType.CHECK_REPORT: Representation(value_kind=ValueKind.CHECK_REPORT),
        BaseType.DERIVED_DATA: Representation(value_kind=ValueKind.DERIVED),
        BaseType.WORKSPACE_FILE: Representation(value_kind=ValueKind.WORKSPACE_FILE),
        BaseType.CORPUS_IMPORT: Representation(value_kind=ValueKind.CORPUS_IMPORT),
        BaseType.RELEASE_REQUEST: Representation(value_kind=ValueKind.RELEASE_REQUEST),
        BaseType.RELEASE: Representation(value_kind=ValueKind.RELEASE),
        BaseType.HTML_PAGE: Representation(value_kind=ValueKind.HTML_PAGE),
        BaseType.SOURCE_VERSION: Representation(binding=True),
        BaseType.CHANGE_SET: Representation(holds=True),
        BaseType.ITEM_VERSION: Representation(value_kind=ValueKind.ITEM),
        BaseType.CORPUS_ENTRY: Representation(binding=True),
        BaseType.DOCUMENT: Representation(binding=True),
        BaseType.SEGMENT: Representation(binding=True, segment_type=True),
        BaseType.CORPUS: Representation(binding=True),
        BaseType.MODEL_ROUTE: Representation(binding=True),
    }
)
"""Total over `BaseType`. A base with neither a value kind nor a parameter type takes a
reference text: a binding, or a change set DMW makes itself."""


@dataclass(frozen=True, slots=True)
class StoredType:
    """What a stored short name means: a base and whether it holds several values."""

    base: BaseType
    many: bool = False


_STORED_TYPES: Final[Mapping[ValueKind, StoredType]] = MappingProxyType(
    {
        ValueKind.TEXT: StoredType(BaseType.TEXT),
        ValueKind.CHOICE: StoredType(BaseType.CHOICE),
        ValueKind.ANNOTATIONS: StoredType(BaseType.ANNOTATION, many=True),
        ValueKind.INSTANCE_DATA: StoredType(BaseType.EXTRACTION_RESULT),
        ValueKind.CHANGE_SET: StoredType(BaseType.CHANGE_SET),
        ValueKind.TEXT_UNITS: StoredType(BaseType.TEXT_UNIT, many=True),
        ValueKind.ITEM: StoredType(BaseType.ITEM_VERSION),
        ValueKind.ITEM_REFS: StoredType(BaseType.RANKED_REFERENCE, many=True),
        ValueKind.TERM_CARDS: StoredType(BaseType.TERM_CARD, many=True),
        ValueKind.CHECK_REPORT: StoredType(BaseType.CHECK_REPORT),
        ValueKind.DERIVED: StoredType(BaseType.DERIVED_DATA),
        ValueKind.WORKSPACE_FILE: StoredType(BaseType.WORKSPACE_FILE),
        ValueKind.CORPUS_IMPORT: StoredType(BaseType.CORPUS_IMPORT),
        ValueKind.RELEASE_REQUEST: StoredType(BaseType.RELEASE_REQUEST),
        ValueKind.RELEASE: StoredType(BaseType.RELEASE),
        ValueKind.HTML_PAGE: StoredType(BaseType.HTML_PAGE),
        ValueKind.SOURCE_VERSION: StoredType(BaseType.SOURCE_VERSION),
    }
)

_PARAMETER_BASES: Final[Mapping[str, BaseType]] = MappingProxyType(
    {
        "string": BaseType.TEXT,
        "enum": BaseType.TEXT,
        "integer": BaseType.INTEGER,
        "number": BaseType.NUMBER,
        "boolean": BaseType.BOOLEAN,
    }
)
"""An `enum` parameter takes text from its values; the parameter's contract checks them."""


def stored_type(kind: ValueKind) -> StoredType:
    """The type a stored short name means (total over `ValueKind`)."""
    return _STORED_TYPES[kind]


def parameter_base(parameter_type: str) -> BaseType:
    """The base of a tool parameter's type (P-2)."""
    return _PARAMETER_BASES[parameter_type]


def binding_bases() -> frozenset[BaseType]:
    return frozenset(base for base, held in REPRESENTATIONS.items() if held.binding)
