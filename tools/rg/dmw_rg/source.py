"""RG volume files as a stream of entries.

RG_data's own exporter supplies `rg_json/rg<N>.json`: one object per volume,
RG ID to entry, each with a header and numbered subentries. See the upstream
proposal in docs/research/rgdata-proposal-2026-10-20.md. XML parsing belongs to
HisQu/RG_data (NFR-17), including milestone spans and reviewed corrections.

RG 10 adds `entities` (v1's recognised names) to headers and subentries, and often has no
subentries. Entities are annotations, not source text, so they are counted, not carried.
The legacy JSON path keeps text exactly as given, without stripping or deduplicating.
"""

from __future__ import annotations

import codecs
import hashlib
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw_rg.findings import Finding, FindingCode
from dmw_rg.json_stream import JsonObject, iterate_object_members

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

VOLUME_FILE_NAME_PATTERN: Final = re.compile(r"rg(?P<number>[1-9][0-9]?)\.json")
READ_CHUNK_BYTES: Final = 64 * 1024

_TEXT_FIELD: Final = "text"
_ENTITIES_FIELD: Final = "entities"
_PART_FIELDS: Final = frozenset({_TEXT_FIELD, _ENTITIES_FIELD})
_HEADER_FIELD: Final = "header"
_SUBENTRIES_FIELD: Final = "subentries"
_ENTRY_FIELDS: Final = frozenset({_HEADER_FIELD, _SUBENTRIES_FIELD})


@dataclass(frozen=True, slots=True)
class RgVolume:
    """One volume file, `rg<N>.json`."""

    path: Path
    number: int

    @property
    def name(self) -> str:
        """How the volume is cited, such as `RG 4`; also the documents' `volume` metadata."""
        return f"RG {self.number}"

    @property
    def stem(self) -> str:
        return self.path.stem


class SourceError(Exception):
    """The source cannot be read at all: no volumes, a bad file name, or a file that is not
    UTF-8 JSON. Anomalies inside readable entries are findings instead."""


def find_volumes(source_directory: Path) -> tuple[RgVolume, ...]:
    """The volume files in the directory, by volume number. Other files are ignored."""
    if (source_directory / "rg_json").is_dir():
        source_directory = source_directory / "rg_json"
    volumes = [
        RgVolume(path=path, number=int(match["number"]))
        for path in source_directory.iterdir()
        if path.is_file() and (match := VOLUME_FILE_NAME_PATTERN.fullmatch(path.name))
    ]
    if not volumes:
        message = f"No RG volume files (rg<N>.json) in {source_directory}."
        raise SourceError(message)
    if len({volume.number for volume in volumes}) != len(volumes):
        message = "Each RG volume number must occur once."
        raise SourceError(message)
    return tuple(sorted(volumes, key=lambda volume: volume.number))


@dataclass(frozen=True, slots=True)
class RgSubentry:
    number: str
    """The subentry's number as the source gives it, such as `"1"`."""
    text: str


@dataclass(frozen=True, slots=True)
class RgEntry:
    """One petitioner entry (Petentenvita): a head and its subentries, texts as given."""

    rg_id: str
    head: str | None
    """`None` if the source has no header."""
    subentries: tuple[RgSubentry, ...]
    entity_annotation_count: int


@dataclass(frozen=True, slots=True)
class ReadEntry:
    """An entry as read, with what reading it noticed. `entry` is `None` if the entry was
    unreadable; its findings say why."""

    rg_id: str
    entry: RgEntry | None
    findings: tuple[Finding, ...]


