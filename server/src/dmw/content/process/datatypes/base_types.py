"""The base types: the core data types whose values the runtime holds (ADR-0032 D1 as revised
by V2; built provisionally, awaiting acceptance).

A data type is either a kind of thing, a class whose `rdfs:subClassOf` chain reaches
`dmwp:Data`, or a plain value written with an XML Schema datatype (V2), in the process
vocabulary or in an ontology module of a project's pinned closure (`type_model.py`). Each
has exactly one most specific base type, whose values the runtime checks, routes or binds:
a core class typed `dmwp:BaseType` in `dmw-process.ttl`, or a literal type the file lists
with `dmwp:literalType`. `BaseType` names the same set (a test ties the two) and
`REPRESENTATIONS` says how each base's values are held. Projects add meaning by
subclassing a base; a new base is a change here and in the vocabulary, made by the module
that owns its destination.

Stored files keep naming types by their short names: a slot's and a tool's `ValueKind`
(W-4, W-6, P-2) and a tool parameter's type. `stored_type` and `parameter_base` read them
as type references, so their bytes stay as they are.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from dmw.content.process.graph.vocabulary import DMWP, VOCABULARY_FILE
from dmw.content.process.value_kinds import ValueKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.rdf_vocabularies import XSD

if TYPE_CHECKING:
    from collections.abc import Mapping

DATA_CLASS: Final = DMWP.term("Data").value
"""The root of every kind of thing a step takes or gives."""


def _literal_type(name: str) -> str:
    """The XML Schema datatype `name`, which the vocabulary must list as a literal type."""
    iri = XSD[name].value
    if iri not in DMWP.literal_types:
        message = f"xsd:{name} is no dmwp:literalType of {VOCABULARY_FILE}."
        raise DmwError(ErrorCode.INTERNAL_ERROR, message)
    return iri


class BaseType(StrEnum):
    """The base types, by class or datatype IRI."""

    STRING = _literal_type("string")
    DECIMAL = _literal_type("decimal")
    INTEGER = _literal_type("integer")
    BOOLEAN = _literal_type("boolean")
    ANNOTATION = DMWP.term("Annotation").value
    EXTRACTION_RESULT = DMWP.term("ExtractionResult").value
    RECORDED_RESULT = DMWP.term("RecordedResult").value
    TEXT_UNIT = DMWP.term("TextUnit").value
    RANKED_REFERENCE = DMWP.term("RankedReference").value
    TERM_CARD = DMWP.term("TermCard").value
    CHECK_REPORT = DMWP.term("CheckReport").value
    DERIVED_DATA = DMWP.term("DerivedData").value
    WORKSPACE_FILE = DMWP.term("WorkspaceFile").value
    CORPUS_IMPORT = DMWP.term("CorpusImport").value
    RELEASE_REQUEST = DMWP.term("ReleaseRequest").value
    RELEASE = DMWP.term("Release").value
    HTML_PAGE = DMWP.term("HtmlPage").value
    DERIVED_RECORDS = DMWP.term("DerivedRecords").value
    SOURCE_VERSION = DMWP.term("SourceVersion").value
    CHANGE_SET = DMWP.term("ChangeSet").value
    ITEM_VERSION = DMWP.term("ItemVersion").value
    CORPUS_ENTRY = DMWP.term("CorpusEntry").value
    DOCUMENT = DMWP.term("Document").value
    SEGMENT = DMWP.term("Segment").value
    CORPUS = DMWP.term("Corpus").value
    ONTOLOGY_SLICE = DMWP.term("OntologySlice").value
    MEMORY = DMWP.term("Memory").value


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
        BaseType.STRING: Representation(value_kind=ValueKind.TEXT, parameter_type="string"),
        BaseType.DECIMAL: Representation(parameter_type="number"),
        BaseType.INTEGER: Representation(parameter_type="integer"),
        BaseType.BOOLEAN: Representation(parameter_type="boolean"),
        BaseType.ANNOTATION: Representation(value_kind=ValueKind.ANNOTATIONS, listed=True),
        BaseType.EXTRACTION_RESULT: Representation(value_kind=ValueKind.INSTANCE_DATA),
        BaseType.RECORDED_RESULT: Representation(value_kind=ValueKind.RESULT),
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
        BaseType.DERIVED_RECORDS: Representation(value_kind=ValueKind.DERIVED_RECORDS),
        BaseType.SOURCE_VERSION: Representation(binding=True),
        BaseType.CHANGE_SET: Representation(holds=True),
        BaseType.ITEM_VERSION: Representation(value_kind=ValueKind.ITEM),
        BaseType.CORPUS_ENTRY: Representation(binding=True),
        BaseType.DOCUMENT: Representation(binding=True),
        BaseType.SEGMENT: Representation(binding=True, segment_type=True),
        BaseType.CORPUS: Representation(binding=True),
        BaseType.ONTOLOGY_SLICE: Representation(value_kind=ValueKind.TEXT),
        BaseType.MEMORY: Representation(),
    }
)
"""Total over `BaseType`. A base with neither a value kind nor a parameter type takes a
reference text: a binding, a memory by its ID, or a change set DMW makes itself."""


@dataclass(frozen=True, slots=True)
class StoredType:
    """What a stored short name means: a base and whether it holds several values."""

    base: BaseType
    many: bool = False


_STORED_TYPES: Final[Mapping[ValueKind, StoredType]] = MappingProxyType(
    {
        ValueKind.TEXT: StoredType(BaseType.STRING),
        ValueKind.CHOICE: StoredType(BaseType.STRING),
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
        ValueKind.DERIVED_RECORDS: StoredType(BaseType.DERIVED_RECORDS),
        ValueKind.SOURCE_VERSION: StoredType(BaseType.SOURCE_VERSION),
        ValueKind.MEMORY: StoredType(BaseType.MEMORY),
        ValueKind.RESULT: StoredType(BaseType.RECORDED_RESULT),
    }
)

_PARAMETER_BASES: Final[Mapping[str, BaseType]] = MappingProxyType(
    {
        "string": BaseType.STRING,
        "enum": BaseType.STRING,
        "integer": BaseType.INTEGER,
        "number": BaseType.DECIMAL,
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
