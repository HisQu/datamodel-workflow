"""The one configuration of the DMW server (NFR-13, NFR-14, architecture §7).

`DmwSettings` has one section per module plus `server`, `mongo` and `logging`. No setting
has a default in code: every default lives in `configuration_defaults.toml` next to this
file. Values are layered, later layers winning:

1. `configuration_defaults.toml` (checked in, shipped with the package);
2. an optional local TOML file with the same layout, named by the environment variable
   `DMW_LOCAL_CONFIGURATION_FILE`;
3. environment variables `DMW_<SECTION>__<SETTING>`, for example `DMW_MONGO__DATABASE_NAME`.

Any invalid, unknown or missing value stops startup with `ErrorCode.CONFIGURATION_INVALID`,
naming each offending setting. So does a `DMW_` environment variable that names no setting
and is not one of `NON_SETTING_ENVIRONMENT_VARIABLES`. Values themselves are never echoed,
since some are secret.
"""

from __future__ import annotations

import os
import pathlib
import tomllib
from enum import StrEnum
from importlib import resources
from typing import TYPE_CHECKING, Annotated, Final, Literal, Self, override

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    PositiveInt,
    SecretStr,
    ValidationError,
    field_validator,
    model_validator,
)
from pydantic_settings import BaseSettings, PydanticBaseSettingsSource, SettingsConfigDict

from dmw.kernel.capability_vocabulary import (
    CapabilityDefinition,
    CapabilityValueType,
    CapabilityVocabulary,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.reference_texts import ProjectIdText

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from pathlib import Path

    from pydantic import JsonValue

ENVIRONMENT_VARIABLE_PREFIX: Final = "DMW_"
ENVIRONMENT_VARIABLE_NESTED_DELIMITER: Final = "__"
LOCAL_CONFIGURATION_FILE_ENVIRONMENT_VARIABLE: Final = "DMW_LOCAL_CONFIGURATION_FILE"
TEST_MONGO_URL_ENVIRONMENT_VARIABLE: Final = "DMW_TEST_MONGO_URL"
"""Read only by the test suite: the disposable MongoDB its integration tests use."""
NON_SETTING_ENVIRONMENT_VARIABLES: Final = frozenset(
    {LOCAL_CONFIGURATION_FILE_ENVIRONMENT_VARIABLE, TEST_MONGO_URL_ENVIRONMENT_VARIABLE}
)
"""`DMW_` variables that are not settings but are known, so they are not rejected."""
DEFAULTS_FILE_NAME: Final = "configuration_defaults.toml"
_DEFAULTS_FILE_PACKAGE: Final = "dmw.kernel"

_MONGO_URL_SCHEMES: Final = ("mongodb://", "mongodb+srv://")

type ConfigurationValues = dict[str, object]


class SettingsSection(BaseModel):
    """Base of every section: immutable, and unknown keys are errors, not ignored."""

    model_config = ConfigDict(frozen=True, extra="forbid")


class ServerSettings(SettingsSection):
    host: str = Field(min_length=1)
    port: int = Field(ge=1, le=65535)
    api_documentation: bool
    """Serve /api/docs, /api/redoc and /api/openapi.json. Off where DMW is hosted."""
    trusted_proxy_addresses: tuple[str, ...]
    """Proxies whose `X-Forwarded-For` names the client address (uvicorn's
    `forwarded_allow_ips`): addresses or networks; none by default. `*` trusts every peer,
    so any client can name any address; the server warns at startup."""


class MongoSettings(SettingsSection):
    connection_url: SecretStr
    database_name: str = Field(min_length=1, max_length=63, pattern=r"^[A-Za-z0-9_-]+$")
    server_selection_timeout_milliseconds: PositiveInt
    connect_timeout_milliseconds: PositiveInt

    @field_validator("connection_url", mode="after")
    @classmethod
    def _connection_url_uses_mongo_scheme(cls, connection_url: SecretStr) -> SecretStr:
        if not connection_url.get_secret_value().startswith(_MONGO_URL_SCHEMES):
            message = "must start with mongodb:// or mongodb+srv://"
            raise ValueError(message)
        return connection_url


class LogLevel(StrEnum):
    DEBUG = "debug"
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


class LoggingSettings(SettingsSection):
    level: LogLevel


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
    """What the installation lets every member do beyond their project roles (J-1).
    Administrators may do all of it, without a limit."""

    create_projects: bool
    project_limit: PositiveInt | None
    """How many projects one member may create; `"unlimited"` in TOML, None here."""
    creator_curates: bool
    """Whoever creates a project, administrator or member, curates every item kind in it."""

    @field_validator("project_limit", mode="before")
    @classmethod
    def _unlimited_is_none(cls, project_limit: object) -> object:
        return None if project_limit == _UNLIMITED else project_limit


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
    login_throttling: LoginThrottlingSettings
    member_permissions: MemberPermissionSettings
    companion_identity: CompanionIdentitySettings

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


type ConflictLevelName = Literal["conflict", "check", "info"]


class ConflictRuleSettings(SettingsSection):
    """The levels of the conflict check (requirements §6.10). See
    docs/components/reviews.md, R-5."""

    rules_version: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._@-]{0,99}$")
    term_removed: ConflictLevelName
    term_renamed: ConflictLevelName
    term_signature_changed: ConflictLevelName
    term_hierarchy_changed: ConflictLevelName
    term_label_changed: ConflictLevelName
    term_definition_changed: ConflictLevelName
    term_other_changed: ConflictLevelName
    term_added: ConflictLevelName
    check_regressed: ConflictLevelName
    unused_term_changed: ConflictLevelName


