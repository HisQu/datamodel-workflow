"""Installation-owned import budgets and connection names, never credentials."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from .inputs import ImportLimits, ImportRecipe
from ..models import valid_id

MAX_IMPORT_BYTES = 4 * 1024 * 1024
MAX_IMPORT_RECORDS = 500


def _source_name(value: str, label: str) -> str:
    valid_id(value, label, maximum=120)
    if (
        value.startswith("system.")
        or "$" in value
        or "\x00" in value
        or any(character.isspace() for character in value)
    ):
        raise ValueError(f"{label} contains an unsupported character")
    return value


def _field_name(value: str) -> str:
    valid_id(value, "Mongo field", maximum=120)
    if value.startswith("$") or "." in value or "$" in value:
        raise ValueError("Mongo fields must be literal top-level names")
    return value


class MongoSourceConfig(BaseModel):
    """Installation-owned source selection, without URI or credentials."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    source_id: str
    database: str
    collection: str
    recipe: ImportRecipe
    limits: ImportLimits
    max_time_ms: int = Field(ge=1, le=30_000)

    @model_validator(mode="after")
    def _installed_names(self) -> "MongoSourceConfig":
        valid_id(self.source_id, "source ID", maximum=120)
        _source_name(self.database, "database")
        _source_name(self.collection, "collection")
        if self.recipe.format != "json" or self.recipe.id_field is None:
            raise ValueError("Mongo sources require a JSON record recipe")
        for field in (
            self.recipe.id_field,
            *self.recipe.text_fields,
            *self.recipe.metadata_fields,
        ):
            _field_name(field)
        return self


class MongoConnection(MongoSourceConfig):
    label: str = Field(min_length=1, max_length=120)
    uri_env: Annotated[str, StringConstraints(pattern=r"^CORPUS_SOURCE_[A-Z0-9_]+$")]


class ScanPolicy(BaseModel):
    """Bound one installed-source page within its durable claim lease."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    page_timeout_seconds: int = Field(default=120, ge=1, le=3600)
    lease_seconds: int = Field(default=180, ge=2, le=7200)
    max_concurrent_pages: int = Field(default=1, ge=1, le=4)

    @model_validator(mode="after")
    def timeout_fits_lease(self) -> "ScanPolicy":
        if self.page_timeout_seconds >= self.lease_seconds:
            raise ValueError(
                "source scan page timeout must be shorter than its claim lease"
            )
        return self


class CorpusImportConfig(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    enabled: bool = True
    limits: ImportLimits = Field(
        default_factory=lambda: ImportLimits(
            max_bytes=MAX_IMPORT_BYTES,
            max_records=MAX_IMPORT_RECORDS,
        )
    )
    connections: tuple[MongoConnection, ...] = ()
    scans: ScanPolicy = Field(default_factory=ScanPolicy)

    @model_validator(mode="after")
    def bounded_connections(self) -> "CorpusImportConfig":
        if (
            self.limits.max_bytes > MAX_IMPORT_BYTES
            or self.limits.max_records > MAX_IMPORT_RECORDS
        ):
            raise ValueError("reviewed imports support at most 4 MiB and 500 records")
        if len({connection.source_id for connection in self.connections}) != len(
            self.connections
        ):
            raise ValueError("import connection IDs must be unique")
        for connection in self.connections:
            if any(
                value > getattr(self.limits, name)
                for name, value in connection.limits.model_dump().items()
            ):
                raise ValueError(
                    "connection limits must fit the installed import budget"
                )
        return self
