from __future__ import annotations

import logging
import os

try:
    from gta.model_definitions import resolve_model_api
except Exception:  # pragma: no cover
    resolve_model_api = None

logger = logging.getLogger(__name__)

DEFAULT_MODEL_FALLBACK = "gemini-3-flash-preview"
DEFAULT_MODEL_ENV_VAR = "DEFAULT_MODEL_NAME"
DEFAULT_BATCH_WARNING_REGEST_THRESHOLD = 15
DEFAULT_BATCH_ESTIMATED_MINUTES_PER_REGEST = 5.0


def _is_supported_gta_model_name(model_name: str) -> bool:
    if not model_name:
        return False
    if resolve_model_api is None:
        return True
    try:
        resolve_model_api(model_name)
    except Exception:
        return False
    return True


def get_default_model_name() -> str:
    configured_value = os.getenv(DEFAULT_MODEL_ENV_VAR, "").strip()
    if not configured_value:
        return DEFAULT_MODEL_FALLBACK

    if _is_supported_gta_model_name(configured_value):
        return configured_value

    logger.warning(
        "Ignoring unsupported %s='%s'; falling back to '%s'.",
        DEFAULT_MODEL_ENV_VAR,
        configured_value,
        DEFAULT_MODEL_FALLBACK,
    )
    return DEFAULT_MODEL_FALLBACK


def _get_positive_int_env(var_name: str, default_value: int) -> int:
    raw_value = os.getenv(var_name, "").strip()
    if not raw_value:
        return default_value
    try:
        parsed = int(raw_value)
    except ValueError:
        logger.warning(
            "Ignoring invalid %s='%s'; falling back to %s.",
            var_name,
            raw_value,
            default_value,
        )
        return default_value
    if parsed < 1:
        logger.warning(
            "Ignoring non-positive %s='%s'; falling back to %s.",
            var_name,
            raw_value,
            default_value,
        )
        return default_value
    return parsed


def _get_positive_float_env(var_name: str, default_value: float) -> float:
    raw_value = os.getenv(var_name, "").strip()
    if not raw_value:
        return default_value
    try:
        parsed = float(raw_value)
    except ValueError:
        logger.warning(
            "Ignoring invalid %s='%s'; falling back to %s.",
            var_name,
            raw_value,
            default_value,
        )
        return default_value
    if parsed <= 0:
        logger.warning(
            "Ignoring non-positive %s='%s'; falling back to %s.",
            var_name,
            raw_value,
            default_value,
        )
        return default_value
    return parsed


DEFAULT_MODEL_NAME = get_default_model_name()
BATCH_WARNING_REGEST_THRESHOLD = _get_positive_int_env(
    "BATCH_WARNING_REGEST_THRESHOLD",
    DEFAULT_BATCH_WARNING_REGEST_THRESHOLD,
)
BATCH_ESTIMATED_MINUTES_PER_REGEST = _get_positive_float_env(
    "BATCH_ESTIMATED_MINUTES_PER_REGEST",
    DEFAULT_BATCH_ESTIMATED_MINUTES_PER_REGEST,
)