class SecondReviewerPolicy(StrEnum):
    """When a change set's executable items need a curator other than its authors (H-1)."""

    ALWAYS = "always"
    WHEN_SHARED = "when_shared"
    """When the project has more than one member; alone, its creator curates them."""
    NEVER = "never"


class ReviewSettings(SettingsSection):
    """Who may approve what (docs/components/reviews.md, Configuration)."""

    executable_items_require_second_reviewer: SecondReviewerPolicy


class CandidateFieldAction(StrEnum):
    ADD = "add"
    REPLACE = "replace"
    SKIP = "skip"


class CandidateSettings(SettingsSection):
    """Candidate proposals: possible duplicates of new terms (curation-ui.md CU-6)."""

    proposal_threshold: float = Field(ge=0, le=1)
    review_threshold: float = Field(ge=0, le=1)
    suggest_merge_threshold: float = Field(ge=0, le=1)
    bulk_keep_threshold: float = Field(ge=0, le=1)
    structural_bonus: float = Field(ge=0, le=1)
    maximum_per_term: PositiveInt
    field_defaults: dict[str, CandidateFieldAction]
    """Field choice defaults by predicate IRI, when merging a new term into another."""
    other_fields: CandidateFieldAction
    """The default for predicates `field_defaults` does not name."""


class CapabilitySetting(SettingsSection):
    """One key of the capability vocabulary (capabilities.md CAP-5)."""

    type: CapabilityValueType
    description: str = Field(min_length=1, max_length=500)
    met_by_any: tuple[str, ...] = ()


CapabilityKeySetting = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]{0,62}$")]


class HostingSettings(SettingsSection):
    """DMW's Git host (docs/components/content.md, ADR-0022). Built provisionally,
    awaiting acceptance."""

    git_executable: str = Field(min_length=1, max_length=500)
    """The `git` that runs `git http-backend`; a name on the PATH or a full path."""
    maximum_push_bytes: PositiveInt
    """Largest push request; a bigger one is refused before Git sees it."""
    maximum_command_bytes: PositiveInt
    """Largest list of ref commands opening a push."""
    request_timeout_seconds: PositiveInt
    """Longest a clone, fetch or push may run."""
    allow_local_mirrors: bool
    """Whether a mirror's upstream may be a local path or file:// address. Tests only."""
    mirror_check_interval_seconds: PositiveInt
    """How often the server looks for mirrors whose interval has passed."""
    token_lifetime_hours: PositiveInt
    """How long a Git token for a connector or a person works."""
    maximum_source_version_bytes: PositiveInt
    """Most bytes a tool input of kind `source_version` may select from one commit."""


