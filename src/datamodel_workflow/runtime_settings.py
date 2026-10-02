"""Immutable deployment settings; source resolution belongs to application_settings."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr

from .ontology.ontology_defaults import DEFAULT_ONTOLOGY_REPO_NAME


class RuntimeSettingsModel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", hide_input_in_errors=True)


class DatabaseSettings(RuntimeSettingsModel):
    name: str = "UserData"
    uri: SecretStr | None = Field(default=None, exclude=True, repr=False)
    raw_collection: str = "RG_raw"
    annotations_collection: str = "annotations"
    ontologies_collection: str = "ontologies"
    branches_collection: str = "ontology_branches"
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
