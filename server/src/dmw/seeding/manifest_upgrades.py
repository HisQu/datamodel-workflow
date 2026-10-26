"""Ordered, pure seed-manifest upgrades; item files and their pinned bytes stay intact.

Unversioned manifests are the original /1. Each step validates its own input before
changing the envelope. Savepoints will need their own store migrations and validation.
"""

from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, Field, JsonValue

from dmw.seeding.failures import SeedingFailedError

SEED_FORMAT: Final = "dmw-seed/2"


class _LibraryV1(BaseModel):
    model_config = ConfigDict(extra="forbid")
    project: str = Field(min_length=1)
    seed: str = Field(min_length=1)


class _ManifestV1(BaseModel):
    model_config = ConfigDict(extra="forbid")
    format: Literal["dmw-seed/1"] = "dmw-seed/1"
    items: tuple[str, ...] = Field(default=("items",), min_length=1)
    saved_runs: str | None = None
    history: str | None = None
    libraries: tuple[_LibraryV1, ...] = ()


def upgrade_manifest(document: JsonValue) -> dict[str, JsonValue]:
    """Upgrade a supported envelope in memory, refusing unknown versions before use."""
    if not isinstance(document, dict):
        message = "A seed manifest must be a JSON object."
        raise SeedingFailedError(message)
    current = dict(document)
    version = current.get("format", "dmw-seed/1")
    if version == "dmw-seed/1":
        _ManifestV1.model_validate(current)
        current["format"] = SEED_FORMAT
        version = SEED_FORMAT
    if version != SEED_FORMAT:
        message = f"Unsupported seed format {version!r}; supported: dmw-seed/1, {SEED_FORMAT}."
        raise SeedingFailedError(message)
    return current
