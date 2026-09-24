from __future__ import annotations

import os
from typing import TYPE_CHECKING

from .application_settings import ApplicationSettings, load_application_settings
from .model_selection import GENERATION_PROVIDERS

__all__ = ["ApplicationSettings", "load_application_settings"]

DEFAULT_MODEL_FALLBACK = "openai-gpt-oss-120b"
DEFAULT_ANNOTATION_MODEL_FALLBACK = "qwen3.6-27b"
DEFAULT_ONTOLOGY_MODEL_FALLBACK = "qwen3.6-27b"
DEFAULT_MODEL_ENV_VAR = "DEFAULT_MODEL_NAME"
DEFAULT_ANNOTATION_MODEL_ENV_VAR = "DEFAULT_ANNOTATION_MODEL_NAME"
DEFAULT_ONTOLOGY_MODEL_ENV_VAR = "DEFAULT_ONTOLOGY_MODEL_NAME"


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


if TYPE_CHECKING:
    DEFAULT_MODEL_NAME: str
    DEFAULT_ANNOTATION_MODEL_NAME: str
    DEFAULT_ONTOLOGY_MODEL_NAME: str


_legacy_values: dict[str, str] | None = None


def __getattr__(name: str) -> str:
    """Keep legacy import-time defaults behind explicit compatibility access.

    Existing `from settings import DEFAULT_MODEL_NAME` imports retain a fixed
    value. Importing the new composition API alone never starts GTA or HAIU.
    """
    global _legacy_values
    supported = {
        "DEFAULT_MODEL_NAME",
        "DEFAULT_ANNOTATION_MODEL_NAME",
        "DEFAULT_ONTOLOGY_MODEL_NAME",
    }
    if name not in supported:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    if _legacy_values is None:
        _legacy_values = {
            "DEFAULT_MODEL_NAME": get_default_model_name(),
            "DEFAULT_ANNOTATION_MODEL_NAME": get_default_annotation_model_name(),
            "DEFAULT_ONTOLOGY_MODEL_NAME": get_default_ontology_model_name(),
        }
    return _legacy_values[name]
