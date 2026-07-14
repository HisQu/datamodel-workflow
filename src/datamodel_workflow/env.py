from __future__ import annotations

from pathlib import Path

from dotenv import load_dotenv

from .runtime_bootstrap import install_global_log_redaction


def load_runtime_env() -> None:
    """Load committed shared defaults first, then private local overrides."""
    install_global_log_redaction()
    root = Path(__file__).resolve().parents[2]
    load_dotenv(root / "env.shared", override=False)
    load_dotenv(root / ".env", override=True)
