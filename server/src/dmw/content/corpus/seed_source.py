"""Portable seed-source evidence, with separate claims and checked facts (ADR-0027).

The payload digest covers text, metadata and input segments. The segmentation digest
covers the canonical configuration. A sample is never a full source baseline.
"""

from __future__ import annotations

from io import BytesIO
from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

if TYPE_CHECKING:
    from collections.abc import Iterator

    from dmw.content.corpus.import_input import ImportLimits


class SourceFact(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    fact: Literal["repository", "commit", "converter", "selection", "segmentation", "derivation"]
    status: Literal["verified", "unverified"]
    note: str
    by: Literal["preparer", "server"] = "preparer"


class SeedSource(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    repository: str = Field(min_length=1, max_length=2000)
    commit: str = Field(pattern=r"^[0-9a-f]{40}$")
    converter: str = Field(pattern=r"^[0-9a-f-]{36}@[0-9a-f]{40}$")
    converter_version: str = Field(min_length=1)
    selection: Literal["all"] | tuple[str, ...]
    payload_sha256: str = Field(pattern=r"^sha256:[0-9a-f]{64}$")
    segmentation_sha256: str = Field(pattern=r"^sha256:[0-9a-f]{64}$")
    verification: tuple[SourceFact, ...] = ()

    @field_validator("selection")
    @classmethod
    def unique_selection(
        cls, value: Literal["all"] | tuple[str, ...]
    ) -> Literal["all"] | tuple[str, ...]:
        if value != "all" and (not value or len(value) != len(set(value))):
            message = "A sample selection must name each selected key exactly once."
            raise ValueError(message)
        return value


def payload_chunks(payload: bytes, limits: ImportLimits) -> Iterator[bytes]:
    """Final verification keeps the same per-request bounds as the batch uploads."""
    lines: list[bytes] = []
    size = 0
    for line in BytesIO(payload):
        if lines and (
            len(lines) >= limits.maximum_documents_per_import
            or size + len(line) > limits.maximum_import_bytes
        ):
            yield b"".join(lines)
            lines, size = [], 0
        lines.append(line)
        size += len(line)
    if lines:
        yield b"".join(lines)
