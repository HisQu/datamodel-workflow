from __future__ import annotations

from pathlib import Path

from dotenv import load_dotenv

from .runtime_bootstrap import install_global_log_redaction

_HAIU_RUNTIME_BOOTSTRAPPED = False


def bootstrap_haiu_runtime() -> None:
    """Load haiu/AppRC runtime layers after DMW env files are in os.environ."""
    global _HAIU_RUNTIME_BOOTSTRAPPED
    if _HAIU_RUNTIME_BOOTSTRAPPED:
        return

    from haiu.config import HAIU_CONFIG

    HAIU_CONFIG.bootstrap()
    _HAIU_RUNTIME_BOOTSTRAPPED = True


def load_runtime_env() -> None:
    """Load DMW env files, then bootstrap haiu without overriding DMW values."""
    install_global_log_redaction()
    root = Path(__file__).resolve().parents[2]
    load_dotenv(root / "env.shared", override=False)
    load_dotenv(root / ".env", override=True)
    bootstrap_haiu_runtime()