class ContentSettings(SettingsSection):
    """Project content (module B). See docs/components/content.md and reviews.md,
    Configuration."""

    repositories_root_directory: pathlib.Path
    main_branch_name: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,99}$")
    committer_name: str = Field(min_length=1, max_length=200)
    committer_email: str = Field(min_length=3, max_length=200, pattern=r"^[^<>\s]+@[^<>\s]+$")
    synchronise_writes_to_disk: bool
    maximum_import_bytes: PositiveInt
    maximum_documents_per_import: PositiveInt
    maximum_document_characters: PositiveInt
    maximum_segment_depth: int = Field(ge=1, le=32)
    maximum_boundary_pattern_length: PositiveInt
    maximum_listed_items: PositiveInt
    maximum_item_bytes: PositiveInt
    maximum_item_triples: PositiveInt
    maximum_edits_per_commit: PositiveInt
    maximum_listed_diff_triples: PositiveInt
    maximum_prompt_characters: PositiveInt
    maximum_labels_per_list: PositiveInt
    maximum_workflow_steps: PositiveInt
    maximum_workflow_depth: int = Field(ge=1, le=8)
    maximum_tool_file_bytes: PositiveInt
    maximum_skill_description_characters: int = Field(ge=1, le=1024)
    search_index_directory: pathlib.Path
    maximum_search_query_characters: PositiveInt
    maximum_listed_conflict_findings: PositiveInt
    possible_duplicate_similarity: float = Field(ge=0, le=1)
    maximum_comment_characters: PositiveInt
    maximum_listed_discussion_entries: PositiveInt
    conflict_rules: ConflictRuleSettings
    reviews: ReviewSettings
    candidates: CandidateSettings
    hosting: HostingSettings
    capability_vocabulary: dict[CapabilityKeySetting, CapabilitySetting]
    """The capability keys steps may require and overrides may assert (CAP-5)."""

    @model_validator(mode="after")
    def _vocabulary_alternatives_exist(self) -> Self:
        for key, setting in self.capability_vocabulary.items():
            if setting.met_by_any and setting.type is not CapabilityValueType.BOOLEAN:
                message = f"capability_vocabulary.{key}: met_by_any needs a boolean capability"
                raise ValueError(message)
            for alternative in setting.met_by_any:
                known = self.capability_vocabulary.get(alternative)
                if known is None or known.type is not CapabilityValueType.BOOLEAN:
                    message = f"capability_vocabulary.{key}: {alternative} is no boolean capability"
                    raise ValueError(message)
        return self

    def vocabulary(self) -> CapabilityVocabulary:
        return CapabilityVocabulary(
            definitions={
                key: CapabilityDefinition(
                    key=key,
                    value_type=setting.type,
                    description=setting.description,
                    met_by_any=setting.met_by_any,
                )
                for key, setting in self.capability_vocabulary.items()
            }
        )


class ConnectorHubSettings(SettingsSection):
    """The connector hub and connector pairing. See docs/components/connector-protocol.md,
    Configuration."""

    public_origin: str = Field(pattern=r"^$|^(https|http)://[a-z0-9.-]+(:[0-9]{1,5})?$")
    heartbeat_interval_seconds: int = Field(ge=5, le=120)
    missed_heartbeats_before_offline: int = Field(ge=2)
    authentication_timeout_seconds: PositiveInt
    maximum_frame_bytes: PositiveInt
    turn_dispatch_timeout_seconds: int = Field(ge=5)
    progress_events_per_second: PositiveInt
    supported_protocol_versions: tuple[PositiveInt, ...] = Field(min_length=1)
    device_authorization_lifetime_seconds: int = Field(ge=60, le=3600)
    device_authorization_poll_interval_seconds: PositiveInt
    maximum_connectors_per_user: PositiveInt


