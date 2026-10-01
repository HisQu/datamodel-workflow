"""Sources for stable application configuration and private deployment settings.

Precedence: explicit nonsecret overrides > captured process environment > approved
YAML files (last wins) > defaults. Only DMW_ variables are part of this contract.
Foundation loading performs no .env discovery or private-file loading. Named
runtime loaders resolve legacy deployment variables after compatibility bootstrap;
they capture credentials without creating provider clients. Private settings never
enter the serializable application configuration. JWT resolution stays lazy.
"""

from __future__ import annotations

import os
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal
from types import MappingProxyType

import yaml
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    PrivateAttr,
    SecretStr,
    TypeAdapter,
    ValidationError,
    field_validator,
    model_validator,
)
from pydantic_settings import (
    BaseSettings,
    EnvSettingsSource,
    InitSettingsSource,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
    SettingsError,
)

from .projects.config import ProjectConfig
from .datamodel_snapshots.config import SnapshotCatalog
from .threads.config import WorkflowConfig
from .runners.config import RunnerPolicy
from .profile_portrait import PortraitPolicy
from .export.config import ExportConfig, ExportTarget
from .corpus.imports.config import MongoConnection
from .sandbox_config import SandboxPolicy
from .runtime_settings import (
    AuthPolicySettings as AuthPolicySettings,
    DatabaseSettings as DatabaseSettings,
    GitHubSettings as GitHubSettings,
    HttpSettings as HttpSettings,
    InstallationProviderSettings as InstallationProviderSettings,
    MailSettings as MailSettings,
    ProviderCredentialSettings,
)


_JWT_SECRET_ERROR = (
    "JWT_SECRET must be configured with a non-default secret of at least 32 UTF-8 bytes"
)
_PRIVATE_DMW_VARIABLES = frozenset({"dmw_connection_keyring", "dmw_password"})
_OVERRIDE_FIELDS = TypeAdapter(dict[str, Any])

_INSTALLATION_KEY_VARIABLES: Mapping[
    Literal["kisski", "google", "openai", "anthropic"], tuple[str, ...]
] = MappingProxyType(
    {
        "kisski": ("KISSKI_API_KEY", "OPENAI_API_KEY_KISSKI"),
        "google": ("GOOGLE_API_KEY", "GEMINI_API_KEY"),
        "openai": ("OPENAI_API_KEY",),
        "anthropic": ("ANTHROPIC_API_KEY",),
    }
)


class JwtSettings(BaseModel):
    """Private, immutable signing settings shared by token creation and verification."""

    model_config = ConfigDict(frozen=True, extra="forbid", hide_input_in_errors=True)

    secret: SecretStr = Field(exclude=True, repr=False)

    @field_validator("secret")
    @classmethod
    def require_secure_secret(cls, value: SecretStr) -> SecretStr:
        secret = value.get_secret_value()
        try:
            valid = secret != "please-change-me" and len(secret.encode("utf-8")) >= 32
        except UnicodeEncodeError:
            valid = False
        if not valid:
            raise ValueError(_JWT_SECRET_ERROR)
        return value


def load_jwt_settings(*, environ: Mapping[str, str] | None = None) -> JwtSettings:
    """Read only the runtime JWT environment, with a value-free startup failure."""
    environment = os.environ if environ is None else environ
    try:
        return JwtSettings(secret=SecretStr(environment.get("JWT_SECRET", "")))
    except ValidationError:
        raise SettingsError(_JWT_SECRET_ERROR) from None


@lru_cache(maxsize=1)
def get_jwt_settings() -> JwtSettings:
    """Resolve on first startup/token use, never merely by importing auth routes."""
    return load_jwt_settings()


@dataclass(frozen=True, repr=False)
class _ApplicationConfigurationSource:
    """Private selected inputs; only approved YAML contents remain reloadable."""

    overrides_json: bytes
    environment: Mapping[str, str]
    config_files: tuple[Path, ...]

    def resolve(self) -> ApplicationSettings:
        return load_application_settings(
            overrides=_OVERRIDE_FIELDS.validate_json(self.overrides_json),
            environ=self.environment,
            config_files=self.config_files,
        )


