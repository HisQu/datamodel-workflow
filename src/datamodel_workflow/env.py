from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path

from dotenv import load_dotenv

from .application_settings import ApplicationSettings, load_application_settings
from .runtime_bootstrap import install_global_log_redaction

_HAIU_RUNTIME_BOOTSTRAPPED = False


def bootstrap_haiu_runtime() -> None:
    """Load haiu/AppRC runtime layers after DMW env files are in os.environ."""
    global _HAIU_RUNTIME_BOOTSTRAPPED
    if _HAIU_RUNTIME_BOOTSTRAPPED:
        return

    from haiu.config import HAIU_CONFIG  # type: ignore[import-not-found]

    HAIU_CONFIG.bootstrap()
    _HAIU_RUNTIME_BOOTSTRAPPED = True


def load_legacy_runtime_env() -> None:
    """Compatibility precedence: process/env.shared, overriding .env, then HAIU.

    Services using explicit settings resolve them before this mutation and retain
    the injected object. Compatibility callers continue reading this environment.
    """
    install_global_log_redaction()
    root = Path(__file__).resolve().parents[2]
    load_dotenv(root / "env.shared", override=False)
    load_dotenv(root / ".env", override=True)
    bootstrap_haiu_runtime()


def load_runtime_env() -> None:
    """Compatibility entry point for existing startup/CLI callers."""
    load_legacy_runtime_env()


def capture_application_environment() -> dict[str, str]:
    """Keep the approved DMW settings source stable across legacy bootstrap."""
    captured = {key: value for key, value in os.environ.items()
                if key.lower().startswith("dmw_")
                and key.lower() != "dmw_connection_keyring"}
    for key, value in captured.items():
        if key.lower() == "dmw_project_config" and value:
            captured[key] = str(Path(value).resolve())
    return captured


def load_application_runtime(*, environ: Mapping[str, str] | None = None) -> ApplicationSettings:
    """Capture explicit settings before compatibility bootstrap changes the environment."""
    settings = load_application_settings(environ=environ)
    load_legacy_runtime_env()
    return settings