class McpEndpointSettings(SettingsSection):
    """The MCP endpoint and its Thread-scoped tokens. See docs/components/mcp-endpoint.md,
    Configuration."""

    path: str = Field(pattern=r"^/api/[A-Za-z0-9/_-]+$")
    """Under `/api`, which the web server forwards to this server (Q-35)."""
    supported_protocol_versions: tuple[str, ...] = Field(min_length=1)
    allowed_origins: tuple[str, ...]
    server_instructions: str = Field(max_length=2000)
    token_lifetime_minutes: int = Field(ge=10, le=1440)
    maximum_request_bytes: PositiveInt
    maximum_tool_calls_per_turn: PositiveInt
    calls_per_minute_per_token: PositiveInt
    maximum_tool_result_characters: int = Field(ge=1000)
    maximum_search_results: int = Field(ge=1, le=500)
    maximum_slice_iris: PositiveInt
    maximum_slice_depth: int = Field(ge=0, le=3)
    maximum_annotations_per_submission: PositiveInt


class LiveUpdatesSettings(SettingsSection):
    """The browser socket of Threads (threads.md T-15)."""

    allowed_origins: tuple[str, ...]
    """Origins a browser may open the socket from; empty means the server's own origin."""
    maximum_subscriptions_per_connection: PositiveInt
    session_recheck_seconds: PositiveInt


class BatchRunSettings(SettingsSection):
    """Batch runs: one Workflow over many documents (workflows.md, As built: batch runs)."""

    maximum_items_per_batch: PositiveInt
    maximum_concurrency: PositiveInt
    """The most child Threads of one batch that have work at once, whatever the batch or
    the connector says."""
    maximum_automatic_attempts: PositiveInt
    """Attempts an item gets by itself when the provider refused its call before doing
    work (rate limit, credit, key); a further one needs the starter's retry."""
    rate_limit_backoff_seconds: PositiveInt
    """How long a batch starts no item after a provider asked it to slow down."""
    pause_after_consecutive_failures: PositiveInt
    """A batch pauses when this many items in a row failed, before the rest meet the same
    problem."""


type AgentMemoryPolicyName = Literal["keep", "confirm", "off"]


class MemorySettings(SettingsSection):
    """Memories: notes and verbatim Thread passages kept at hand (memory.md MEM-9)."""

    enabled: bool
    personal_agent_policy: AgentMemoryPolicyName
    """What becomes of a personal memory an agent saves, unless the project says otherwise."""
    project_agent_policy: AgentMemoryPolicyName
    maximum_span_characters: PositiveInt
    maximum_active_memories_per_project: PositiveInt
    maximum_active_personal_memories: PositiveInt
    """Per user and project."""
    memory_index_budget_tokens: PositiveInt
    maximum_saves_per_turn: PositiveInt
    stale_after_days: PositiveInt
    grace_days: PositiveInt
    proposal_expiry_days: PositiveInt
    retention_days: PositiveInt


class PreparationSettings(SettingsSection):
    """Turn preparation (threads.md T-4, workflows.md W-9)."""

    estimated_characters_per_token: PositiveInt


class ToolRunSettings(SettingsSection):
    """Tool turns (processes.md P-6)."""

    maximum_inline_input_bytes: PositiveInt
    maximum_scope_units: PositiveInt = 200_000
    maximum_inline_output_bytes: PositiveInt
    default_tool_timeout_seconds: PositiveInt
    upload_path: str = Field(pattern=r"^/[a-z0-9/_-]*[a-z0-9]$")
    upload_directory: str = Field(min_length=1)
    maximum_upload_bytes: PositiveInt
    upload_token_lifetime_seconds: PositiveInt


class SecretPatternSetting(SettingsSection):
    """A named RE2 pattern; text that matches it never enters a Thread's log (T-16)."""

    name: str = Field(pattern=r"^[a-z][a-z0-9_]{0,62}$")
    pattern: str = Field(min_length=1, max_length=500)


class TrialGrantSettings(SettingsSection):
    """The defaults of a trial grant (provider-routes.md PR-4)."""

    days: PositiveInt
    calls: PositiveInt
    tokens: PositiveInt


