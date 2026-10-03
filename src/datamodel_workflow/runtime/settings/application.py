"""Resolve stable nonsecret policy from explicit inputs, captured DMW values and YAML.

Precedence: overrides > captured environment > selected YAML files > defaults.
Foundation loading never discovers dotenv files or resolves private credentials.
"""

from __future__ import annotations

import os
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from types import MappingProxyType

import yaml
from pydantic import (
    Field,
    PrivateAttr,
    TypeAdapter,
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

from ...projects.config import ProjectConfig
from ...projects.administration import ProjectAdministrationPolicy
from ...projects.user_preferences import UserWorkspacePreferencesPolicy
from ...corpus.cq_capture import CQManagerCaptureConfig
from datamodel_workflow.datamodel.snapshots.config import SnapshotCatalog
from ...threads.config import WorkflowConfig
from ...runners.config import RunnerPolicy
from ...profile_portrait import PortraitPolicy
from ...export.config import ExportConfig
from .sandbox import SandboxPolicy


_PRIVATE_DMW_VARIABLES = frozenset({"dmw_connection_keyring", "dmw_password"})
_OVERRIDE_FIELDS = TypeAdapter(dict[str, Any])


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
    project_administration: ProjectAdministrationPolicy = Field(
        default_factory=ProjectAdministrationPolicy
    )
    cq_capture: CQManagerCaptureConfig = Field(default_factory=CQManagerCaptureConfig)
    snapshot_catalog: SnapshotCatalog | None = None
    workflow: WorkflowConfig = Field(default_factory=WorkflowConfig)
    workspace_preferences: UserWorkspacePreferencesPolicy = Field(
        default_factory=UserWorkspacePreferencesPolicy
    )
    runners: RunnerPolicy = Field(default_factory=RunnerPolicy)
    portrait: PortraitPolicy = Field(default_factory=PortraitPolicy)
    exports: ExportConfig = Field(default_factory=ExportConfig)
    sandbox: SandboxPolicy = Field(default_factory=SandboxPolicy)
    _configuration_source: _ApplicationConfigurationSource | None = PrivateAttr(
        default=None
    )
    _installation: ApplicationSettings | None = PrivateAttr(default=None)

    @property
    def installation(self) -> ApplicationSettings:
        """Trusted deployment policy; saved project settings never become ceilings."""
        return self._installation or self

    def with_project(self, project: ProjectConfig) -> ApplicationSettings:
        """Resolve a project snapshot without mutating deployment configuration."""
        resolved = self.model_copy(update={"project": project})
        resolved._installation = self.installation
        return resolved

    def current(self) -> ApplicationSettings:
        """Re-read selected YAML with captured precedence, or retain direct injection."""
        if self._installation is not None:
            return self._installation.current().with_project(self.project)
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
    # Local source-adapter selection is composition, not serialized project policy.
    captured.pop("dmw_demo_root", None)
    captured.pop("dmw_demo", None)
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
