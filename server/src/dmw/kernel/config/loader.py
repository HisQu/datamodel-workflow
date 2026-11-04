"""The whole configuration, how it is loaded and layered, and the `DMW_` environment variables."""

from __future__ import annotations

import os
import tomllib
from importlib import resources
from typing import TYPE_CHECKING, Final, Self, override

from pydantic import BaseModel, ValidationError, model_validator
from pydantic_settings import BaseSettings, PydanticBaseSettingsSource, SettingsConfigDict

from dmw.kernel.capability_vocabulary import CapabilityDefinition, CapabilityVocabulary
from dmw.kernel.config.accounts import AccountsSettings
from dmw.kernel.config.content import CapabilitySetting, ContentSettings
from dmw.kernel.config.data import DataSettings
from dmw.kernel.config.server import (
    LoggingSettings,
    MongoSettings,
    ServerSettings,
    VaultSettings,
)
from dmw.kernel.config.threads import ThreadsSettings
from dmw.kernel.errors import DmwError, ErrorCode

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
CONNECTOR_ENVIRONMENT_VARIABLE_PREFIX: Final = "DMW_CONNECTOR_"
"""The connector's own variables, such as `DMW_CONNECTOR_DATA_DIRECTORY`: the `DMW_` namespace
has two owners, and a shell that runs both passes them to the server, which ignores them. No
server section is named `connector`, so none of them is a server setting."""
TEST_ENVIRONMENT_VARIABLE_PREFIX: Final = "DMW_TEST_"
"""Test inputs belong to the test suite, not to server settings."""
DEFAULTS_FILE_NAME: Final = "configuration_defaults.toml"
_DEFAULTS_FILE_PACKAGE: Final = "dmw.kernel"


type ConfigurationValues = dict[str, object]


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
    vault: VaultSettings
    accounts: AccountsSettings
    content: ContentSettings
    threads: ThreadsSettings
    data: DataSettings

    @model_validator(mode="after")
    def _developer_runtime_only_on_a_developer_pc(self) -> Self:
        """ADR-0030: the server may drive Docker for ResearchSpace only on a developer PC,
        where it listens on loopback alone; an installation's server faces the network."""
        researchspace = self.data.researchspace
        if researchspace.configured and not self.server.loopback_only:
            message = (
                "data.researchspace.runtime: developer_compose runs Docker from the server and "
                "is for a developer PC only (server.host on loopback); an installation needs "
                "the DMW supervisor (ADR-0030)"
            )
            raise ValueError(message)
        return self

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


def shipped_content_settings() -> ContentSettings:
    """The `[content]` settings `configuration_defaults.toml` ships, for code that writes
    item files as the server does without its configuration, such as a seed load."""
    return ContentSettings.model_validate(_shipped_default_values().get("content"))


def _shipped_default_values() -> ConfigurationValues:
    return _parse_toml(
        resources.files(_DEFAULTS_FILE_PACKAGE)
        .joinpath(DEFAULTS_FILE_NAME)
        .read_text(encoding="utf-8"),
        source_name=DEFAULTS_FILE_NAME,
    )


def shipped_capability_vocabulary() -> CapabilityVocabulary:
    """The vocabulary `configuration_defaults.toml` ships (CAP-5), for compositions built
    without settings, such as tests and seed checks."""
    content = _shipped_default_values().get("content")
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
        if name.upper().startswith(ENVIRONMENT_VARIABLE_PREFIX)
        and not name.upper().startswith(
            (CONNECTOR_ENVIRONMENT_VARIABLE_PREFIX, TEST_ENVIRONMENT_VARIABLE_PREFIX)
        )
        and name.upper() not in known_names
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