class ServerKeysSettings(SettingsSection):
    """Server keys and server hosts (ADR-0023, provider-routes.md, Configuration)."""

    key_encryption_key_file: str
    """The active key-encryption key: 32 random bytes, base64, in a file outside MongoDB.
    Empty: server keys are off."""
    previous_key_encryption_key_files: tuple[str, ...]
    """Older key-encryption keys that still open what they sealed."""
    gta_command: tuple[str, ...]
    """A command that runs GTA, `serve --stdio` appended. Empty: the pinned GTA through
    `uv tool run --from <gta_requirement>`."""
    gta_requirement: str = Field(min_length=1)
    """The pinned GTA, the connector's `[gta] requirement` (ADR-0020); a test fails when
    the two differ."""
    gta_exclude_newer: str = Field(min_length=1)
    """GTA's dependencies are resolved as of this time, as on the connector."""
    start_timeout_seconds: PositiveInt
    """Starting GTA, including its first install, may take this long."""
    gta_cache_directory: str
    """GTA's capability cache; empty: a folder in the system's temporary directory."""
    mcp_url: str = Field(pattern=r"^$|^https?://\S+$")
    """The MCP endpoint as GTA reaches it, such as `http://127.0.0.1:8000/api/mcp`. Empty:
    the URL a turn carries (public_origin + path)."""
    idle_stop_seconds: PositiveInt
    request_timeout_seconds: PositiveInt
    unknown_usage_tokens_per_call: PositiveInt
    """Tokens charged for a provider call whose counts are unknown; never 0."""
    maximum_concurrent_turns: PositiveInt
    trial: TrialGrantSettings


AnsweringPolicyName = Literal["addressed_or_step_due", "every_message"]
FRAME_HEADROOM_BYTES: Final = 64 * 1024
"""A frame holds a turn's input plus everything else in `turn.start` (connector-protocol.md)."""


class ThreadsSettings(SettingsSection):
    """Threads (module C). See docs/components/threads.md, Configuration."""

    default_answering_policy: AnsweringPolicyName
    agent_mention: str = Field(min_length=2, max_length=32, pattern=r"^\S+$")
    default_history_preamble: str = Field(pattern=r"^[a-z][a-z0-9_]{0,62}@[1-9][0-9]{0,3}$")
    host_offline_grace_seconds: int = Field(ge=0)
    reattach_on_reconnect: bool
    turn_orphan_timeout_seconds: int = Field(ge=60)
    default_turn_timeout_seconds: int = Field(ge=30)
    default_maximum_tool_rounds: PositiveInt
    append_retry_limit: PositiveInt
    maximum_message_characters: PositiveInt
    maximum_turn_input_bytes: PositiveInt
    maximum_entries_per_page: PositiveInt
    maximum_backfill_entries: PositiveInt
    host_offer_lifetime_hours: PositiveInt
    secret_patterns: tuple[SecretPatternSetting, ...]
    capability_overrides_file: str
    """An operator's TOML file of capability overrides for the installation (CAP-1);
    empty: none."""
    preparation: PreparationSettings
    tools: ToolRunSettings
    connector_hub: ConnectorHubSettings
    mcp_endpoint: McpEndpointSettings
    live_updates: LiveUpdatesSettings
    batches: BatchRunSettings
    server_keys: ServerKeysSettings
    memories: MemorySettings

    @model_validator(mode="after")
    def _a_turn_fits_in_a_frame(self) -> Self:
        if self.connector_hub.maximum_frame_bytes < (
            self.maximum_turn_input_bytes + FRAME_HEADROOM_BYTES
        ):
            message = (
                "connector_hub.maximum_frame_bytes must be at least maximum_turn_input_bytes "
                f"+ {FRAME_HEADROOM_BYTES} bytes"
            )
            raise ValueError(message)
        largest_tool_value = max(
            self.tools.maximum_inline_input_bytes, self.tools.maximum_inline_output_bytes
        )
        if self.connector_hub.maximum_frame_bytes < largest_tool_value + FRAME_HEADROOM_BYTES:
            message = (
                "connector_hub.maximum_frame_bytes must be at least the larger of "
                f"tools.maximum_inline_input_bytes and maximum_inline_output_bytes + "
                f"{FRAME_HEADROOM_BYTES} bytes"
            )
            raise ValueError(message)
        return self