class ApplicationSettings(BaseSettings):
    """Resolved settings injected into runtime services without implicit file sources."""

    model_config = SettingsConfigDict(
        frozen=True,
        extra="forbid",
        env_prefix="DMW_",
        env_nested_delimiter="__",
        hide_input_in_errors=True,
    )

    project: ProjectConfig = Field(default_factory=ProjectConfig)
    snapshot_catalog: SnapshotCatalog | None = None
    workflow: WorkflowConfig = Field(default_factory=WorkflowConfig)
    runners: RunnerPolicy = Field(default_factory=RunnerPolicy)
    portrait: PortraitPolicy = Field(default_factory=PortraitPolicy)
    exports: ExportConfig = Field(default_factory=ExportConfig)
    sandbox: SandboxPolicy = Field(default_factory=SandboxPolicy)
    _configuration_source: _ApplicationConfigurationSource | None = PrivateAttr(
        default=None
    )

    def current(self) -> ApplicationSettings:
        """Re-read selected YAML with captured precedence, or retain direct injection."""
        return (
            self._configuration_source.resolve()
            if self._configuration_source is not None
            else self
        )

    @model_validator(mode="after")
    def runner_deadline_fits_workflow(self) -> ApplicationSettings:
        if (
            self.runners.enabled_completion_providers
            and self.runners.completion_deadline_seconds
            > self.workflow.worker.run_timeout_seconds
        ):
            raise ValueError("local completion deadline exceeds the worker run timeout")
        return self

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        # Explicit construction is also useful in tests and adapters. Only the
        # loader below consults ambient sources, at the composition boundary.
        return (init_settings,)


def _read_config(path: Path) -> dict[str, Any]:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except OSError as error:
        raise SettingsError(
            f"config_files: cannot read {path}: {error.strerror}"
        ) from None
    except (yaml.YAMLError, UnicodeError):
        raise SettingsError(
            f"config_files: {path} must contain valid UTF-8 YAML"
        ) from None
    if not isinstance(data, dict) or not all(isinstance(key, str) for key in data):
        raise SettingsError(f"config_files: {path} must contain a settings mapping")
    return data


def load_application_settings(
    *,
    overrides: Mapping[str, Any] | None = None,
    environ: Mapping[str, str] | None = None,
    config_files: Sequence[Path] | None = None,
) -> ApplicationSettings:
    """Resolve one independent instance from explicitly selected sources.

    Call before load_runtime_env(). Supplying environ supports an already captured
    pre-bootstrap environment. DMW_PROJECT_CONFIG selects one approved YAML file
    unless config_files is explicitly supplied (including an empty sequence).
    Nested variables use e.g. DMW_PROJECT__DATAMODEL_SOURCE__REPOSITORY.
    No secrets are fields of this foundation configuration.
    """
    captured = {
        name.lower(): value
        for name, value in (os.environ if environ is None else environ).items()
        if name.lower().startswith("dmw_")
    }
    # scripts/dev_server.py owns this existing launcher option, not the backend.
    captured.pop("dmw_dev_log_dir", None)
    # The connection secret owner reads this only when encrypting/decrypting keys.
    # It must never enter the serializable project configuration or its identity.
    for name in _PRIVATE_DMW_VARIABLES:
        captured.pop(name, None)
    configured_path = captured.pop("dmw_project_config", "")
    paths = (
        tuple(config_files)
        if config_files is not None
        else ((Path(configured_path),) if configured_path else ())
    )
    paths = tuple(path.resolve() for path in paths)
    explicit = dict(overrides or {})
    for name in captured:
        if (
            name.startswith("dmw_")
            and name[4:].split("__", 1)[0] not in ApplicationSettings.model_fields
        ):
            raise SettingsError(
                f"Unknown setting {name.upper()}; expected "
                + ", ".join(
                    f"DMW_{field.upper()}" for field in ApplicationSettings.model_fields
                )
                + " (nested fields use __)"
            )
    files = tuple(_read_config(path) for path in reversed(paths))

    class _ResolvedSettings(ApplicationSettings):
        @classmethod
        def settings_customise_sources(
            cls,
            settings_cls: type[BaseSettings],
            init_settings: PydanticBaseSettingsSource,
            env_settings: PydanticBaseSettingsSource,
            dotenv_settings: PydanticBaseSettingsSource,
            file_secret_settings: PydanticBaseSettingsSource,
        ) -> tuple[PydanticBaseSettingsSource, ...]:
            environment = EnvSettingsSource(settings_cls)
            environment.env_vars = captured
            # Treat overrides as field data, never BaseSettings constructor
            # controls such as _env_file or _secrets_dir. Those could read files
            # while constructing sources, before this hook selects them.
            return (
                InitSettingsSource(settings_cls, explicit),
                environment,
                *(InitSettingsSource(settings_cls, values) for values in files),
            )

    settings = _ResolvedSettings()
    # Capture supplied fields, so defaults from this resolution cannot override
    # later YAML changes. Standard serialization also supports frozen model inputs.
    settings._configuration_source = _ApplicationConfigurationSource(
        _OVERRIDE_FIELDS.dump_json(explicit),
        MappingProxyType(captured),
        paths,
    )
    return settings


