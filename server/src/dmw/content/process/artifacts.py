"""Artifacts: curated, versioned files that are not ontology, prompts or steps
(processes.md P-7, ADR-0018), format `dmw-artifact/1`.

Text artifacts are Markdown with a line header, `artifacts/<shard>/<item id>.md`:

    <!-- dmw-artifact/1 -->
    <!-- item_id: 0192f0e2-… -->
    <!-- name: Annotation guideline -->
    <!-- media_type: text/markdown -->
    <!-- schema: markdown -->
    <!-- derived_from: 0192f0a0-…@<commit id> -->

    # Annotation guideline
    …

Structured artifacts are canonical JSON, `artifacts/<shard>/<item id>.json`, with
`format`, `item_id`, `name`, `media_type`, `schema`, `derived_from` and `content`.

`derived_from` lists the exact versions the artifact was made from (a content version, a
label list version), so "bound to the ontology version" (Q-43) is part of the item
version and the conflict check sees what it was made from.

`built` (ADR-0044) says which declared step built a maintained item and the digest of what it
built it from: `<!-- built: <step version> <digest> -->` in text, an object in JSON. Only
DMW's rebuild writes it (`content/process/maintained_items.py`).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType
from typing import TYPE_CHECKING, Annotated, Final, Literal, Self

from pydantic import (
    Field,
    JsonValue,
    StringConstraints,
    ValidationError,
    field_validator,
    model_validator,
)

from dmw.content.domain.canonical_json import canonical_json_bytes
from dmw.content.domain.item_values import ItemName
from dmw.content.process.abox_view import ABOX_VIEW_SCHEMA, AboxView
from dmw.content.process.batch_artifacts import (
    ABOX_BATCH_SCHEMA,
    BATCH_PLAN_SCHEMA,
    BATCH_RUN_SCHEMA,
    AboxBatchContent,
    BatchPlanContent,
    BatchRunContent,
)
from dmw.content.process.bindings import BINDINGS_SCHEMA, ProjectBindings
from dmw.content.process.definition_values import (
    DefinitionModel,
    OptionalOneLineText,
    is_unset,
)
from dmw.content.process.lifecycle import (
    LIFECYCLE_HEADER_KEYS,
    OptionalLifecycle,
    lifecycle_from_header,
)
from dmw.content.process.question_coverage import QUESTION_COVERAGE_SCHEMA, QuestionCoverage
from dmw.content.process.reference_vocabularies import (
    REFERENCE_VOCABULARIES_SCHEMA,
    ReferenceVocabularies,
)
from dmw.content.process.term_properties import TERM_PROPERTIES_SCHEMA, TermProperties
from dmw.content.process.vocabulary_types import KIND_OF_FIELD, KindOf
from dmw.content.process.work_items.boards import WORK_BOARD_SCHEMA, WorkBoard
from dmw.content.process.work_items.modelling_issues import MODELLING_ISSUE_SCHEMA, ModellingIssue
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId
from dmw.kernel.reference_texts import VersionRefText
from dmw.kernel.refs import CollectionVersionRef, SegmentRef, VersionRef

if TYPE_CHECKING:
    from collections.abc import Mapping

ARTIFACT_FORMAT: Final = "dmw-artifact/1"
ANNOTATION_SET_SCHEMA: Final = "dmw-annotation-set/1"
"""The reviewed annotations a run's step proposed as content (processes.md P-7): the record
of that run. Once merged, `few_shot_examples@1` may read it as an annotation example."""
ARTIFACT_TEXT_FILE_START: Final = f"<!-- {ARTIFACT_FORMAT} -->\n".encode()
MAXIMUM_DERIVED_FROM: Final = 1000
"""Bounded, and large enough for a maintained item that reads every module of a large
ontology (ADR-0044); a rebuild that would need more fails with its reason."""
BUILT_FIELD: Final = "built"
_COMMENT_END: Final = "-->"
_HEADER_LINE: Final = re.compile(r"<!-- (?P<key>[a-z_]+): (?P<value>.*) -->")
_SINGLE_KEYS: Final = (
    "item_id",
    "name",
    "description",
    "media_type",
    "schema",
    KIND_OF_FIELD,
    BUILT_FIELD,
)

ARTIFACT_CONTENT_MODELS: Final[Mapping[str, type[DefinitionModel]]] = MappingProxyType(
    {
        BATCH_PLAN_SCHEMA: BatchPlanContent,
        ABOX_BATCH_SCHEMA: AboxBatchContent,
        BATCH_RUN_SCHEMA: BatchRunContent,
        TERM_PROPERTIES_SCHEMA: TermProperties,
        BINDINGS_SCHEMA: ProjectBindings,
        REFERENCE_VOCABULARIES_SCHEMA: ReferenceVocabularies,
        QUESTION_COVERAGE_SCHEMA: QuestionCoverage,
        ABOX_VIEW_SCHEMA: AboxView,
        WORK_BOARD_SCHEMA: WorkBoard,
        MODELLING_ISSUE_SCHEMA: ModellingIssue,
    }
)
"""The artifact schemas whose content DMW checks when an artifact is committed or read."""

ArtifactSchema = Annotated[
    str, StringConstraints(pattern=r"^[a-z][a-z0-9-]{0,62}(/[1-9][0-9]{0,5})?$")
]
"""A known content format such as `markdown` or `dmw-abbreviation-table/1`."""


def _is_derivation_source(text: str) -> str:
    for parse in (VersionRef.parse, CollectionVersionRef.parse, SegmentRef.parse):
        try:
            parse(text)
        except DmwError:
            continue
        return text
    message = f"'{text}' is neither an item version, a content version nor a segment reference"
    raise ValueError(message)


DerivationSource = Annotated[str, StringConstraints(min_length=1, max_length=4096)]
"""An item version, content version or pinned segment the artifact was made from."""


class ArtifactMediaType(StrEnum):
    MARKDOWN = "text/markdown"
    JSON = "application/json"


class BuiltRecord(DefinitionModel):
    """What built a maintained item (ADR-0044): the declared step version, and the digest of
    the declaration and every item version it read (`maintained_items.build_digest`)."""

    step: VersionRefText
    digest: Annotated[str, StringConstraints(pattern=r"^sha256-jcs:[0-9a-f]{64}$")]

    def header_value(self) -> str:
        return f"{self.step} {self.digest}"

    @classmethod
    def from_header(cls, value: str) -> Self:
        step, _, digest = value.partition(" ")
        return cls(step=step, digest=digest)


class ArtifactContent(DefinitionModel):
    kind: Literal["artifact"]
    name: ItemName
    media_type: ArtifactMediaType
    schema_name: ArtifactSchema = Field(alias="schema")
    derived_from: tuple[DerivationSource, ...] = Field(max_length=MAXIMUM_DERIVED_FROM)
    content: JsonValue
    """Markdown text for `text/markdown`; any JSON value for `application/json`."""
    description: OptionalOneLineText = None
    """What the artifact is for, in one sentence (PS-1)."""
    lifecycle: OptionalLifecycle = None
    """`None` is active (process-governance.md PG-6)."""
    kind_of: KindOf = None
    """The more general item this one is a kind of (processes.md P-19); `None` for none."""
    built: Annotated[BuiltRecord | None, Field(exclude_if=is_unset)] = None
    """For a maintained item: the step and digest it was built with (ADR-0044); else `None`."""

    model_config = DefinitionModel.model_config | {"populate_by_name": True}

    @field_validator("derived_from", mode="after")
    @classmethod
    def _sources_are_references(cls, sources: tuple[str, ...]) -> tuple[str, ...]:
        for source in sources:
            _is_derivation_source(source)
        if len(set(sources)) != len(sources):
            message = "a derived_from version is listed twice"
            raise ValueError(message)
        return sources

    @field_validator("name", "description", mode="after")
    @classmethod
    def _header_value_fits_in_a_comment(cls, value: str | None) -> str | None:
        if value is not None and _COMMENT_END in value:
            message = f"an artifact's name or description may not contain '{_COMMENT_END}'"
            raise ValueError(message)
        return value

    @model_validator(mode="after")
    def _content_fits_the_media_type(self) -> Self:
        if self.media_type is ArtifactMediaType.MARKDOWN and not isinstance(self.content, str):
            message = "a text/markdown artifact's content is a string"
            raise ValueError(message)
        model = ARTIFACT_CONTENT_MODELS.get(self.schema_name)
        if model is not None:
            model.model_validate(self.content)
        return self

    @property
    def item_kind(self) -> ProjectItemKind:
        return ProjectItemKind.ARTIFACT

    @property
    def file_suffix(self) -> str:
        return ".md" if self.media_type is ArtifactMediaType.MARKDOWN else ".json"


@dataclass(frozen=True, slots=True)
class StoredArtifact:
    item_id: ItemId
    content: ArtifactContent


def artifact_content_as[Model: DefinitionModel](
    artifact: ArtifactContent, schema: str, model: type[Model]
) -> Model:
    """A structured artifact's content as the model of its schema (`ARTIFACT_CONTENT_MODELS`);
    `DEFINITION_INVALID` if the artifact has another schema."""
    if artifact.schema_name != schema:
        raise DmwError(
            ErrorCode.DEFINITION_INVALID,
            f"The artifact '{artifact.name}' is not of schema {schema}.",
            details={"schema": artifact.schema_name, "expected_schema": schema},
        )
    return model.model_validate(artifact.content)


@dataclass(frozen=True, slots=True)
class AnnotationSetBasis:
    """What a `dmw-annotation-set/1` artifact was made from: its label list version and the
    document versions it annotates (`documents`, else its `document`)."""

    label_list: VersionRef
    documents: tuple[VersionRef, ...]
    annotations: int = 0
    """How many annotations it holds."""


class AnnotationSetFit(StrEnum):
    """Whether an annotation set may be used where accepted annotations are read: the example
    pool, and an annotations input a person fills with a set (#230). Module B's
    `ExampleEligibility` alone decides it; the web app only shows it."""

    FITS = "fits"
    NOT_ACCEPTED = "not_accepted"
    """A draft in an open change set: never accepted (Q-43)."""
    OTHER_LABEL_LIST = "other_label_list"
    """Made with another version of its label list than the content version holds."""
    BEFORE_CUT_OFF = "before_cut_off"
    """Last changed before the project's example cut-off."""
    OTHER_DOCUMENTS = "other_documents"
    """It does not annotate every document version the Run works on."""
    SUPERSEDED = "superseded"
    """A newer set that fits was made from the same documents (R7)."""


def documents_fit(basis: AnnotationSetBasis, subject: frozenset[VersionRef]) -> bool:
    """Whether a set annotates every document version a Run works on; with none, any does."""
    return subject <= frozenset(basis.documents)


def annotation_set_basis(artifact: ArtifactContent) -> AnnotationSetBasis | None:
    """The basis of an annotation set; `None` for another schema or a set without one."""
    content = artifact.content
    if artifact.schema_name != ANNOTATION_SET_SCHEMA or not isinstance(content, dict):
        return None
    label_list, documents = content.get("label_list"), content.get("documents")
    if not documents:
        documents = [content.get("document")]
    if not isinstance(label_list, str) or not isinstance(documents, list):
        return None
    try:
        annotations = content.get("annotations")
        return AnnotationSetBasis(
            label_list=VersionRef.parse(label_list),
            documents=tuple(VersionRef.parse(str(document)) for document in documents),
            annotations=len(annotations) if isinstance(annotations, list) else 0,
        )
    except DmwError:
        return None


def is_artifact_file(content: bytes) -> bool:
    if content.startswith(ARTIFACT_TEXT_FILE_START):
        return True
    if not content.startswith(b"{"):
        return False
    try:
        fields = json.loads(content)
    except ValueError:
        return False
    return isinstance(fields, dict) and fields.get("format") == ARTIFACT_FORMAT


def serialise_artifact(item_id: ItemId, artifact: ArtifactContent) -> bytes:
    if artifact.media_type is ArtifactMediaType.MARKDOWN:
        lines = [
            f"<!-- {ARTIFACT_FORMAT} -->",
            f"<!-- item_id: {item_id} -->",
            f"<!-- name: {artifact.name} -->",
            *(
                ()
                if artifact.description is None
                else (f"<!-- description: {artifact.description} -->",)
            ),
            f"<!-- media_type: {artifact.media_type.value} -->",
            f"<!-- schema: {artifact.schema_name} -->",
            *(f"<!-- derived_from: {source} -->" for source in artifact.derived_from),
            *(
                f"<!-- {key}: {value} -->"
                for key, value in (artifact.lifecycle.header_lines() if artifact.lifecycle else ())
            ),
            *(
                ()
                if artifact.kind_of is None
                else (f"<!-- {KIND_OF_FIELD}: {artifact.kind_of} -->",)
            ),
            *(
                ()
                if artifact.built is None
                else (f"<!-- {BUILT_FIELD}: {artifact.built.header_value()} -->",)
            ),
        ]
        assert isinstance(artifact.content, str)  # noqa: S101 - the model validator holds
        return ("\n".join(lines) + "\n\n").encode() + artifact.content.encode()
    fields: dict[str, JsonValue] = artifact.model_dump(mode="json", by_alias=True)
    fields.pop("kind")
    return canonical_json_bytes({**fields, "format": ARTIFACT_FORMAT, "item_id": str(item_id)})


def parse_artifact(content: bytes) -> StoredArtifact:
    """A stored artifact file; `STORED_CONTENT_INVALID` with every problem if it is not."""
    try:
        if content.startswith(ARTIFACT_TEXT_FILE_START):
            item_id_text, fields = _text_fields(content.decode())
        else:
            loaded = json.loads(content)
            if not isinstance(loaded, dict) or loaded.pop("format", None) != ARTIFACT_FORMAT:
                raise _stored_invalid(["The file is no dmw-artifact/1 JSON object."])
            item_id_text = str(loaded.pop("item_id", ""))
            fields = loaded
        item_id = ItemId.parse(item_id_text)
        artifact = ArtifactContent.model_validate({**fields, "kind": "artifact"})
    except ValidationError as error:
        problems = [
            f"{'.'.join(str(part) for part in problem['loc'])}: {problem['msg']}"
            for problem in error.errors(include_url=False, include_input=False)
        ]
        raise _stored_invalid(problems, cause=error) from error
    except (ValueError, DmwError) as error:
        if isinstance(error, DmwError) and error.code is ErrorCode.STORED_CONTENT_INVALID:
            raise
        raise _stored_invalid([str(error)], cause=error) from error
    return StoredArtifact(item_id=item_id, content=artifact)


def _text_fields(text: str) -> tuple[str, dict[str, JsonValue]]:
    header_text, separator, body = text.partition("\n\n")
    if not separator:
        raise _stored_invalid(["The header is not followed by an empty line."])
    single: dict[str, str] = {}
    derived_from: list[JsonValue] = []
    for number, line in enumerate(header_text.split("\n")[1:], start=2):
        match = _HEADER_LINE.fullmatch(line)
        if match is None:
            raise _stored_invalid([f"Header line {number} is not '<!-- key: value -->'."])
        key, value = match.group("key"), match.group("value")
        if key == "derived_from":
            derived_from.append(value)
        elif key in (*_SINGLE_KEYS, *LIFECYCLE_HEADER_KEYS) and key not in single:
            single[key] = value
        else:
            raise _stored_invalid([f"Header line {number} has an unknown or repeated key."])
    item_id = single.pop("item_id", "")
    built = single.pop(BUILT_FIELD, None)
    lifecycle = lifecycle_from_header(single)
    header = {key: value for key, value in single.items() if key not in LIFECYCLE_HEADER_KEYS}
    return item_id, {
        **header,
        "derived_from": derived_from,
        "content": body,
        "lifecycle": lifecycle,
        **({} if built is None else {BUILT_FIELD: BuiltRecord.from_header(built).model_dump()}),
    }


def _stored_invalid(problems: list[str], *, cause: BaseException | None = None) -> DmwError:
    return DmwError(
        ErrorCode.STORED_CONTENT_INVALID,
        f"A stored file does not match the format {ARTIFACT_FORMAT}.",
        details={"format": ARTIFACT_FORMAT, "problems": list(problems)},
        cause=cause,
    )
