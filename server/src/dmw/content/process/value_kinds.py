"""Value kinds: the one closed set of what step parts, tool inputs and tool outputs hold
(processes.md P-2, workflows.md W-6).

The first four kinds are W-6's step parts. The others are values tools read and write. A
selector renders a value of one kind (P-6), a tool declares the kinds each input accepts
and the kind of each output, and a Workflow binds a part to a slot only if the kinds fit.

Where each kind goes when a tool step produces it is explicit (`OUTPUT_DESTINATIONS`,
Q-43): values stay in the Thread log, content annotations and proposed items go into
change sets of project content, a corpus import goes into a change set of the Thread's
corpus (Q-30), derived data stays on the host's PC with only its manifest in the log, and
an HTML page stays in the log, its uploaded file kept by module C. Agent steps keep their
routes (W-6; extraction annotations go to module D through the knowledge handoff).

A value kind is a stored short name: slots and tools name what they take and give by it,
and Thread log values record it. What a step or Workflow input or output can be is an open
data type of the process ontology (ADR-0032 D1); each value kind means one of its base
types (`datatypes/base_types.py`), and the adapters here check those bases' values.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType
from typing import TYPE_CHECKING, Annotated, Final

from pydantic import (
    AfterValidator,
    Field,
    JsonValue,
    StringConstraints,
    TypeAdapter,
    ValidationError,
)

from dmw.content.corpus.source_scopes import MetadataText
from dmw.content.domain.segmentation import SegmentationConfiguration
from dmw.content.process.definition_values import DefinitionModel, VersionRefText
from dmw.content.process.release_values import ReleaseRequestValue, ReleaseValue
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.kernel.reference_texts import ResultKeyText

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
    INSTANCE_DATA = "instance_data"
    """Instance data with its evidence (knowledge-data.md K-9): `{document, model,
    statements}`."""
    CHANGE_SET = "change_set"
    TEXT_UNITS = "text_units"
    """Ordered text units, each with a map back to the text it was made from."""
    ITEM = "item"
    """One item version: `{ref, kind, content}`."""
    ITEM_REFS = "item_refs"
    """A ranked list of `{ref, score}`, best first, each optionally with what it refers to,
    a label and a snippet, so the Thread shows it as a list with links (`RankedReference`)."""
    TERM_CARDS = "term_cards"
    """Ontology term cards (content D-15)."""
    CHECK_REPORT = "check_report"
    """The check contract's report (checks.md)."""
    DERIVED = "derived"
    """`{kind, digest, manifest}` of derived data kept on the host's PC (ADR-0018)."""
    WORKSPACE_FILE = "workspace_file"
    """`{path}`: one file in the host's opted-in workspace, by relative path (Q-81). The
    file never leaves the PC; the run records its SHA-256."""
    CORPUS_IMPORT = "corpus_import"
    """Documents for the Thread's corpus, as an uploaded JSON Lines file (content D-7)."""
    SOURCE_VERSION = "source_version"
    """One commit of a hosted source, `<collection id>@<commit>`, with the paths a tool
    reads. The connector materialises exactly that commit's selected files and checks the
    commit ID before the run (ADR-0022)."""
    RELEASE_REQUEST = "release_request"
    """What a release is made of, filled step by step (`release_values.py`, ADR-0026 slice
    3b): the model version and the accepted results, then the metadata, then where it goes."""
    RELEASE = "release"
    """A dataset version a release step made: `{dataset_id, version, title}`."""
    HTML_PAGE = "html_page"
    """A static HTML page a tool rendered, as an uploaded file the server keeps with the
    output: `{title, page}`. The web app shows it only in a sandboxed frame."""
    DERIVED_RECORDS = "derived_records"
    """Derived records a tool made, one per document version of the Thread's corpus version,
    as an uploaded JSON Lines file module B keeps as opaque bytes: `{kind, identity,
    records, record_count}` (`content/derived_records`). A later step reads exact records
    through the `derived_records@1` selector."""
    MEMORY = "memory"
    """A memory, by the ID module C's memories service gave it (ADR-0031 D5): what a keep
    step gives and a memory review reads (`dmwp:Memory`)."""
    RESULT = "result"
    """A recorded result, by its key `<thread id>#<entry number>[/r<n>]` (the kernel's
    `ResultKey`): what an acceptance step decides when a run is given one (A8,
    `dmwp:ResultReference`)."""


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
    CORPUS_CHANGE_SET = "corpus_change_set"
    """Proposed as an import into the Thread's corpus, in a change set of that corpus that
    a curator merges (Q-30); the value in the log names the uploaded file by digest."""
    CORPUS_DERIVED_RECORDS = "corpus_derived_records"
    """Kept by module B as derived records of the Thread's corpus version, regenerable and
    outside the project checkpoint; the value in the log names the uploaded file by digest."""