class VolumeReader:
    """Reads one volume file once, entry by entry, hashing its bytes on the way."""

    def __init__(self, volume: RgVolume) -> None:
        self.volume = volume
        self._sha256 = hashlib.sha256()
        self._byte_count = 0
        self._finished = False

    def entries(self) -> Iterator[ReadEntry]:
        try:
            for rg_id, value in iterate_object_members(self._text_chunks()):
                yield read_entry(rg_id, value)
        except ValueError as error:
            message = f"{self.volume.path.name}: {error}"
            raise SourceError(message) from error
        self._finished = True

    @property
    def sha256(self) -> str:
        """The file's SHA-256, once every entry was read."""
        if not self._finished:
            message = "the volume has not been read to its end"
            raise RuntimeError(message)
        return self._sha256.hexdigest()

    @property
    def byte_count(self) -> int:
        return self._byte_count

    def _text_chunks(self) -> Iterator[str]:
        decoder = codecs.getincrementaldecoder("utf-8")(errors="strict")
        with self.volume.path.open("rb") as file:
            while chunk := file.read(READ_CHUNK_BYTES):
                self._sha256.update(chunk)
                self._byte_count += len(chunk)
                yield decoder.decode(chunk)
            yield decoder.decode(b"", final=True)


def read_entry(rg_id: str, value: object) -> ReadEntry:
    """One entry from its decoded JSON value. Pure."""
    if not isinstance(value, JsonObject):
        return _unreadable(rg_id, "the entry is not an object")
    findings = _field_findings(rg_id, value, known_fields=_ENTRY_FIELDS, where="entry")
    header = value.get(_HEADER_FIELD)
    head: str | None = None
    entity_count = 0
    if header is not None:
        part = _read_part(rg_id, header, where="header", findings=findings)
        if part is None:
            return _unreadable(rg_id, "the header is neither text nor an object with text")
        head, entity_count = part
    subentries_value = value.get(_SUBENTRIES_FIELD)
    subentries: list[RgSubentry] = []
    if subentries_value is not None:
        if not isinstance(subentries_value, JsonObject):
            return _unreadable(rg_id, "the subentries are not an object")
        for name in subentries_value.duplicate_names():
            findings.append(_duplicate_field(rg_id, name, where="subentries"))
        seen_numbers: set[str] = set()
        for number, subentry_value in subentries_value.members:
            if number in seen_numbers:
                continue
            seen_numbers.add(number)
            part = _read_part(rg_id, subentry_value, where=f"subentry {number}", findings=findings)
            if part is None:
                return _unreadable(rg_id, f"subentry {number} is neither text nor an object")
            subentries.append(RgSubentry(number=number, text=part[0]))
            entity_count += part[1]
    entry = RgEntry(
        rg_id=rg_id,
        head=head,
        subentries=tuple(subentries),
        entity_annotation_count=entity_count,
    )
    return ReadEntry(rg_id=rg_id, entry=entry, findings=tuple(findings))


def _read_part(
    rg_id: str, value: object, *, where: str, findings: list[Finding]
) -> tuple[str, int] | None:
    """A header or subentry: its text and how many entities it lists. v1 wrote either a
    plain string or `{"text": …, "entities": [...]}`."""
    if isinstance(value, str):
        return value, 0
    if not isinstance(value, JsonObject):
        return None
    findings.extend(_field_findings(rg_id, value, known_fields=_PART_FIELDS, where=where))
    text = value.get(_TEXT_FIELD)
    if text is None:
        text = ""
    if not isinstance(text, str):
        return None
    entities = value.get(_ENTITIES_FIELD)
    return text, len(entities) if isinstance(entities, list) else 0


def _field_findings(
    rg_id: str, value: JsonObject, *, known_fields: frozenset[str], where: str
) -> list[Finding]:
    findings = [_duplicate_field(rg_id, name, where=where) for name in value.duplicate_names()]
    findings.extend(
        Finding(FindingCode.UNEXPECTED_FIELD, rg_id, {"where": where, "field": name})
        for name in dict.fromkeys(value.names())
        if name not in known_fields
    )
    return findings


def _duplicate_field(rg_id: str, name: str, *, where: str) -> Finding:
    return Finding(FindingCode.DUPLICATE_FIELD, rg_id, {"where": where, "field": name})


def _unreadable(rg_id: str, problem: str) -> ReadEntry:
    finding = Finding(FindingCode.INVALID_ENTRY_STRUCTURE, rg_id, {"problem": problem})
    return ReadEntry(rg_id=rg_id, entry=None, findings=(finding,))