def capture_application_environment() -> dict[str, str]:
    """Capture approved nonsecret DMW values before compatibility bootstrap."""
    captured = {
        key: value
        for key, value in os.environ.items()
        if key.lower().startswith("dmw_") and key.lower() not in _PRIVATE_DMW_VARIABLES
    }
    for key, value in captured.items():
        if key.lower() == "dmw_project_config" and value:
            captured[key] = str(Path(value).resolve())
    return captured


def _validated_runtime_settings[RuntimeModel: BaseModel](
    model: type[RuntimeModel], values: dict[str, Any]
) -> RuntimeModel:
    try:
        return model.model_validate(values)
    except ValidationError as error:
        fields = ", ".join(
            ".".join(str(part) for part in item["loc"]) for item in error.errors()
        )
        raise SettingsError(f"Invalid {model.__name__}: {fields}") from None


def _present_runtime_fields(
    source: Mapping[str, str], fields: tuple[tuple[str, str], ...]
) -> dict[str, Any]:
    """Select explicit inputs, leaving every absent field to its typed model."""
    return {field: source[variable] for field, variable in fields if variable in source}


def load_database_settings(
    *, environ: Mapping[str, str] | None = None
) -> DatabaseSettings:
    """Resolve the actual deployment database after legacy runtime bootstrap."""
    source = os.environ if environ is None else environ
    values = _present_runtime_fields(
        source,
        (
            ("name", "MONGO_DB"),
            ("uri", "MONGO_URI"),
            ("raw_collection", "RG_RAW_COLLECTION"),
            ("annotations_collection", "ANNOTATION_COLLECTION"),
            ("ontologies_collection", "ONTOLOGIES_COLLECTION"),
            ("branches_collection", "ONTOLOGY_BRANCHES_COLLECTION"),
            ("users_collection", "USERS_COLLECTION"),
        ),
    )
    if "uri" in values:
        values["uri"] = SecretStr(values["uri"]) if values["uri"] else None
    return _validated_runtime_settings(DatabaseSettings, values)


def load_auth_policy_settings(
    *, environ: Mapping[str, str] | None = None
) -> AuthPolicySettings:
    """Resolve post-bootstrap token and cookie policy without reading the JWT key."""
    source = os.environ if environ is None else environ
    values = _present_runtime_fields(
        source,
        (
            ("access_ttl_seconds", "ACCESS_TTL_SECONDS"),
            ("refresh_ttl_seconds", "REFRESH_TTL_SECONDS"),
            ("cookie_domain", "COOKIE_DOMAIN"),
            ("cookie_secure", "COOKIE_SECURE"),
            ("cookie_samesite", "COOKIE_SAMESITE"),
            ("jwt_issuer", "JWT_ISSUER"),
        ),
    )
    if "cookie_secure" in values:
        values["cookie_secure"] = values["cookie_secure"].lower() == "true"
    if "cookie_samesite" in values:
        values["cookie_samesite"] = values["cookie_samesite"].lower()
    return _validated_runtime_settings(AuthPolicySettings, values)


def load_http_settings(*, environ: Mapping[str, str] | None = None) -> HttpSettings:
    """Resolve post-bootstrap serving and logging options with legacy clamps."""
    source = os.environ if environ is None else environ
    values = _present_runtime_fields(
        source,
        (
            ("allowed_origins", "ALLOWED_ORIGINS"),
            ("uvicorn_workers", "UVICORN_WORKERS"),
            ("request_log_max_body_chars", "REQUEST_LOG_MAX_BODY_CHARS"),
        ),
    )
    if "request_log_max_body_chars" in values:
        try:
            values["request_log_max_body_chars"] = max(
                0, int(values["request_log_max_body_chars"])
            )
        except ValueError:
            values.pop("request_log_max_body_chars")
    if "uvicorn_workers" in values:
        try:
            values["uvicorn_workers"] = max(1, int(values["uvicorn_workers"]))
        except ValueError:
            raise SettingsError("Invalid HttpSettings: uvicorn_workers") from None
    if "allowed_origins" in values:
        values["allowed_origins"] = tuple(values["allowed_origins"].split(","))
    return _validated_runtime_settings(HttpSettings, values)


