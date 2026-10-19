"""Value kinds: the one closed set of what step parts, tool inputs and tool outputs hold
(processes.md P-2, workflows.md W-6).

The first four kinds are W-6's step parts. The others are values tools read and write. A
selector renders a value of one kind (P-6), a tool declares the kinds each input accepts
and the kind of each output, and a Workflow binds a part to a slot only if the kinds fit.

Where each kind goes when a tool step produces it is explicit (`OUTPUT_DESTINATIONS`,
Q-43): values stay in the Thread log, content annotations and proposed items go into
change sets of project content, and derived data stays on the host's PC with only its
manifest in the log. Agent steps keep their routes (W-6; extraction annotations go to
module D through the knowledge handoff).
"""

from __future__ import annotations

from enum import StrEnum
from types import MappingProxyType
from typing import TYPE_CHECKING, Annotated, Final

from pydantic import Field, JsonValue, StringConstraints, TypeAdapter, ValidationError

from dmw.content.process.definition_values import DefinitionModel, VersionRefText
from dmw.content.project.item_kinds import ProjectItemKind

if TYPE_CHECKING:
    from collections.abc import Mapping

Sha256Text = Annotated[str, StringConstraints(pattern=r"^sha256:[0-9a-f]{64}$")]
"""`sha256:` and 64 lowercase hexadecimal digits."""

UnitReference = Annotated[str, StringConstraints(min_length=1, max_length=2000)]
"""A `SegmentRef`, a `VersionRef` or an absolute IRI, in its text form."""


class ValueKind(StrEnum):
    TEXT = "text"
    CHOICE = "choice"
    ANNOTATIONS = "annotations"
    CHANGE_SET = "change_set"
    TEXT_UNITS = "text_units"
    """Ordered text units, each with a map back to the text it was made from."""
    ITEM = "item"
    """One item version: `{ref, kind, content}`."""
    ITEM_REFS = "item_refs"
    """A ranked list of `{ref, score}`."""
    TERM_CARDS = "term_cards"
    """Ontology term cards (content D-15)."""
    CHECK_REPORT = "check_report"
    """The check contract's report (checks.md)."""
    DERIVED = "derived"
    """`{kind, digest, manifest}` of derived data kept on the host's PC (ADR-0018)."""


class OutputDestination(StrEnum):
    """Where a produced value of a kind ends up (processes.md P-7, Q-43)."""

    THREAD_LOG = "thread_log"
    """A `step_output` entry; a later human step may review it."""
    CONTENT_CHANGE_SET = "content_change_set"
    """Proposed as an item edit in a change set of project content, reviewed by curators.
    Content annotations go here (Q-43): reviewed, versioned and bound to the versions they
    were made from, so a tool step must `propose` such an output."""
    HOST_DERIVED_DATA = "host_derived_data"
    """Bytes on the host's PC by digest; only the manifest is in the Thread log."""


OUTPUT_DESTINATIONS: Final[Mapping[ValueKind, OutputDestination]] = MappingProxyType(
    {
        ValueKind.TEXT: OutputDestination.THREAD_LOG,
        ValueKind.CHOICE: OutputDestination.THREAD_LOG,
        ValueKind.ANNOTATIONS: OutputDestination.CONTENT_CHANGE_SET,
        ValueKind.CHANGE_SET: OutputDestination.CONTENT_CHANGE_SET,
        ValueKind.TEXT_UNITS: OutputDestination.THREAD_LOG,
        ValueKind.ITEM: OutputDestination.THREAD_LOG,
        ValueKind.ITEM_REFS: OutputDestination.THREAD_LOG,
        ValueKind.TERM_CARDS: OutputDestination.THREAD_LOG,
        ValueKind.CHECK_REPORT: OutputDestination.THREAD_LOG,
        ValueKind.DERIVED: OutputDestination.HOST_DERIVED_DATA,
    }
)
"""For tool step outputs. An `item` output a step `propose`s goes to a change set instead
(P-7); every other kind's destination is fixed here."""


class SourceSpan(DefinitionModel):
    """A span of a text unit's text and the span of the original it was made from."""

    start: Annotated[int, Field(ge=0)]
    end: Annotated[int, Field(ge=0)]
    original_start: Annotated[int, Field(ge=0)]
    original_end: Annotated[int, Field(ge=0)]


class TextUnit(DefinitionModel):
    unit: UnitReference
    text: str
    text_sha256: Sha256Text
    """`sha256:` of the UTF-8 bytes of `text`."""
    source_map: tuple[SourceSpan, ...]
    """Empty when `text` is the original text."""


class ItemValue(DefinitionModel):
    ref: VersionRefText | None = None
    """`None` for an item a tool made and a step proposes as new: it has no version yet."""
    kind: ProjectItemKind
    content: JsonValue
    """The item's content as the API shows it (`ItemContent`)."""


class RankedReference(DefinitionModel):
    ref: UnitReference
    score: float


class DerivedDataReference(DefinitionModel):
    kind: Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_-]{0,62}(/[1-9][0-9]*)?$")]
    digest: Sha256Text
    """The digest of the manifest's canonical JSON: the identity of the data."""
    manifest: dict[str, JsonValue]


class TermCardValue(DefinitionModel):
    """One term card. Fields beyond the IRI depend on the project's configured annotation
    properties, so they are kept as given."""

    model_config = DefinitionModel.model_config | {"extra": "allow"}

    iri: Annotated[str, StringConstraints(min_length=1, max_length=2000)]


class CheckReportValue(DefinitionModel):
    model_config = DefinitionModel.model_config | {"extra": "allow"}

    status: Annotated[str, StringConstraints(min_length=1, max_length=50)]


_VALUE_ADAPTERS: Final[Mapping[ValueKind, TypeAdapter[object]]] = MappingProxyType(
    {
        ValueKind.TEXT: TypeAdapter(str),
        ValueKind.CHOICE: TypeAdapter(Annotated[str, StringConstraints(min_length=1)]),
        ValueKind.ANNOTATIONS: TypeAdapter(tuple[dict[str, JsonValue], ...]),
        ValueKind.TEXT_UNITS: TypeAdapter(tuple[TextUnit, ...]),
        ValueKind.ITEM: TypeAdapter(ItemValue),
        ValueKind.ITEM_REFS: TypeAdapter(tuple[RankedReference, ...]),
        ValueKind.TERM_CARDS: TypeAdapter(tuple[TermCardValue, ...]),
        ValueKind.CHECK_REPORT: TypeAdapter(CheckReportValue),
        ValueKind.DERIVED: TypeAdapter(DerivedDataReference),
    }
)
"""`change_set` values are made by DMW itself (`propose_change_set`, a step's `propose`);
tools produce and accept the other kinds."""


def value_problems(kind: ValueKind, value: JsonValue) -> tuple[str, ...]:
    """Why `value` is not a value of `kind`; empty if it is."""
    adapter = _VALUE_ADAPTERS.get(kind)
    if adapter is None:
        return (f"A tool cannot produce a '{kind.value}' value.",)
    try:
        adapter.validate_python(value, strict=False)
    except ValidationError as error:
        return tuple(
            f"{'.'.join(str(part) for part in problem['loc']) or 'value'}: {problem['msg']}"
            for problem in error.errors(include_url=False, include_input=False)
        )
    return ()


def tool_value_kinds() -> frozenset[ValueKind]:
    """The kinds a tool may accept or produce."""
    return frozenset(_VALUE_ADAPTERS)
