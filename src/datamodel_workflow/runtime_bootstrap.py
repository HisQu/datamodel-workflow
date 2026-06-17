from __future__ import annotations

import importlib.util
import logging
import os
import re
import sys
from logging import getLogger
from pathlib import Path

from dotenv import load_dotenv

from haiu.config import bootstrap_haiu_env

log = getLogger(__name__)
MONGO_URI_CREDENTIALS_PATTERN = re.compile(
    r"(mongodb(?:\+srv)?://[^:/\s@]+:)([^@\s/]+)(@)",
    re.IGNORECASE,
)


def ensure_stdlib_uuid_preload() -> None:
    """
    Force stdlib `uuid` into sys.modules.
    Prevents accidental shadowing by the legacy PyPI `uuid` package.
    """
    loaded_uuid = sys.modules.get("uuid")
    loaded_uuid_path = (
        str(getattr(loaded_uuid, "__file__", "")).replace("\\", "/").lower()
    )
    if loaded_uuid is not None and "/site-packages/uuid.py" not in loaded_uuid_path:
        return

    if loaded_uuid is not None:
        sys.modules.pop("uuid", None)

    stdlib_uuid_path = os.path.join(os.path.dirname(os.__file__), "uuid.py")
    spec = importlib.util.spec_from_file_location("uuid", stdlib_uuid_path)
    if spec is None or spec.loader is None:
        import uuid as stdlib_uuid  # noqa: PLC0415

        sys.modules["uuid"] = stdlib_uuid
        return

    uuid_module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(uuid_module)
    sys.modules["uuid"] = uuid_module


def redact_sensitive_text(value: str) -> str:
    return MONGO_URI_CREDENTIALS_PATTERN.sub(r"\1***\3", value)


def install_global_log_redaction() -> None:
    if getattr(logging, "_datamodel_log_redaction_installed", False):
        return

    original_factory = logging.getLogRecordFactory()

    def _redacting_factory(*args, **kwargs):
        record = original_factory(*args, **kwargs)
        if isinstance(record.msg, str):
            record.msg = redact_sensitive_text(record.msg)

        if isinstance(record.args, tuple):
            record.args = tuple(
                redact_sensitive_text(arg) if isinstance(arg, str) else arg
                for arg in record.args
            )
        elif isinstance(record.args, dict):
            record.args = {
                key: redact_sensitive_text(arg) if isinstance(arg, str) else arg
                for key, arg in record.args.items()
            }
        elif isinstance(record.args, str):
            record.args = redact_sensitive_text(record.args)

        return record

    logging.setLogRecordFactory(_redacting_factory)
    setattr(logging, "_datamodel_log_redaction_installed", True)


# ===============================================================
# == Env
# ===============================================================


# !! This is required because dotenv is CWD dependent.
# > Also, this saves load_dotenv from recursing up directory tree
# > ./src/datamodel_workflow/runtime_env.py -> ./.env
_PROJECT_ROOT = Path(__file__).resolve().parents[2]
_ENV_FILE = _PROJECT_ROOT / ".env"

# > Parent package of __file__ (used for logging).
_PKG = __spec__.parent if __spec__ else "main"


def load_project_env(
    *,
    env_file_overrides_environ: bool = False,
    bootstrap_haiu: bool = True,
) -> None:
    """
    A replacement for `dotenv.load_dotenv()` at entrypoints and should
    behave like a load_dotenv() wrapper, populating `os.environ` from
    .env file and (optionally) Haiu's internal .env logic.

    Default Precedence:

    0. Current shell: Your current shell owns the process, e.g. `export
       VAR=val` before running will be respected.
    1. Project .env file: Populate `os.environ` without overriding values from
       your shell, unless `env_file_overrides_os_environ` is True, in
       which case .env wins over shell exports (without changing shell,
       only `os.environ` is modified).
    2. haiu bootstrap: Populate `os.environ` with haiu-managed vars,
       without overriding values from your shell or the .env file.

    :param env_file_overrides_environ: Values from .env file win over previously set shell env vars.Defaults to False to ensure that manual exports stay dominant.
    :param bootstrap_haiu: Load haiu-managed env vars. If False, haiu's settings must be manually set, or haiu falls back to python-defined defaults, which we don't recommend.

    :return: Path to the loaded .env file
    """

    log.info(f"[dotenv {_PKG}] Begin bootstrapping project environment!")

    # -- Local .env
    log.info(
        f"[dotenv {_PKG}] (1) Loading env file. Overrides_os.environ={env_file_overrides_environ} - {_ENV_FILE} ..."
    )
    _has_loaded: bool = load_dotenv(_ENV_FILE, override=env_file_overrides_environ)
    if not _has_loaded:
        log.warning(f"[dotenv {_PKG}] Did not load anything from {_ENV_FILE}!")

    # -- Haiu's config
    if bootstrap_haiu:
        log.info(f"[dotenv {_PKG}] (2) Bootstrapping Haiu environment ...")
        bootstrap_haiu_env()
    else:
        log.info(f"[dotenv {_PKG}] Skipping haiu bootstrap.")

    log.info(f"[dotenv {_PKG}] Done bootstrapping environment!")