def load_mail_settings(*, environ: Mapping[str, str] | None = None) -> MailSettings:
    """Capture post-bootstrap mail credentials separately from public configuration."""
    source = os.environ if environ is None else environ
    values = _present_runtime_fields(
        source,
        (
            ("api_key", "RESEND_API_KEY"),
            ("send_emails", "SEND_EMAILS"),
            ("mail_from", "MAIL_FROM"),
            ("frontend_origin", "FRONTEND_ORIGIN"),
        ),
    )
    if "api_key" in values:
        values["api_key"] = SecretStr(values["api_key"]) if values["api_key"] else None
    if "send_emails" in values:
        values["send_emails"] = values["send_emails"].lower() == "true"
    return _validated_runtime_settings(MailSettings, values)


def load_github_settings(*, environ: Mapping[str, str] | None = None) -> GitHubSettings:
    """Capture post-bootstrap GitHub options without reading PEM files or acquiring tokens."""
    source = os.environ if environ is None else environ
    values = _present_runtime_fields(
        source,
        (
            ("ontology_repo_name", "GITHUB_ONTOLOGY_REPO_NAME"),
            ("public_reads", "GITHUB_PUBLIC_READS"),
            ("app_id", "GITHUB_APP_ID"),
            ("installation_id", "GITHUB_APP_INSTALLATION_ID"),
            ("private_key_path", "GITHUB_APP_PRIVATE_KEY_PATH"),
            ("read_token", "GITHUB_READ_TOKEN"),
            ("private_key", "GITHUB_APP_PRIVATE_KEY"),
            ("webhook_secret", "GITHUB_WEBHOOK_SECRET"),
            ("issue_repo_owner", "GITHUB_ISSUE_REPO_OWNER"),
            ("issue_repo_name", "GITHUB_ISSUE_REPO_NAME"),
        ),
    )
    if "public_reads" in values:
        values["public_reads"] = values["public_reads"].strip().lower() == "true"
    if "read_token" in values:
        values["read_token"] = values["read_token"].strip()
    for field in ("read_token", "private_key", "webhook_secret"):
        if field in values:
            values[field] = SecretStr(values[field]) if values[field] else None
    return _validated_runtime_settings(GitHubSettings, values)


def load_installation_provider_settings(
    *, environ: Mapping[str, str] | None = None
) -> InstallationProviderSettings:
    """Capture initialized installation credentials without creating provider clients."""
    source = os.environ if environ is None else environ
    credentials: dict[str, ProviderCredentialSettings] = {}
    for provider, names in _INSTALLATION_KEY_VARIABLES.items():
        key = next(
            (source[name] for name in names if source.get(name, "").strip()), None
        )
        values: dict[str, Any] = {}
        if key is not None:
            values["api_key"] = SecretStr(key)
        if provider == "kisski":
            base_url = source.get("KISSKI_BASE_URL") or source.get(
                "OPENAI_BASE_URL_KISSKI"
            )
            if base_url is not None:
                values["base_url"] = base_url
        if values:
            credentials[provider] = _validated_runtime_settings(
                ProviderCredentialSettings, values
            )
    return _validated_runtime_settings(InstallationProviderSettings, credentials)


def load_corpus_source_uri(
    connection: MongoConnection, *, environ: Mapping[str, str] | None = None
) -> SecretStr | None:
    source = os.environ if environ is None else environ
    value = source.get(connection.uri_env)
    return SecretStr(value) if value else None


def load_export_bearer_token(
    target: ExportTarget, *, environ: Mapping[str, str] | None = None
) -> SecretStr | None:
    source = os.environ if environ is None else environ
    value = (
        source.get(target.bearer_token_env)
        if target.bearer_token_env is not None
        else None
    )
    return (
        SecretStr(value) if value and "\r" not in value and "\n" not in value else None
    )


def load_connection_keyring_secret(
    *, environ: Mapping[str, str] | None = None
) -> SecretStr | None:
    source = os.environ if environ is None else environ
    value = source.get("DMW_CONNECTION_KEYRING")
    return SecretStr(value) if value else None


def load_cli_password(*, environ: Mapping[str, str] | None = None) -> SecretStr | None:
    source = os.environ if environ is None else environ
    value = source.get("DMW_PASSWORD") or source.get("DATAMODEL_PASSWORD")
    return SecretStr(value) if value is not None else None