class ShaclEngineName(StrEnum):
    """Which library runs SHACL shapes (checks.md, SHACL engines). Every choice gives the
    same findings; the differential test holds them to that."""

    PYSHACL_RDFLIB = "pyshacl_rdflib"
    """pySHACL on rdflib graphs: pure Python, the reference."""
    PYSHACL_OXIGRAPH = "pyshacl_oxigraph"
    """pySHACL on an Oxigraph store: SPARQL runs natively."""
    RUDOF = "rudof"
    """rudof (Rust) for the shapes it runs faithfully, pySHACL on Oxigraph for the rest."""


class CheckSettings(SettingsSection):
    """The embedded check engine's limits. See docs/components/checks.md."""

    shacl_engine: ShaclEngineName

    maximum_input_triples: PositiveInt
    maximum_inferred_triples: PositiveInt
    maximum_run_seconds: PositiveInt
    maximum_query_solutions: PositiveInt
    maximum_findings_per_check: PositiveInt
    maximum_concurrent_runs: PositiveInt


class KnowledgeSettings(SettingsSection):
    """Extraction results, datasets and their store. See docs/components/knowledge-data.md."""

    store_directory: pathlib.Path
    provenance_mapping_file: str
    """A TOML file; empty means the mapping shipped with module D (K-3)."""
    project_provenance_mapping_files: dict[ProjectIdText, pathlib.Path]
    """Project IDs mapped to project-owned TOML files; other projects use the default."""
    maximum_listed_extractions: PositiveInt
    maximum_members_per_version: PositiveInt
    maximum_package_quads: PositiveInt
    maximum_query_characters: PositiveInt
    maximum_query_solutions: PositiveInt


class IdentifierSettings(SettingsSection):
    """The base of every IRI DMW issues (K-4, ADR-0012). Chosen once per installation."""

    iri_base: str = Field(pattern=r"^https?://[a-z0-9.-]+(:[0-9]{1,5})?(/[A-Za-z0-9._~-]+)+$")
    """Scheme, host, optional port and at least one path segment, without a final slash.
    The server resolves every IRI under the path."""


_TARGET_ID_PATTERN: Final = r"^[a-z][a-z0-9_-]{0,62}$"


class GraphStoreTargetSettings(SettingsSection):
    """A SPARQL 1.1 Graph Store HTTP Protocol endpoint (NRESE, QLever, Oxigraph, Fuseki)."""

    id: str = Field(pattern=_TARGET_ID_PATTERN)
    title: str = Field(min_length=1, max_length=200)
    kind: Literal["graph_store"]
    endpoint: str = Field(pattern=r"^https?://[^\s?#]+$")
    """The Graph Store URL without query; `?graph=<IRI>` is added per graph."""
    bearer_token: SecretStr
    """Sent as `Authorization: Bearer`; empty sends none. Never logged."""


class DirectoryTargetSettings(SettingsSection):
    """A directory that receives N-Quads and TriG files, for QLever's index build."""

    id: str = Field(pattern=_TARGET_ID_PATTERN)
    title: str = Field(min_length=1, max_length=200)
    kind: Literal["directory"]
    directory: pathlib.Path


type ExportTargetSettings = Annotated[
    GraphStoreTargetSettings | DirectoryTargetSettings, Field(discriminator="kind")
]


class ExportSettings(SettingsSection):
    """Targets of the forward export (K-7). The file download needs none."""

    request_timeout_seconds: PositiveInt
    targets: tuple[ExportTargetSettings, ...]

    @model_validator(mode="after")
    def _target_ids_are_unique(self) -> Self:
        ids = [target.id for target in self.targets]
        if len(set(ids)) != len(ids):
            message = "export target ids must be unique"
            raise ValueError(message)
        return self


