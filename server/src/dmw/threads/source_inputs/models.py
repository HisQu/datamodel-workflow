"""Frozen scope and bounded read contracts; text bodies never enter a turn record."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, JsonValue

from dmw.kernel.reference_texts import CollectionVersionRefText
from dmw.threads.connector_hub.protocol.values import Sha256Digest

PAGE_UNITS = 128
PAGE_BYTES = 4 * 1024 * 1024
UNIT_BYTES = 1024 * 1024


class SourceInputModel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class FrozenScope(SourceInputModel):
    format: Literal["dmw-source-scope/1"] = "dmw-source-scope/1"
    scope: JsonValue
    scope_digest: Sha256Digest
    unit_count: Annotated[int, Field(ge=0)]
    content_version: CollectionVersionRefText
    corpus_version: CollectionVersionRefText | None
    rendering_version: Literal[1] = 1


class FrozenUnit(SourceInputModel):
    unit: str
    kind: Literal["document", "segment", "item", "term"]
    text_sha256: Sha256Digest
    size_bytes: Annotated[int, Field(ge=0, le=UNIT_BYTES)]


class UnitPage(SourceInputModel):
    scope_digest: Sha256Digest
    unit_count: int
    offset: int
    next_offset: int | None
    units: tuple[FrozenUnit, ...]


class TextRead(SourceInputModel):
    units: tuple[Annotated[str, Field(min_length=1, max_length=2000)], ...] = Field(
        min_length=1, max_length=PAGE_UNITS
    )


class UnitText(SourceInputModel):
    unit: str
    text: str
    text_sha256: Sha256Digest
    source_map: None = None


class TextPage(SourceInputModel):
    units: tuple[UnitText, ...]
