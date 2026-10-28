"""Settings of accounts and projects (module A)."""

from __future__ import annotations

from enum import StrEnum
from typing import Final, Literal, Self
from urllib.parse import urlsplit

from pydantic import Field, PositiveInt, SecretStr, field_validator, model_validator

from dmw.kernel.config.section import SettingsSection


class CookieSameSite(StrEnum):
    STRICT = "strict"
    LAX = "lax"


class SessionCookieSettings(SettingsSection):
    name: str = Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")
    secure: bool
    same_site: CookieSameSite

    @model_validator(mode="after")
    def _prefixed_cookies_need_secure(self) -> Self:
        if self.name.startswith(("__Host-", "__Secure-")) and not self.secure:
            message = "__Host- and __Secure- cookie names require secure = true"
            raise ValueError(message)
        return self


class PasswordHashingSettings(SettingsSection):
    """Argon2id parameters. Changing them rehashes each password at its next login."""

    time_cost: PositiveInt
    memory_cost_kibibytes: int = Field(ge=8192)
    parallelism: PositiveInt
    maximum_concurrent_verifications: PositiveInt = 2
    """Hashes computed at once; more wait. Bounds memory under a burst of logins."""


_FIRST_ADMINISTRATOR_SETUP_TOKEN_MINIMUM_LENGTH: Final = 32


class SelfRegistration(StrEnum):
    """Whether people may create their own account (Q-36)."""

    OFF = "off"
    """Only invitations and first-administrator setup create accounts."""
    WITH_APPROVAL = "with_approval"
    """A verified email waits for an administrator's approval."""
    OPEN = "open"
    """A verified email makes the account active."""


class SignUpApproval(StrEnum):
    REQUIRED = "required"
    NONE = "none"


class SignUpSettings(SettingsSection):
    """The installation's single approval policy, including invited sign-ups."""

    approval: SignUpApproval
    notify_administrators: bool


class EmailSenderKind(StrEnum):
    NONE = "none"
    """No mail leaves the server; what would be sent is kept in memory only."""
    RESEND = "resend"
    """Resend's HTTP API, as in v1."""


class EmailSettings(SettingsSection):
    """Outgoing mail of accounts (verification, password reset). See accounts.md, Email."""

    sender: EmailSenderKind
    from_address: str = Field(
        max_length=320, pattern=r"^$|^[^<>]*<[^<>\s]+@[^<>\s]+>$|^[^<>\s]+@[^<>\s]+$"
    )
    installation_name: str = Field(min_length=1, max_length=100)
    resend_api_key: SecretStr
    resend_api_url: str = Field(pattern=r"^https?://[A-Za-z0-9.:-]+(/[A-Za-z0-9._/-]*)?$")
    request_timeout_seconds: int = Field(ge=1, le=120)

    @model_validator(mode="after")
    def _resend_needs_sender_and_key(self) -> Self:
        if self.sender is EmailSenderKind.RESEND and (
            not self.from_address or not self.resend_api_key.get_secret_value()
        ):
            message = "sender 'resend' needs from_address and resend_api_key"
            raise ValueError(message)
        return self


class RequestThrottlingSettings(SettingsSection):
    """Limits on the requests that send mail: registration, verification, reset."""

    window_minutes: PositiveInt
    requests_per_email: PositiveInt
    requests_per_client_address: PositiveInt


class MemberSuggestionSettings(SettingsSection):
    """Limits on account suggestions while adding members (F15), per account asking and per
    client address."""

    window_minutes: PositiveInt
    requests_per_account: PositiveInt
    requests_per_client_address: PositiveInt


class LoginThrottlingSettings(SettingsSection):
    """Backoff on failed logins, per email and per client address (accounts.md,
    Throttling)."""

    window_minutes: PositiveInt
    free_failures_per_email: PositiveInt
    free_failures_per_client_address: PositiveInt
    initial_backoff_seconds: PositiveInt
    maximum_backoff_seconds: PositiveInt

    @model_validator(mode="after")
    def _backoff_bounds_are_ordered(self) -> Self:
        if self.maximum_backoff_seconds < self.initial_backoff_seconds:
            message = "maximum_backoff_seconds must not be below initial_backoff_seconds"
            raise ValueError(message)
        return self


_UNLIMITED: Final = "unlimited"


