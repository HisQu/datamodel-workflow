"""Settings of Threads (module C)."""

from __future__ import annotations

from typing import Final, Self

from pydantic import Field, PositiveInt, field_validator, model_validator

from dmw.kernel.config.section import SettingsSection, https_or_loopback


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
    release_folder: str
    """The connector's release channel (O-5): the folder the release job's releases are put
    in; empty offers none. See dmw.threads.connector_hub.release_channel."""


RESULT_PART_ENVELOPE_CHARACTERS: Final = 600
"""Room in an answer for everything but a result part's text: its fields and the sentence
before it (mcp-endpoint.md, Results in parts)."""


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
    maximum_inline_result_characters: int = Field(ge=2 * RESULT_PART_ENVELOPE_CHARACTERS)
    """The most of a result one answer gives: a larger one comes in parts that
    `read_result_part` reads (mcp-endpoint.md, Results in parts)."""
    maximum_skill_folder_bytes: PositiveInt
    """The most bytes of a turn's skills as one connector fetches them into its Run's box
    (threads.md T-3c)."""
    maximum_search_results: int = Field(ge=1, le=500)
    maximum_slice_iris: PositiveInt
    maximum_slice_depth: int = Field(ge=0, le=3)
    maximum_annotations_per_submission: PositiveInt
    run_tool_wait_seconds: PositiveInt
    """How long a `run_tool` call holds its request for the run's result (W2-6): below the
    60-second request timeout MCP clients default to, so a longer run is answered
    `tool_timed_out` and its result still arrives in the Thread."""
    maximum_tool_input_type_bytes: int = Field(ge=2000)
    """The most bytes of a published input schema's type: agents fit a tool's schema into a
    budget of their own and lose types beyond it (`api/mcp/client_schemas.py`)."""

    @model_validator(mode="after")
    def _a_result_is_read_in_half_a_turns_calls(self) -> Self:
        """A part holds at least half its room, as escaping at most doubles a character."""
        room = self.maximum_inline_result_characters - RESULT_PART_ENVELOPE_CHARACTERS
        most_parts = -(-2 * self.maximum_tool_result_characters // room)
        if most_parts > self.maximum_tool_calls_per_turn // 2:
            message = (
                f"the largest result comes in up to {most_parts} parts: raise "
                "maximum_inline_result_characters or lower maximum_tool_result_characters, "
                "so it is read in half of maximum_tool_calls_per_turn"
            )
            raise ValueError(message)
        return self


class LiveUpdatesSettings(SettingsSection):
    """The browser socket of Threads (threads.md T-15)."""

    allowed_origins: tuple[str, ...]
    """Origins a browser may open the socket from; empty means the server's own origin."""
    maximum_subscriptions_per_connection: PositiveInt
    maximum_queued_messages_per_connection: PositiveInt
    """Messages that wait for a browser slow to read; one further behind is closed, and it
    connects again from the last entry it has."""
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


class MemorySettings(SettingsSection):
    """Memories: notes and verbatim Thread passages kept at hand (memory.md MEM-9)."""

    enabled: bool
    """What becomes of a memory an agent saves is each person's own setting in their profile
    (ADR-0031 D5); every memory is its owner's alone (J-01 (a))."""
    maximum_span_characters: PositiveInt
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
    builtin_lease_seconds: int = Field(ge=3)
    """A built-in turn's claim (ADR-0026-D5): its holder renews it while the tool runs; after
    a stop, another process takes the turn over once it runs out."""
    upload_path: str = Field(pattern=r"^/[a-z0-9/_-]*[a-z0-9]$")
    upload_directory: str = Field(min_length=1)
    maximum_upload_bytes: PositiveInt
    maximum_streamed_upload_bytes: PositiveInt
    """For kinds the server reads line by line and never holds whole (derived records)."""
    upload_token_lifetime_seconds: PositiveInt


class SecretPatternSetting(SettingsSection):
    """A named RE2 pattern; text that matches it never enters a Thread's log (T-16)."""

    name: str = Field(pattern=r"^[a-z][a-z0-9_]{0,62}$")
    pattern: str = Field(min_length=1, max_length=500)


class ProviderSpendSettings(SettingsSection):
    """The providers' own spend on the server keys' accounts, shown in the admin console,
    monitoring only (Johannes, 2026-10-28; provider-routes.md PR-10). Each admin key is a file,
    never a value, like the other secrets; empty: that provider's spend is not read."""

    openai_admin_key_file: str
    """An OpenAI Admin API key (`sk-admin-...`): the organization's costs and hard spend limit."""
    openai_project_id: str = Field(pattern=r"^$|^proj_[A-Za-z0-9]{1,64}$")
    """Optional: the OpenAI project of the server keys; its costs and hard limit are shown
    then. Empty: the whole organization's."""
    openai_api_url: str
    anthropic_admin_key_file: str
    """An Anthropic Admin API key (`sk-ant-admin01-...`): the organization's cost report."""
    anthropic_spend_limit_usd: str = Field(pattern=r"^$|^[0-9]{1,9}(\.[0-9]{1,2})?$")
    """The monthly spend limit set in the Claude Console, typed in for display: Console
    organizations can't read it through the API. Empty: none shown."""
    anthropic_api_url: str
    request_timeout_seconds: int = Field(ge=1, le=120)
    cache_seconds: int = Field(ge=60)
    """How long one reading is shown before the providers are asked again; both report
    within minutes and ask to be read at most about once a minute."""

    @field_validator("openai_api_url", "anthropic_api_url", mode="after")
    @classmethod
    def _provider_address(cls, url: str) -> str:
        return https_or_loopback(url.rstrip("/"))


class ServerKeysSettings(SettingsSection):
    """Server keys and server hosts (ADR-0023, provider-routes.md, Configuration). They seal
    their keys in the server's vault (`[vault]`); without it they are off."""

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
    provider_spend: ProviderSpendSettings


FRAME_HEADROOM_BYTES: Final = 64 * 1024
"""A frame holds a turn's input plus everything else in `turn.start` (connector-protocol.md)."""


class ThreadsSettings(SettingsSection):
    """Threads (module C). See docs/components/threads.md, Configuration."""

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
    host_request_lifetime_minutes: PositiveInt
    """How long a request for the host role waits for the host before the asker is offered a
    fork instead (F55)."""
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
