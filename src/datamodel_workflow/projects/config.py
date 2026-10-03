"""Immutable configuration for installed capabilities, with no runtime I/O."""

from __future__ import annotations

from typing import Annotated, Self, cast
from urllib.parse import urlsplit

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationError,
    ValidatorFunctionWrapHandler,
    field_validator,
    model_validator,
)
from pydantic_core import PydanticCustomError

from datamodel_workflow.datamodel.sources.defaults import (
    ANNOTATION_GUIDELINES_PATH,
    DEFAULT_ONTOLOGY_REPO_NAME,
    ONTOLOGY_TTL_PROCESSED,
    ONTOLOGY_TTL_RAW,
)
from datamodel_workflow.core.context import SourcePath, StableId
from datamodel_workflow.core.usage import ConnectionRoutingPolicy, ResourceUsagePolicy
from ..export.researchspace import ResearchSpaceConfig
from ..corpus.config import CorpusPolicy
from ..corpus.imports.config import CorpusImportConfig


def _repository_name(value: str) -> str:
    if value in {".", ".."}:
        raise ValueError("must be a repository name under the HisQu owner")
    return value


RepositoryName = Annotated[
    str,
    StringConstraints(pattern=r"^[A-Za-z0-9_.-]+$"),
    AfterValidator(_repository_name),
]


# Installed code, not import paths supplied by configuration. Future adapters must
# be installed and explicitly added here before a project can select them.
INSTALLED_CORPUS_ADAPTERS = frozenset({"rg", "versioned"})

PresentationLabel = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=120, pattern=r"^[^\r\n]+$"
    ),
]
PresentationLocale = Annotated[
    str,
    StringConstraints(pattern=r"^[A-Za-z]{2,8}(?:-[A-Za-z0-9]{1,8})*$", max_length=35),
]


class SectionVocabulary(BaseModel):
    """Names for the first and following ordered source sections, without templates."""

    model_config = ConfigDict(frozen=True, extra="forbid", validate_default=True)

    first: PresentationLabel = "Segment"
    following: PresentationLabel = "Segment"


class CorpusVocabulary(BaseModel):
    """Project words for one locale; labels never replace canonical references."""

    model_config = ConfigDict(frozen=True, extra="forbid", validate_default=True)

    corpus_name: PresentationLabel = "Corpus"
    document_singular: PresentationLabel = "Document"
    document_plural: PresentationLabel = "Documents"
    sections: SectionVocabulary = Field(default_factory=SectionVocabulary)


class CorpusPresentationConfig(BaseModel):
    """Localized corpus vocabulary, separate from global application translations."""

    model_config = ConfigDict(frozen=True, extra="forbid", validate_default=True)

    default_locale: PresentationLocale = "en"
    locales: dict[PresentationLocale, CorpusVocabulary] = Field(
        default_factory=lambda: {"en": CorpusVocabulary()}, min_length=1, max_length=16
    )

    @model_validator(mode="after")
    def default_is_available(self) -> Self:
        if self.default_locale not in self.locales:
            raise PydanticCustomError(
                "project.config.presentation_locale",
                "default locale must have corpus vocabulary",
            )
        return self


class DatamodelSourceConfig(BaseModel):
    """The existing three-file RG source reader; not an import-closure manifest.

    The retained GitHub adapter serves repositories owned by HisQu. Namespaces
    default to no edit authority; the resolved snapshot establishes ownership.
    """

    model_config = ConfigDict(frozen=True, extra="forbid", validate_default=True)

    repository: RepositoryName = DEFAULT_ONTOLOGY_REPO_NAME
    raw_path: SourcePath = ONTOLOGY_TTL_RAW
    processed_path: SourcePath = ONTOLOGY_TTL_PROCESSED
    guidelines_path: SourcePath = ANNOTATION_GUIDELINES_PATH
    default_ref: str = "main"
    owned_namespaces: tuple[str, ...] = ()

    @field_validator("raw_path", "processed_path", "guidelines_path", mode="wrap")
    @classmethod
    def safe_source_path(
        cls, value: object, handler: ValidatorFunctionWrapHandler
    ) -> str:
        try:
            return cast(str, handler(value))
        except ValidationError:
            raise PydanticCustomError(
                "project.config.path_invalid", "must be a repository-relative file path"
            ) from None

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
                raise PydanticCustomError(
                    "project.config.namespace_invalid",
                    "each namespace must be an absolute HTTP(S) IRI ending in / or #",
                )
        if len(set(values)) != len(values):
            raise PydanticCustomError(
                "project.config.namespace_invalid", "owned namespaces must be unique"
            )
        return values


class StoreCheckConfig(BaseModel):
    """An installed draft-check endpoint; credentials stay in the environment."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    url: str
    profile: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
    require_reasoning: bool = False
    bearer_token_env: str | None = Field(
        default=None, pattern=r"^[A-Z][A-Z0-9_]{0,119}$"
    )

    @field_validator("url")
    @classmethod
    def credential_free_endpoint(cls, value: str) -> str:
        parsed = urlsplit(value)
        if (
            parsed.scheme not in {"http", "https"}
            or not parsed.hostname
            or parsed.username
            or parsed.password
            or parsed.query
            or parsed.fragment
            or any(character.isspace() for character in value)
        ):
            raise ValueError("store URL must be HTTP(S), without credentials or query")
        return value


class ProjectConfig(BaseModel):
    """Installed project configuration; selecting an ID never grants data access."""

    model_config = ConfigDict(frozen=True, extra="forbid", validate_default=True)

    store_check: StoreCheckConfig | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    researchspace: ResearchSpaceConfig | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    project_id: StableId = "rg"
    corpus_id: StableId = "rg"
    corpus_adapter: str = "rg"
    corpus_presentation: CorpusPresentationConfig = Field(
        default_factory=CorpusPresentationConfig
    )
    corpus_policy: CorpusPolicy = Field(default_factory=CorpusPolicy)
    connection_policy: ConnectionRoutingPolicy = Field(
        default_factory=ConnectionRoutingPolicy
    )
    usage_limits: ResourceUsagePolicy = Field(default_factory=ResourceUsagePolicy)
    corpus_imports: CorpusImportConfig = Field(default_factory=CorpusImportConfig)
    datamodel_source: DatamodelSourceConfig = Field(
        default_factory=DatamodelSourceConfig
    )

    @field_validator("corpus_adapter")
    @classmethod
    def installed_adapter(cls, value: str) -> str:
        if value not in INSTALLED_CORPUS_ADAPTERS:
            installed = ", ".join(sorted(INSTALLED_CORPUS_ADAPTERS))
            raise PydanticCustomError(
                "project.config.adapter_invalid",
                "unknown corpus adapter; installed adapters: {installed}",
                {"installed": installed},
            )
        return value
