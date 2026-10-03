"""Private deployment settings and their explicit environment sources."""

from __future__ import annotations

import os
from collections.abc import Mapping
from functools import lru_cache
from types import MappingProxyType
from typing import Any, Literal
from pydantic import ValidationError, field_validator
from pydantic_settings import SettingsError
from ...corpus.imports.config import MongoConnection


from pydantic import BaseModel, ConfigDict, Field, SecretStr

from datamodel_workflow.datamodel.sources.defaults import DEFAULT_ONTOLOGY_REPO_NAME


class RuntimeSettingsModel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", hide_input_in_errors=True)


class DatabaseSettings(RuntimeSettingsModel):
    name: str = "UserData"
    uri: SecretStr | None = Field(default=None, exclude=True, repr=False)
    raw_collection: str = "RG_raw"
    annotations_collection: str = "annotations"
    ontologies_collection: str = "ontologies"
    branches_collection: str = "ontology_branches"
    project_branches_collection: str = "project_branches"
    users_collection: str = "users"


class AuthPolicySettings(RuntimeSettingsModel):
    access_ttl_seconds: int = 900
    refresh_ttl_seconds: int = 1_209_600
    cookie_domain: str = "datamodel.hisqu.de"
    cookie_secure: bool = True
    cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    jwt_issuer: str = "datamodel.hisqu.de"


class HttpSettings(RuntimeSettingsModel):
    allowed_origins: tuple[str, ...] = ("*",)
    uvicorn_workers: int = Field(default=1, ge=1)
    request_log_max_body_chars: int = Field(default=1000, ge=0)


class MailSettings(RuntimeSettingsModel):
    api_key: SecretStr | None = Field(default=None, exclude=True, repr=False)
    send_emails: bool = False
    mail_from: str = "noreply@hisqu.de"
    frontend_origin: str = "http://localhost:3000"


class GitHubSettings(RuntimeSettingsModel):
    ontology_repo_name: str = DEFAULT_ONTOLOGY_REPO_NAME
    public_reads: bool = False
    read_token: SecretStr | None = Field(default=None, exclude=True, repr=False)
    app_id: str | None = None
    installation_id: str | None = None
    private_key: SecretStr | None = Field(default=None, exclude=True, repr=False)
    private_key_path: str | None = None
    webhook_secret: SecretStr | None = Field(default=None, exclude=True, repr=False)
    issue_repo_owner: str = "HisQu"
    issue_repo_name: str = "datamodel-workflow"


class ProviderCredentialSettings(RuntimeSettingsModel):
    api_key: SecretStr | None = Field(default=None, exclude=True, repr=False)
    base_url: str | None = None


class InstallationProviderSettings(RuntimeSettingsModel):
    kisski: ProviderCredentialSettings = Field(
        default_factory=ProviderCredentialSettings
    )
    google: ProviderCredentialSettings = Field(
        default_factory=ProviderCredentialSettings
    )
    openai: ProviderCredentialSettings = Field(
        default_factory=ProviderCredentialSettings
    )
    anthropic: ProviderCredentialSettings = Field(
        default_factory=ProviderCredentialSettings
    )


_JWT_SECRET_ERROR = (
    "JWT_SECRET must be configured with a non-default secret of at least 32 UTF-8 bytes"
)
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


class JwtSettings(RuntimeSettingsModel):
    """Private, immutable signing settings shared by token creation and verification."""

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
            ("project_branches_collection", "PROJECT_BRANCHES_COLLECTION"),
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


def load_bearer_token(
    variable: str | None, *, environ: Mapping[str, str] | None = None
) -> SecretStr | None:
    """Resolve only the selected credential name, without serializing its value."""
    source = os.environ if environ is None else environ
    value = source.get(variable) if variable is not None else None
    return (
        SecretStr(value) if value and "\r" not in value and "\n" not in value else None
    )


def load_cli_password(*, environ: Mapping[str, str] | None = None) -> SecretStr | None:
    source = os.environ if environ is None else environ
    value = source.get("DMW_PASSWORD") or source.get("DATAMODEL_PASSWORD")
    return SecretStr(value) if value is not None else None
