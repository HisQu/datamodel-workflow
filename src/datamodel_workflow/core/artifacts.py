"""Exact saved result references and their canonical JSON identity."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Self

from pydantic import BaseModel, Field, field_validator, model_validator

from .content_hash import json_sha256
from .models import FrozenModel
from .text_references import TextSha256
from .result_kinds import PREPARED_INPUT_KINDS

ArtifactKind = str


class SavedArtifactOrigin(FrozenModel):
    """Original saved event; a recipe alias never becomes its producer."""

    thread_id: str = Field(min_length=1, max_length=120)
    attempt_id: str = Field(min_length=1, max_length=120)
    item_id: str = Field(min_length=1, max_length=180)
    stage_id: str = Field(min_length=1, pattern=r"^[a-z][a-z0-9_-]*$")
    sha256: TextSha256
    created_at: str | None = Field(
        default=None, min_length=1, exclude_if=lambda value: value is None
    )
    draft_revision: int | None = Field(
        default=None, ge=1, strict=True, exclude_if=lambda value: value is None
    )

    @field_validator("created_at")
    @classmethod
    def timestamp_has_zone(cls, value: str | None) -> str | None:
        if (
            value is not None
            and datetime.fromisoformat(value.replace("Z", "+00:00")).tzinfo is None
        ):
            raise ValueError("saved artifact timestamp must include its timezone")
        return value


class ArtifactRef(FrozenModel):
    producer_id: str = Field(min_length=1)
    kind: ArtifactKind = Field(pattern=r"^[a-z][a-z0-9_]*$")
    sha256: TextSha256
    origin: SavedArtifactOrigin | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    @model_validator(mode="after")
    def known_producer(self) -> Self:
        if (
            self.producer_id not in PREPARED_INPUT_KINDS
            and re.fullmatch(r"[a-z][a-z0-9_-]*", self.producer_id) is None
        ):
            raise ValueError("artifact producer must be a stage ID or prepared input")
        source = PREPARED_INPUT_KINDS.get(self.producer_id)
        if source is not None and self.kind != source:
            raise ValueError(f"{self.producer_id} can only produce {source}")
        if self.origin is not None and (
            self.producer_id != self.origin.stage_id
            or self.sha256 != self.origin.sha256
        ):
            raise ValueError("artifact reference differs from its saved origin")
        return self


def artifact_ref(
    producer_id: str,
    kind: ArtifactKind,
    payload: BaseModel | object,
    *,
    origin: SavedArtifactOrigin | None = None,
) -> ArtifactRef:
    """Use the same canonical JSON identity for saved and assessed stage outputs."""
    value = (
        payload.model_dump(mode="json") if isinstance(payload, BaseModel) else payload
    )
    return ArtifactRef(
        producer_id=producer_id, kind=kind, sha256=json_sha256(value), origin=origin
    )
