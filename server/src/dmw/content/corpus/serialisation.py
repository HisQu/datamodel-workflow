"""Deterministic file formats of a corpus repository (D-4).

`dmw-corpus/1` (`corpus.json`) and `dmw-corpus-document/1` (one file per document) are
UTF-8 JSON with sorted keys, two-space indent, non-ASCII characters as they are and one
trailing newline. Item files hold no timestamps or import facts. So equal content always
gives equal bytes and the same blob ID, and only changed documents get new hashes.

Parsing is strict: a stored file that does not match its format is
`STORED_CONTENT_INVALID`, never read past.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from types import MappingProxyType
from typing import TYPE_CHECKING, Final, Literal

from pydantic import BaseModel, ConfigDict, ValidationError

from dmw.content.model.documents import CorpusDocument, Segment
from dmw.content.model.segmentation import SegmentationConfiguration
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import CollectionId, ItemId

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.kernel.ids import TypedIdentifier

CORPUS_MANIFEST_FORMAT: Final = "dmw-corpus/1"
CORPUS_DOCUMENT_FORMAT: Final = "dmw-corpus-document/1"


@dataclass(frozen=True, slots=True)
class CorpusManifest:
    """What `corpus.json` says: which corpus this is and how it is segmented."""

    collection_id: CollectionId
    segmentation: SegmentationConfiguration


def canonical_json_bytes(value: JsonValue) -> bytes:
    """The one byte form of a JSON value that DMW writes."""
    text = json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
    return f"{text}\n".encode()


def serialise_document(document: CorpusDocument) -> bytes:
    return canonical_json_bytes(
        {
            "format": CORPUS_DOCUMENT_FORMAT,
            "item_id": str(document.item_id),
            "key": document.key,
            "metadata": dict(document.metadata),
            "text": document.text,
            "segments": _segment_value(document.root_segment),
        }
    )


def parse_document(content: bytes) -> CorpusDocument:
    stored = _parse_stored(_StoredDocument, content, CORPUS_DOCUMENT_FORMAT)
    root_segment = stored.segments.to_segment()
    if (root_segment.start, root_segment.end) != (0, len(stored.text)):
        raise DmwError(
            ErrorCode.STORED_CONTENT_INVALID,
            "A stored document's top segment does not span its whole text.",
            details={"format": CORPUS_DOCUMENT_FORMAT},
        )
    _check_span(root_segment, start=0, end=len(stored.text))
    return CorpusDocument(
        item_id=_stored_identifier(ItemId, stored.item_id, CORPUS_DOCUMENT_FORMAT),
        key=stored.key,
        metadata=MappingProxyType(dict(stored.metadata)),
        text=stored.text,
        root_segment=root_segment,
    )


def serialise_manifest(manifest: CorpusManifest) -> bytes:
    return canonical_json_bytes(
        {
            "format": CORPUS_MANIFEST_FORMAT,
            "collection_id": str(manifest.collection_id),
            "segmentation": manifest.segmentation.model_dump(mode="json"),
        }
    )


def parse_manifest(content: bytes) -> CorpusManifest:
    stored = _parse_stored(_StoredManifest, content, CORPUS_MANIFEST_FORMAT)
    return CorpusManifest(
        collection_id=_stored_identifier(
            CollectionId, stored.collection_id, CORPUS_MANIFEST_FORMAT
        ),
        segmentation=stored.segmentation,
    )


def _stored_identifier[IdentifierT: TypedIdentifier](
    identifier_type: type[IdentifierT], text: str, file_format: str
) -> IdentifierT:
    try:
        return identifier_type.parse(text)
    except DmwError as error:
        raise DmwError(
            ErrorCode.STORED_CONTENT_INVALID,
            f"A stored file of format {file_format} holds an invalid identifier.",
            details={"format": file_format},
            cause=error,
        ) from error


def _segment_value(segment: Segment) -> JsonValue:
    return {
        "type": segment.segment_type,
        "ordinal": segment.ordinal,
        "start": segment.start,
        "end": segment.end,
        "children": [_segment_value(child) for child in segment.children],
    }


class _StoredModel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)


class _StoredSegment(_StoredModel):
    type: str
    ordinal: int | None
    start: int
    end: int
    children: tuple[_StoredSegment, ...]

    def to_segment(self) -> Segment:
        return Segment(
            segment_type=self.type,
            ordinal=self.ordinal,
            start=self.start,
            end=self.end,
            children=tuple(child.to_segment() for child in self.children),
        )


class _StoredDocument(_StoredModel):
    format: Literal["dmw-corpus-document/1"]
    item_id: str
    key: str
    metadata: dict[str, str]
    text: str
    segments: _StoredSegment


class _StoredManifest(_StoredModel):
    format: Literal["dmw-corpus/1"]
    collection_id: str
    segmentation: SegmentationConfiguration


def _parse_stored[StoredT: _StoredModel](
    stored_type: type[StoredT], content: bytes, file_format: str
) -> StoredT:
    try:
        return stored_type.model_validate_json(content)
    except ValidationError as error:
        raise DmwError(
            ErrorCode.STORED_CONTENT_INVALID,
            f"A stored file does not match the format {file_format}.",
            details={"format": file_format},
            cause=error,
        ) from error


def _check_span(segment: Segment, *, start: int, end: int) -> None:
    """Every child lies inside its parent and after its previous sibling (invariant 7)."""
    if not start <= segment.start <= segment.end <= end:
        raise DmwError(
            ErrorCode.STORED_CONTENT_INVALID,
            "A stored segment lies outside its parent.",
            details={"segment_type": segment.segment_type},
        )
    previous_end = segment.start
    for child in segment.children:
        _check_span(child, start=previous_end, end=segment.end)
        previous_end = child.end