class MemberPermissionSettings(SettingsSection):
    """What the installation lets every member do beyond their project roles (J-1), at the
    first start. Administrators then change it in the installation settings (accounts.md
    ST-1); administrators may do all of it, without a limit."""

    create_projects: bool
    project_limit: PositiveInt | None
    """How many projects one member may create; `"unlimited"` in TOML, None here."""
    creator_curates: bool
    """Whoever creates a project, administrator or member, curates every item kind in it."""

    @field_validator("project_limit", mode="before")
    @classmethod
    def _unlimited_is_none(cls, project_limit: object) -> object:
        return None if project_limit == _UNLIMITED else project_limit


class ChangeKind(StrEnum):
    """The kinds of change module B tells apart for merging (ADR-0028-D2)."""

    EDITORIAL = "editorial"
    PROCESS = "process"
    DATA_MODEL = "data_model"
    EXECUTABLE = "executable"
    GOVERNANCE = "governance"
    CORPUS = "corpus"
    KNOWLEDGE_DATA = "knowledge_data"


class SelfMerge(StrEnum):
    """Whether an author's own curator coverage counts for a merge (ADR-0028-D3)."""

    ALLOWED = "allowed"
    ONLY_WITHOUT_OTHER_CURATOR = "only_without_other_curator"
    ONLY_WHEN_ALONE = "only_when_alone"
    """While the author is the project's only member."""
    NEVER = "never"


class MergeRuleSettings(SettingsSection):
    """One kind of change: the value for authors of each project role. Readers author
    nothing, so they have none (ADR-0028-D3)."""

    contributor: SelfMerge
    project_administrator: SelfMerge


class ProjectDefaultSettings(SettingsSection):
    """The rules a new project starts with, at the first start (accounts.md ST-1).
    Administrators then change these defaults in the installation settings."""

    new_member_role: Literal["reader", "contributor", "project_administrator"]
    personal_skills_in_shared_threads: bool
    """J-2: a Thread's host may use their personal skills in a shared Thread."""
    publish_to_researchspace: bool
    """F5: releases may go to the installation's ResearchSpace (knowledge-data.md K-13)."""
    release_roles: tuple[Literal["reader", "contributor", "project_administrator"], ...]
    """F17: the project roles that may make releases (built provisionally)."""
    memory_keep_roles: tuple[Literal["reader", "contributor", "project_administrator"], ...]
    """ADR-0031 D5: the project roles that may keep project memories (built provisionally)."""
    memory_edit_roles: tuple[Literal["reader", "contributor", "project_administrator"], ...]
    """The project roles that may edit any project memory; its owner always may."""
    memory_approve_roles: tuple[Literal["reader", "contributor", "project_administrator"], ...]
    """The project roles that may confirm or discard proposed project memories."""
    installation_merges_system_changes: bool
    """MA-C1: the installation merges the system change it proposes in a project; off, the
    change waits for the project's curators (built provisionally)."""
    merge_rules: dict[ChangeKind, MergeRuleSettings]

    @model_validator(mode="after")
    def _every_kind_has_a_rule(self) -> Self:
        if set(self.merge_rules) != set(ChangeKind):
            message = "merge_rules needs exactly one entry per kind of change"
            raise ValueError(message)
        return self


class CompanionAppSettings(SettingsSection):
    """One companion application that signs in through DMW (ADR-0024)."""

    app_id: str = Field(pattern=r"^[a-z][a-z0-9_]{0,62}$")
    client_id: str = Field(min_length=1, max_length=200)
    """The OIDC client ID registered with the engine; A releases claims to it only."""
    scopes: tuple[str, ...]
    """The scopes consent may grant. `openid` is always needed."""
    roles: tuple[str, ...]
    """Released as the `roles` claim: what the app's interface lets any DMW account do. They
    open screens only; DMW decides every save (ADR-0024)."""
    service_token_sha256: str = Field(pattern=r"^([0-9a-f]{64})?$")
    """SHA-256 of the token the app's save gateway presents (companion-proposals.md CP-2).
    Empty: the app cannot submit proposals."""


