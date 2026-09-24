"""Immutable configuration for installed capabilities, with no runtime I/O."""

from __future__ import annotations

from typing import Annotated
from urllib.parse import urlsplit

from pydantic import (
    AfterValidator, BaseModel, ConfigDict, Field, StringConstraints,
    field_validator, model_validator,
)

from ..ontology_defaults import (
    ANNOTATION_GUIDELINES_PATH,
    DEFAULT_ONTOLOGY_REPO_NAME,
    ONTOLOGY_TTL_PROCESSED,
    ONTOLOGY_TTL_RAW,
)
from ..corpus.config import CorpusPolicy
from ..corpus.import_config import CorpusImportConfig

StableId = Annotated[str, StringConstraints(pattern=r"^[a-z0-9][a-z0-9_-]*$")]


def _repository_name(value: str) -> str:
    if value in {".", ".."}:
        raise ValueError("must be a repository name under the HisQu owner")
    return value


def _relative_source_path(value: str) -> str:
    if (
        not value
        or value != value.strip()
        or "\\" in value
        or ":" in value
        or any(part in {"", ".", ".."} for part in value.split("/"))
    ):
        raise ValueError("must be a nonempty repository-relative file path")
    return value


RepositoryName = Annotated[
    str, StringConstraints(pattern=r"^[A-Za-z0-9_.-]+$"),
    AfterValidator(_repository_name),
]
SourcePath = Annotated[str, AfterValidator(_relative_source_path)]


class CorePreviewModule(BaseModel):
    """One explicitly selected source file, without ownership or release claims."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: StableId
    path: SourcePath


class CorePreviewConfig(BaseModel):
    """Optional read-only module preview at one immutable repository revision."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    repository: RepositoryName
    commit_sha: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{40}$")]
    modules: Annotated[tuple[CorePreviewModule, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def unique_modules(self) -> CorePreviewConfig:
        if len({module.id for module in self.modules}) != len(self.modules):
            raise ValueError("core preview module IDs must be unique")
        if len({module.path for module in self.modules}) != len(self.modules):
            raise ValueError("core preview module paths must be unique")
        return self

# Installed code, not import paths supplied by configuration. Future adapters must
# be installed and explicitly added here before a project can select them.
INSTALLED_CORPUS_ADAPTERS = frozenset({"rg", "versioned"})


class DatamodelSourceConfig(BaseModel):
    """The existing three-file RG source reader; not an import-closure manifest.

    The retained GitHub adapter serves repositories owned by HisQu. Namespaces
    default to no edit authority; WP4 establishes actual module ownership.
    """

    model_config = ConfigDict(frozen=True, extra="forbid", validate_default=True)

    repository: RepositoryName = DEFAULT_ONTOLOGY_REPO_NAME
    raw_path: SourcePath = ONTOLOGY_TTL_RAW
    processed_path: SourcePath = ONTOLOGY_TTL_PROCESSED
    guidelines_path: SourcePath = ANNOTATION_GUIDELINES_PATH
    default_ref: str = "main"
    owned_namespaces: tuple[str, ...] = ()

    @field_validator("default_ref")
    @classmethod
    def nonempty_ref(cls, value: str) -> str:
        if not value.strip() or value != value.strip():
            raise ValueError(
                "must be a nonempty branch or tag without surrounding spaces"
            )
        return value

    @field_validator("owned_namespaces")
    @classmethod
    def absolute_namespaces(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        for value in values:
            parsed = urlsplit(value)
            if (
                parsed.scheme not in {"http", "https"}
                or not parsed.netloc
                or any(character.isspace() for character in value)
                or not value.endswith(("/", "#"))
            ):
                raise ValueError(
                    "each namespace must be an absolute HTTP(S) IRI ending in / or #"
                )
        if len(set(values)) != len(values):
            raise ValueError("owned namespaces must be unique")
        return values


class ProjectConfig(BaseModel):
    """Installed project configuration; selecting an ID never grants data access."""

    model_config = ConfigDict(frozen=True, extra="forbid", validate_default=True)

    project_id: StableId = "rg"
    corpus_id: StableId = "rg"
    corpus_adapter: str = "rg"
    corpus_policy: CorpusPolicy = Field(default_factory=CorpusPolicy)
    corpus_imports: CorpusImportConfig = Field(default_factory=CorpusImportConfig)
    datamodel_source: DatamodelSourceConfig = Field(
        default_factory=DatamodelSourceConfig
    )
    core_preview: CorePreviewConfig | None = None

    @field_validator("corpus_adapter")
    @classmethod
    def installed_adapter(cls, value: str) -> str:
        if value not in INSTALLED_CORPUS_ADAPTERS:
            installed = ", ".join(sorted(INSTALLED_CORPUS_ADAPTERS))
            raise ValueError(f"unknown corpus adapter; installed adapters: {installed}")
        return value
