from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from dotenv import load_dotenv

from .application_settings import (
    ApplicationSettings,
    load_application_settings,
    capture_application_environment as capture_application_environment,
)
from .runtime_bootstrap import install_global_log_redaction


def load_runtime_env() -> None:
    """Load shared defaults, then private deployment values, with log redaction.

    Stable application policy is captured before this bootstrap; private runtime
    settings are resolved afterwards by their named settings owners.
    """
    install_global_log_redaction()
    import os

    if os.environ.get("DMW_DEMO_ROOT"):
        return
    root = Path(__file__).resolve().parents[2]
    load_dotenv(root / "env.shared", override=False)
    load_dotenv(root / ".env", override=True)


def load_application_runtime(
    *, environ: Mapping[str, str] | None = None
) -> ApplicationSettings:
    """Resolve stable application policy before loading private deployment values."""
    settings = load_application_settings(environ=environ)
    load_runtime_env()
    return settings
