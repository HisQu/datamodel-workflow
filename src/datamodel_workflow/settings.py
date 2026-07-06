from __future__ import annotations

import logging
import os

try:
    from gta.model_definitions import resolve_model_api
except Exception:  # pragma: no cover
    resolve_model_api = None

from .kisski_model_overrides import resolve_kisski_model_override

logger = logging.getLogger(__name__)

DEFAULT_MODEL_FALLBACK = "gpt-oss-120b"
DEFAULT_ANNOTATION_MODEL_FALLBACK = "gpt-oss-120b"
DEFAULT_ONTOLOGY_MODEL_FALLBACK = "gpt-oss-120b"
DEFAULT_MODEL_ENV_VAR = "DEFAULT_MODEL_NAME"
DEFAULT_ANNOTATION_MODEL_ENV_VAR = "DEFAULT_ANNOTATION_MODEL_NAME"
DEFAULT_ONTOLOGY_MODEL_ENV_VAR = "DEFAULT_ONTOLOGY_MODEL_NAME"
DEFAULT_BATCH_WARNING_REGEST_THRESHOLD = 15
DEFAULT_BATCH_ESTIMATED_MINUTES_PER_REGEST = 5.0


def _is_supported_gta_model_name(model_name: str) -> bool:
    if not model_name:
        return False
    if resolve_kisski_model_override(model_name) is not None:
        return True
    if resolve_model_api is None:
        return True
    try:
        resolve_model_api(model_name)
    except Exception:
        return False
    return True


def _get_supported_model_from_env(var_name: str, fallback: str) -> str:
    configured_value = os.getenv(var_name, "").strip()
    if not configured_value:
        return fallback

    if _is_supported_gta_model_name(configured_value):
        return configured_value

    logger.warning(
        "Ignoring unsupported %s='%s'; falling back to '%s'.",
        var_name,
        configured_value,
        fallback,
    )
    return fallback


def get_default_model_name() -> str:
    return _get_supported_model_from_env(DEFAULT_MODEL_ENV_VAR, DEFAULT_MODEL_FALLBACK)


def get_default_annotation_model_name() -> str:
    return _get_supported_model_from_env(
        DEFAULT_ANNOTATION_MODEL_ENV_VAR,
        DEFAULT_ANNOTATION_MODEL_FALLBACK,
    )


def get_default_ontology_model_name() -> str:
    return _get_supported_model_from_env(
        DEFAULT_ONTOLOGY_MODEL_ENV_VAR,
        DEFAULT_ONTOLOGY_MODEL_FALLBACK,
    )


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
DEFAULT_ANNOTATION_MODEL_NAME = get_default_annotation_model_name()
DEFAULT_ONTOLOGY_MODEL_NAME = get_default_ontology_model_name()
BATCH_WARNING_REGEST_THRESHOLD = _get_positive_int_env(
    "BATCH_WARNING_REGEST_THRESHOLD",
    DEFAULT_BATCH_WARNING_REGEST_THRESHOLD,
)
BATCH_ESTIMATED_MINUTES_PER_REGEST = _get_positive_float_env(
    "BATCH_ESTIMATED_MINUTES_PER_REGEST",
    DEFAULT_BATCH_ESTIMATED_MINUTES_PER_REGEST,
)
