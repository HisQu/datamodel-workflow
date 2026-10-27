"""Settings of the server process itself: HTTP, MongoDB and logging."""

from __future__ import annotations

import ipaddress
import pathlib
from enum import StrEnum
from typing import Final

from pydantic import Field, PositiveInt, SecretStr, field_validator

from dmw.kernel.config.section import SettingsSection

_MONGO_URL_SCHEMES: Final = ("mongodb://", "mongodb+srv://")


class ServerSettings(SettingsSection):
    host: str = Field(min_length=1)
    port: int = Field(ge=1, le=65535)
    api_documentation: bool
    """Serve /api/docs, /api/redoc and /api/openapi.json. Off where DMW is hosted."""
    trusted_proxy_addresses: tuple[str, ...]
    """Proxies whose `X-Forwarded-For` names the client address (uvicorn's
    `forwarded_allow_ips`): addresses or networks; none by default. `*` trusts every peer,
    so any client can name any address; the server warns at startup."""
    dmw_library_seed_directory: pathlib.Path
    """The DMW library this release ships, which every start installs (ADR-0037 D1).
    Relative to the server's working directory."""

    @property
    def loopback_only(self) -> bool:
        """Whether the server listens on this machine alone: a developer PC, not an
        installation that faces the network."""
        if self.host == "localhost":
            return True
        try:
            return ipaddress.ip_address(self.host).is_loopback
        except ValueError:
            return False


class VaultSettings(SettingsSection):
    """The server's one secret vault (`dmw.kernel.secret_vault`): server keys (ADR-0023) and
    external connections (ADR-0035) seal their secrets with it."""

    key_encryption_key_file: str
    """The active key-encryption key: 32 random bytes, base64, in a file outside MongoDB.
    Empty: the vault is off, and so is every feature that seals secrets."""
    previous_key_encryption_key_files: tuple[str, ...]
    """Older key-encryption keys that still open what they sealed."""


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
