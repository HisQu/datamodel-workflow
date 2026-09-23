from __future__ import annotations

import logging
import os
from typing import TYPE_CHECKING

from .application_settings import ApplicationSettings, load_application_settings
from .model_selection import GENERATION_PROVIDERS

__all__ = ["ApplicationSettings", "load_application_settings"]

logger = logging.getLogger(__name__)

DEFAULT_MODEL_FALLBACK = "openai-gpt-oss-120b"
DEFAULT_ANNOTATION_MODEL_FALLBACK = "qwen3.6-27b"
DEFAULT_ONTOLOGY_MODEL_FALLBACK = "qwen3.6-27b"
DEFAULT_MODEL_ENV_VAR = "DEFAULT_MODEL_NAME"
DEFAULT_ANNOTATION_MODEL_ENV_VAR = "DEFAULT_ANNOTATION_MODEL_NAME"
DEFAULT_ONTOLOGY_MODEL_ENV_VAR = "DEFAULT_ONTOLOGY_MODEL_NAME"
DEFAULT_BATCH_WARNING_REGEST_THRESHOLD = 15
DEFAULT_BATCH_ESTIMATED_MINUTES_PER_REGEST = 5.0


def _configured_model(var_name: str, fallback: str) -> str:
    # Availability is discovered with the selected connection, never an alias table.
    return os.getenv(var_name, "").strip() or fallback


def get_default_provider(use_case: str = "general") -> str:
    variable = {
        "general": "DEFAULT_MODEL_PROVIDER",
        "ner": "DEFAULT_ANNOTATION_PROVIDER",
        "ontology": "DEFAULT_ONTOLOGY_PROVIDER",
    }[use_case]
    provider = os.getenv(variable, "kisski").strip()
    if provider not in GENERATION_PROVIDERS:
        raise ValueError(f"{variable} must select an installed generation provider.")
    return provider


def get_default_model_name() -> str:
    return _configured_model(DEFAULT_MODEL_ENV_VAR, DEFAULT_MODEL_FALLBACK)


def get_default_annotation_model_name() -> str:
    return _configured_model(
        DEFAULT_ANNOTATION_MODEL_ENV_VAR,
        DEFAULT_ANNOTATION_MODEL_FALLBACK,
    )


def get_default_ontology_model_name() -> str:
    return _configured_model(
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


if TYPE_CHECKING:
    DEFAULT_MODEL_NAME: str
    DEFAULT_ANNOTATION_MODEL_NAME: str
    DEFAULT_ONTOLOGY_MODEL_NAME: str
    BATCH_WARNING_REGEST_THRESHOLD: int
    BATCH_ESTIMATED_MINUTES_PER_REGEST: float


_legacy_values: dict[str, str | int | float] | None = None


def __getattr__(name: str) -> str | int | float:
    """Keep legacy import-time defaults behind explicit compatibility access.

    Existing `from settings import DEFAULT_MODEL_NAME` imports retain a fixed
    value. Importing the new composition API alone never starts GTA or HAIU.
    """
    global _legacy_values
    supported = {
        "DEFAULT_MODEL_NAME",
        "DEFAULT_ANNOTATION_MODEL_NAME",
        "DEFAULT_ONTOLOGY_MODEL_NAME",
        "BATCH_WARNING_REGEST_THRESHOLD",
        "BATCH_ESTIMATED_MINUTES_PER_REGEST",
    }
    if name not in supported:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    if _legacy_values is None:
        _legacy_values = {
            "DEFAULT_MODEL_NAME": get_default_model_name(),
            "DEFAULT_ANNOTATION_MODEL_NAME": get_default_annotation_model_name(),
            "DEFAULT_ONTOLOGY_MODEL_NAME": get_default_ontology_model_name(),
            "BATCH_WARNING_REGEST_THRESHOLD": _get_positive_int_env(
                "BATCH_WARNING_REGEST_THRESHOLD", DEFAULT_BATCH_WARNING_REGEST_THRESHOLD
            ),
            "BATCH_ESTIMATED_MINUTES_PER_REGEST": _get_positive_float_env(
                "BATCH_ESTIMATED_MINUTES_PER_REGEST",
                DEFAULT_BATCH_ESTIMATED_MINUTES_PER_REGEST,
            ),
        }
    return _legacy_values[name]