class CompanionAppDataSettings(SettingsSection):
    """What module D needs to turn one companion app's saves into proposals
    (companion-proposals.md CP-2). Its identity settings are under accounts."""

    app_id: str = Field(pattern=r"^[a-z][a-z0-9_]{0,62}$")
    export_target: str
    """The export target the app reads; a save's publication must have a receipt there."""
    correction_workflow: str
    """`<item>@<commit>` of the library Workflow "Correct knowledge data"; empty keeps
    admitted corrections waiting for delivery."""
    correction_step: str
    """The key of its `review_output` step."""


class DataSettings(SettingsSection):
    """Knowledge data (module D)."""

    checks: CheckSettings
    knowledge: KnowledgeSettings
    identifiers: IdentifierSettings
    exports: ExportSettings
    companion_apps: tuple[CompanionAppDataSettings, ...]

    @model_validator(mode="after")
    def _companion_apps_name_export_targets(self) -> Self:
        targets = {target.id for target in self.exports.targets}
        ids = [app.app_id for app in self.companion_apps]
        if len(set(ids)) != len(ids):
            message = "companion app ids must be unique"
            raise ValueError(message)
        unknown = [app.app_id for app in self.companion_apps if app.export_target not in targets]
        if unknown:
            message = f"companion apps name unknown export targets: {', '.join(unknown)}"
            raise ValueError(message)
        return self


class DmwSettings(BaseSettings):
    """The whole configuration. Build it with `load_settings`, not directly."""

    model_config = SettingsConfigDict(
        env_prefix=ENVIRONMENT_VARIABLE_PREFIX,
        env_nested_delimiter=ENVIRONMENT_VARIABLE_NESTED_DELIMITER,
        extra="forbid",
        frozen=True,
    )

    server: ServerSettings
    mongo: MongoSettings
    logging: LoggingSettings
    accounts: AccountsSettings
    content: ContentSettings
    threads: ThreadsSettings
    data: DataSettings

    @classmethod
    @override
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        # The merged configuration files arrive as init values; environment variables win.
        return (env_settings, init_settings)


def shipped_capability_vocabulary() -> CapabilityVocabulary:
    """The vocabulary `configuration_defaults.toml` ships (CAP-5), for compositions built
    without settings, such as tests and seed checks."""
    default_values = _parse_toml(
        resources.files(_DEFAULTS_FILE_PACKAGE)
        .joinpath(DEFAULTS_FILE_NAME)
        .read_text(encoding="utf-8"),
        source_name=DEFAULTS_FILE_NAME,
    )
    content = default_values.get("content")
    entries = content.get("capability_vocabulary", {}) if isinstance(content, dict) else {}
    return CapabilityVocabulary(
        definitions={
            key: CapabilityDefinition(
                key=key,
                value_type=setting.type,
                description=setting.description,
                met_by_any=setting.met_by_any,
            )
            for key, setting in (
                (key, CapabilitySetting.model_validate(value)) for key, value in entries.items()
            )
        }
    )


def load_settings(*, local_configuration_file: Path | None) -> DmwSettings:
    """Load and validate the configuration, or raise `ErrorCode.CONFIGURATION_INVALID`."""
    _reject_unknown_environment_variables(os.environ)
    default_values = _parse_toml(
        resources.files(_DEFAULTS_FILE_PACKAGE)
        .joinpath(DEFAULTS_FILE_NAME)
        .read_text(encoding="utf-8"),
        source_name=DEFAULTS_FILE_NAME,
    )
    local_values: ConfigurationValues = (
        _read_local_configuration_file(local_configuration_file)
        if local_configuration_file is not None
        else {}
    )
    file_values = merge_configuration_values(default_values, local_values)
    try:
        # Plain TOML tables go in; pydantic validates them into the typed sections.
        return DmwSettings(**file_values)  # type: ignore[arg-type]
    except ValidationError as error:
        raise _configuration_error_from(error) from error


