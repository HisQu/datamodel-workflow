"""The one configuration of the DMW server (NFR-13, NFR-14, architecture §7).

`DmwSettings` has one section per module plus `server`, `mongo` and `logging`. No setting
has a default in code: every default lives in `configuration_defaults.toml` next to this
file. Values are layered, later layers winning:

1. `configuration_defaults.toml` (checked in, shipped with the package);
2. an optional local TOML file with the same layout, named by the environment variable
   `DMW_LOCAL_CONFIGURATION_FILE`;
3. environment variables `DMW_<SECTION>__<SETTING>`, for example `DMW_MONGO__DATABASE_NAME`.

Any invalid, unknown or missing value stops startup with `ErrorCode.CONFIGURATION_INVALID`,
naming each offending setting. Values themselves are never echoed, since some are secret.
"""

from __future__ import annotations

import tomllib
from enum import StrEnum
from importlib import resources
from typing import TYPE_CHECKING, Final, override

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    PositiveInt,
    SecretStr,
    ValidationError,
    field_validator,
)
from pydantic_settings import BaseSettings, PydanticBaseSettingsSource, SettingsConfigDict

from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path

    from pydantic import JsonValue

ENVIRONMENT_VARIABLE_PREFIX: Final = "DMW_"
ENVIRONMENT_VARIABLE_NESTED_DELIMITER: Final = "__"
LOCAL_CONFIGURATION_FILE_ENVIRONMENT_VARIABLE: Final = "DMW_LOCAL_CONFIGURATION_FILE"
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


class AccountsSettings(SettingsSection):
    """Accounts and projects (module A). No settings yet."""


class ContentSettings(SettingsSection):
    """Project content (module B). No settings yet."""


class ThreadsSettings(SettingsSection):
    """Threads (module C). No settings yet."""


class DataSettings(SettingsSection):
    """Knowledge data (module D). No settings yet."""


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


def load_settings(*, local_configuration_file: Path | None) -> DmwSettings:
    """Load and validate the configuration, or raise `ErrorCode.CONFIGURATION_INVALID`."""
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
                "environment_variable": ENVIRONMENT_VARIABLE_PREFIX
                + ENVIRONMENT_VARIABLE_NESTED_DELIMITER.join(setting_path).upper(),
                "problem": validation_problem["msg"],
            }
        )
    return DmwError(
        ErrorCode.CONFIGURATION_INVALID,
        f"The configuration is invalid. {'; '.join(summary_parts)}",
        details={"problems": problems},
    )