OUTPUT_DESTINATIONS: Final[Mapping[ValueKind, OutputDestination]] = MappingProxyType(
    {
        ValueKind.TEXT: OutputDestination.THREAD_LOG,
        ValueKind.CHOICE: OutputDestination.THREAD_LOG,
        ValueKind.ANNOTATIONS: OutputDestination.CONTENT_CHANGE_SET,
        ValueKind.INSTANCE_DATA: OutputDestination.THREAD_LOG,
        ValueKind.CHANGE_SET: OutputDestination.CONTENT_CHANGE_SET,
        ValueKind.TEXT_UNITS: OutputDestination.THREAD_LOG,
        ValueKind.ITEM: OutputDestination.THREAD_LOG,
        ValueKind.ITEM_REFS: OutputDestination.THREAD_LOG,
        ValueKind.TERM_CARDS: OutputDestination.THREAD_LOG,
        ValueKind.CHECK_REPORT: OutputDestination.THREAD_LOG,
        ValueKind.DERIVED: OutputDestination.HOST_DERIVED_DATA,
        ValueKind.WORKSPACE_FILE: OutputDestination.THREAD_LOG,
        ValueKind.CORPUS_IMPORT: OutputDestination.CORPUS_CHANGE_SET,
        ValueKind.SOURCE_VERSION: OutputDestination.THREAD_LOG,
        ValueKind.RELEASE_REQUEST: OutputDestination.THREAD_LOG,
        ValueKind.RELEASE: OutputDestination.THREAD_LOG,
        ValueKind.HTML_PAGE: OutputDestination.THREAD_LOG,
        ValueKind.DERIVED_RECORDS: OutputDestination.CORPUS_DERIVED_RECORDS,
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


class RankedTarget(StrEnum):
    """What a ranked reference names, so the app can link it."""

    DOCUMENT = "document"
    SEGMENT = "segment"
    ITEM = "item"
    TERM = "term"


class RankedReference(DefinitionModel):
    """One result of a ranking: any search, match or selection a tool makes."""

    ref: UnitReference
    score: Annotated[float, Field(allow_inf_nan=False)]
    refers_to: RankedTarget | None = None
    """`None`: read from the form of `ref` (an absolute IRI names a term, otherwise a `#` a
    segment and anything else a document version)."""
    label: Annotated[str, StringConstraints(min_length=1, max_length=500)] | None = None
    """A short name to show instead of the reference."""
    snippet: Annotated[str, StringConstraints(min_length=1, max_length=2000)] | None = None
    """The text that matched, or its start, to show under the label."""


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


MAXIMUM_WORKSPACE_PATH_LENGTH: Final = 1000
_WINDOWS_FORBIDDEN_CHARACTERS: Final = frozenset('\\:*?"<>|')


def _workspace_path(text: str) -> str:
    if (
        not text
        or len(text) > MAXIMUM_WORKSPACE_PATH_LENGTH
        or any(part in {"", ".", ".."} for part in text.split("/"))
        or any(
            ord(character) < 0x20 or character in _WINDOWS_FORBIDDEN_CHARACTERS
            for character in text
        )
    ):
        message = (
            "a workspace path is relative, with '/' between its parts, and has no empty, '.' "
            "or '..' part and no character Windows refuses in file names"
        )
        raise ValueError(message)
    return text


WorkspacePath = Annotated[str, AfterValidator(_workspace_path)]
"""A path relative to a workspace, with `/` between parts. The connector still resolves it
inside the workspace, links included."""


MAXIMUM_FILE_METADATA_ENTRIES: Final = 100


class WorkspaceFileValue(DefinitionModel):
    path: WorkspacePath
    metadata: dict[MetadataText, MetadataText] = Field(
        default_factory=dict, max_length=MAXIMUM_FILE_METADATA_ENTRIES
    )
    """Key-value facts about the file, as a corpus document's metadata: what a person or a
    start gives with it, or what a step read out of it. A step's output with the path of one
    of its own `workspace_file` inputs describes that input (`described_file`)."""


def described_file[T](path: str, inputs: Mapping[str, T], output: T) -> T:
    """What a step's `workspace_file` output describes: the step's own input of that path,
    which it read, or otherwise the output itself."""
    return inputs.get(path, output)


class UploadedFile(DefinitionModel):
    """A file the connector uploaded for an output, named by its content."""

    sha256: Sha256Text
    size_bytes: Annotated[int, Field(ge=1)]


class CorpusImportValue(DefinitionModel):
    """Documents a tool made for the Thread's corpus."""

    documents: UploadedFile
    """JSON Lines, one `{key, text, metadata, segments}` record per line (content D-7)."""
    document_count: Annotated[int, Field(ge=1)]
    segmentation: SegmentationConfiguration | None
    """A new segmentation for the corpus with this import, or `None` to keep its own."""


class HtmlPageValue(DefinitionModel):
    """A page a tool rendered for people to read, such as a viewer's snapshot of data."""

    title: Annotated[str, StringConstraints(min_length=1, max_length=200)]
    page: UploadedFile
    """One self-contained UTF-8 HTML document."""


RECORD_KIND_TEXT_PATTERN: Final = r"^[a-z][a-z0-9_-]{0,62}/[1-9][0-9]{0,5}$"


class DerivedRecordsValue(DefinitionModel):
    """Records a tool made for documents of the Thread's corpus version."""

    kind: Annotated[str, StringConstraints(pattern=RECORD_KIND_TEXT_PATTERN)]
    """The records' format and version, such as `corpus-vectors/1`."""
    identity: dict[str, JsonValue] = Field(min_length=1)
    """What made them, as the tool states it: two equal identities share records."""
    records: UploadedFile
    """JSON Lines: first `{format: "dmw-derived-records/1", kind, identity}`, then one
    `{document, data}` per record, `data` the record's bytes in base64."""
    record_count: Annotated[int, Field(ge=0)]


@dataclass(frozen=True, slots=True)
class ValueUpload:
    """A kind whose bulk is a file the connector uploads (P-7): the tool writes
    `{"file": <path under out/>}` in `field`, and the recorded value holds the uploaded
    file's `{sha256, size_bytes}` there instead."""

    field: str
    media_type: str
    streamed: bool = False
    """The server reads the file line by line, never whole, so a larger bound applies
    (`threads.tools.maximum_streamed_upload_bytes`)."""


UPLOADED_VALUE_KINDS: Final[Mapping[ValueKind, ValueUpload]] = MappingProxyType(
    {
        ValueKind.CORPUS_IMPORT: ValueUpload(field="documents", media_type="application/x-ndjson"),
        ValueKind.HTML_PAGE: ValueUpload(field="page", media_type="text/html"),
        ValueKind.DERIVED_RECORDS: ValueUpload(
            field="records", media_type="application/x-ndjson", streamed=True
        ),
    }
)


class CheckReportValue(DefinitionModel):
    model_config = DefinitionModel.model_config | {"extra": "allow"}

    status: Annotated[str, StringConstraints(min_length=1, max_length=50)]


_VALUE_ADAPTERS: Final[Mapping[ValueKind, TypeAdapter[object]]] = MappingProxyType(
    {
        ValueKind.TEXT: TypeAdapter(str),
        ValueKind.CHOICE: TypeAdapter(Annotated[str, StringConstraints(min_length=1)]),
        ValueKind.ANNOTATIONS: TypeAdapter(tuple[dict[str, JsonValue], ...]),
        ValueKind.INSTANCE_DATA: TypeAdapter(dict[str, JsonValue]),
        ValueKind.TEXT_UNITS: TypeAdapter(tuple[TextUnit, ...]),
        ValueKind.ITEM: TypeAdapter(ItemValue),
        ValueKind.ITEM_REFS: TypeAdapter(tuple[RankedReference, ...]),
        ValueKind.TERM_CARDS: TypeAdapter(tuple[TermCardValue, ...]),
        ValueKind.CHECK_REPORT: TypeAdapter(CheckReportValue),
        ValueKind.DERIVED: TypeAdapter(DerivedDataReference),
        ValueKind.WORKSPACE_FILE: TypeAdapter(WorkspaceFileValue),
        ValueKind.CORPUS_IMPORT: TypeAdapter(CorpusImportValue),
        ValueKind.RELEASE_REQUEST: TypeAdapter(ReleaseRequestValue),
        ValueKind.RELEASE: TypeAdapter(ReleaseValue),
        ValueKind.HTML_PAGE: TypeAdapter(HtmlPageValue),
        ValueKind.DERIVED_RECORDS: TypeAdapter(DerivedRecordsValue),
    }
)
"""Tools produce and accept these kinds. `change_set` values are made by DMW itself
(`propose_change_set`, a step's `propose`); a tool may output one only as a staged revision
of a change set its step was given, whose edits DMW commits there (`staged_change_sets.py`,
workflow-design-proposal.md 0.4, G-C1). A tool is never given a change set by value."""

_GIVEN_REFERENCES: Final[Mapping[ValueKind, TypeAdapter[str]]] = MappingProxyType(
    {
        ValueKind.RESULT: TypeAdapter(ResultKeyText),
    }
)
"""Kinds a start gives by a reference to something DMW recorded, never as a value a tool
makes or takes: B checks the reference's form here, and the kind's owner resolves the value
it names and freezes it (A8: module C's acceptance step decides the result a key names).
Another such kind is one more entry."""


def value_problems(kind: ValueKind, value: JsonValue) -> tuple[str, ...]:
    """Why `value` is not a value of `kind` a tool makes or takes; empty if it is."""
    return _problems(_VALUE_ADAPTERS.get(kind), kind, value)


def given_value_problems(kind: ValueKind, value: JsonValue) -> tuple[str, ...]:
    """Why `value`, given for an input, is not one of `kind`: a reference to something DMW
    recorded by its form (`_GIVEN_REFERENCES`), any other value as a tool's (`value_problems`)."""
    reference = _GIVEN_REFERENCES.get(kind)
    return value_problems(kind, value) if reference is None else _problems(reference, kind, value)


def _problems(
    adapter: TypeAdapter[object] | TypeAdapter[str] | None, kind: ValueKind, value: JsonValue
) -> tuple[str, ...]:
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


def tool_output_kinds() -> frozenset[ValueKind]:
    """The kinds a tool may produce: those, and a staged revision of a change set it was
    given (`staged_change_sets.py`)."""
    return tool_value_kinds() | {ValueKind.CHANGE_SET}
