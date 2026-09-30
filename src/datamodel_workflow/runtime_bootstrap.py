from __future__ import annotations

import importlib.util
import logging
import os
import re
import sys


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

    def _redacting_factory(*args: object, **kwargs: object) -> logging.LogRecord:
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