class CompanionIdentitySettings(SettingsSection):
    """The outward OIDC bridge: Ory Hydra as the engine, A as login and consent (ADR-0024)."""

    engine_admin_url: str
    """Hydra's private administration URL. Empty: the bridge is off."""
    issuer: str
    """The issuer URL the companion apps see; the exact `iss` of the identity tokens."""
    revocation_retry_seconds: PositiveInt
    apps: tuple[CompanionAppSettings, ...]

    @model_validator(mode="after")
    def _apps_need_the_engine_and_are_unique(self) -> Self:
        if self.apps and not (self.engine_admin_url and self.issuer):
            message = "companion apps need engine_admin_url and issuer"
            raise ValueError(message)
        ids = [app.app_id for app in self.apps]
        client_ids = [app.client_id for app in self.apps]
        if len(set(ids)) != len(ids) or len(set(client_ids)) != len(client_ids):
            message = "companion apps need unique app_id and client_id values"
            raise ValueError(message)
        return self


_LOOPBACK_HOSTS: Final = ("127.0.0.1", "localhost", "[::1]")


def _https_or_loopback(url: str) -> str:
    """A provider's address: `https://`, or plain `http://` on this machine (a test's fake)."""
    parts = urlsplit(url)
    if parts.scheme == "https" and parts.hostname:
        return url
    if parts.scheme == "http" and parts.netloc.rsplit(":", 1)[0] in _LOOPBACK_HOSTS:
        return url
    message = "must be an https:// address (http:// only on loopback)"
    raise ValueError(message)


class GitHubAppSettings(SettingsSection):
    """The installation's GitHub App (ADR-0035 D4; its appendix says how to register it).
    The secrets are files, never values: the App's private key (PEM) and its client secret.
    Without all four of `app_id`, `client_id`, `private_key_file` and
    `client_secret_file`, the GitHub connection is off and says so."""

    app_id: str = Field(pattern=r"^$|^[0-9]{1,20}$")
    client_id: str = Field(pattern=r"^$|^[A-Za-z0-9._-]{1,100}$")
    private_key_file: str
    client_secret_file: str
    web_url: str
    """Where people authorize the App and where repositories live (`https://github.com`)."""
    api_url: str
    """GitHub's REST API (`https://api.github.com`)."""
    request_timeout_seconds: int = Field(ge=1, le=120)

    @field_validator("web_url", "api_url", mode="after")
    @classmethod
    def _provider_address(cls, url: str) -> str:
        return _https_or_loopback(url.rstrip("/"))

    @property
    def configured(self) -> bool:
        return all((self.app_id, self.client_id, self.private_key_file, self.client_secret_file))


class ExternalConnectionSettings(SettingsSection):
    """People's connections to outside services such as GitHub (ADR-0035). Kept apart from
    DMW's own accounts and sessions; their tokens are sealed in the server's `[vault]`."""

    connect_attempt_lifetime_seconds: int = Field(ge=60, le=3600)
    """How long a started "Connect" may take until the provider sends the person back."""
    github: GitHubAppSettings


class AccountsSettings(SettingsSection):
    """Accounts and projects (module A)."""

    first_administrator_setup_token: SecretStr
    session_lifetime_minutes: PositiveInt
    invitation_lifetime_hours: PositiveInt
    password_minimum_length: int = Field(ge=8)
    password_maximum_length: int = Field(le=4096)
    self_registration: SelfRegistration
    sign_up: SignUpSettings
    email_token_lifetime_minutes: int = Field(ge=5, le=1440)
    session_cookie: SessionCookieSettings
    password_hashing: PasswordHashingSettings
    email: EmailSettings
    request_throttling: RequestThrottlingSettings
    member_suggestions: MemberSuggestionSettings
    login_throttling: LoginThrottlingSettings
    member_permissions: MemberPermissionSettings
    project_defaults: ProjectDefaultSettings
    companion_identity: CompanionIdentitySettings
    external_connections: ExternalConnectionSettings

    @field_validator("first_administrator_setup_token", mode="after")
    @classmethod
    def _setup_token_is_empty_or_long(cls, setup_token: SecretStr) -> SecretStr:
        length = len(setup_token.get_secret_value())
        if 0 < length < _FIRST_ADMINISTRATOR_SETUP_TOKEN_MINIMUM_LENGTH:
            message = (
                f"must be empty (setup closed) or at least "
                f"{_FIRST_ADMINISTRATOR_SETUP_TOKEN_MINIMUM_LENGTH} characters"
            )
            raise ValueError(message)
        return setup_token

    @model_validator(mode="after")
    def _password_length_bounds_are_ordered(self) -> Self:
        if self.password_maximum_length < self.password_minimum_length:
            message = "password_maximum_length must not be below password_minimum_length"
            raise ValueError(message)
        return self