def merge_configuration_values(
    base: Mapping[str, object], override: Mapping[str, object]
) -> ConfigurationValues:
    """Deep-merge two configuration trees; `override` wins. Tables merge key by key."""
    merged: ConfigurationValues = dict(base)
    for key, override_value in override.items():
        base_value = merged.get(key)
        if isinstance(base_value, dict) and isinstance(override_value, dict):
            merged[key] = merge_configuration_values(base_value, override_value)
        else:
            merged[key] = override_value
    return merged


def known_environment_variable_names() -> frozenset[str]:
    """Every `DMW_` name DMW reads: one per section and setting, plus the non-settings."""
    names: set[str] = set(NON_SETTING_ENVIRONMENT_VARIABLES)

    def add_fields_of(model: type[BaseModel], parent_path: tuple[str, ...]) -> None:
        for field_name, field in model.model_fields.items():
            field_path = (*parent_path, field_name)
            names.add(_environment_variable_for(field_path))
            annotation = field.annotation
            if isinstance(annotation, type) and issubclass(annotation, BaseModel):
                add_fields_of(annotation, field_path)

    add_fields_of(DmwSettings, ())
    return frozenset(names)


def _reject_unknown_environment_variables(environment: Mapping[str, str]) -> None:
    # pydantic-settings silently ignores a `DMW_` variable that matches no setting, so a
    # misspelt override would leave the default in force. It is an error instead.
    known_names = known_environment_variable_names()
    unknown_names = sorted(
        name
        for name in environment
        if name.upper().startswith(ENVIRONMENT_VARIABLE_PREFIX) and name.upper() not in known_names
    )
    if not unknown_names:
        return
    problems: list[JsonValue] = [
        {"environment_variable": name, "problem": "matches no setting"} for name in unknown_names
    ]
    raise DmwError(
        ErrorCode.CONFIGURATION_INVALID,
        f"Unknown environment variables: {', '.join(unknown_names)}. Each "
        f"{ENVIRONMENT_VARIABLE_PREFIX} variable must name a setting in {DEFAULTS_FILE_NAME} "
        f"as {ENVIRONMENT_VARIABLE_PREFIX}<SECTION>{ENVIRONMENT_VARIABLE_NESTED_DELIMITER}"
        f"<SETTING>.",
        details={"problems": problems},
    )


def _environment_variable_for(setting_path: Sequence[str]) -> str:
    return (
        ENVIRONMENT_VARIABLE_PREFIX
        + ENVIRONMENT_VARIABLE_NESTED_DELIMITER.join(setting_path).upper()
    )


def _read_local_configuration_file(path: Path) -> ConfigurationValues:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as error:
        raise DmwError(
            ErrorCode.CONFIGURATION_INVALID,
            f"The local configuration file '{path}' named by "
            f"{LOCAL_CONFIGURATION_FILE_ENVIRONMENT_VARIABLE} cannot be read.",
            details={"file": str(path)},
            cause=error,
        ) from error
    return _parse_toml(text, source_name=str(path))


def _parse_toml(text: str, *, source_name: str) -> ConfigurationValues:
    try:
        return tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        raise DmwError(
            ErrorCode.CONFIGURATION_INVALID,
            f"The configuration file '{source_name}' is not valid TOML: {error}",
            details={"file": source_name},
            cause=error,
        ) from error


def _configuration_error_from(error: ValidationError) -> DmwError:
    summary_parts: list[str] = []
    problems: list[JsonValue] = []
    for validation_problem in error.errors(include_input=False, include_url=False):
        setting_path = [str(part) for part in validation_problem["loc"]]
        setting = ".".join(setting_path)
        summary_parts.append(f"{setting}: {validation_problem['msg']}")
        problems.append(
            {
                "setting": setting,
                "environment_variable": _environment_variable_for(setting_path),
                "problem": validation_problem["msg"],
            }
        )
    return DmwError(
        ErrorCode.CONFIGURATION_INVALID,
        f"The configuration is invalid. {'; '.join(summary_parts)}",
        details={"problems": problems},
    )
