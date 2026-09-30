"""Settings owners for explicit application composition and private JWT runtime data.

Precedence: explicit nonsecret overrides > captured process environment > approved
YAML files (last wins) > defaults. Only DMW_ variables are part of this contract.
There is no .env discovery, private-file loading or provider setup. JWT settings are
resolved separately and lazily after compatibility bootstrap; they never enter the
serializable application configuration.
"""

from __future__ import annotations

import os
from collections.abc import Mapping, Sequence
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field, SecretStr, ValidationError, field_validator, model_validator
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
from .export.config import ExportConfig


_JWT_SECRET_ERROR = "JWT_SECRET must be configured with a non-default secret of at least 32 UTF-8 bytes"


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

    @model_validator(mode="after")
    def runner_deadline_fits_workflow(self) -> ApplicationSettings:
        if (self.runners.enabled_completion_providers
                and self.runners.completion_deadline_seconds > self.workflow.worker.run_timeout_seconds):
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
    }
    # scripts/dev_server.py owns this existing launcher option, not the backend.
    captured.pop("dmw_dev_log_dir", None)
    # The connection secret owner reads this only when encrypting/decrypting keys.
    # It must never enter the serializable project configuration or its identity.
    captured.pop("dmw_connection_keyring", None)
    configured_path = captured.pop("dmw_project_config", "")
    paths = (
        tuple(config_files)
        if config_files is not None
        else ((Path(configured_path),) if configured_path else ())
    )
    for name in captured:
        if (
            name.startswith("dmw_")
            and name[4:].split("__", 1)[0] not in ApplicationSettings.model_fields
        ):
            raise SettingsError(
                f"Unknown setting {name.upper()}; expected "
                + ", ".join(f"DMW_{field.upper()}" for field in ApplicationSettings.model_fields)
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
                InitSettingsSource(settings_cls, dict(overrides or {})),
                environment,
                *(InitSettingsSource(settings_cls, values) for values in files),
            )

    return _ResolvedSettings()
