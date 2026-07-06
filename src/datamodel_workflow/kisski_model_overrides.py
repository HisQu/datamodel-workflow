from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True, slots=True)
class KisskiModelOverride:
    input_name: str
    provider_model_id: str
    display_name: str
    context_window_tokens: Optional[int] = None
    max_output_tokens: Optional[int] = None
    supports_tools: Optional[bool] = None


_KISSKI_MODEL_OVERRIDES: tuple[KisskiModelOverride, ...] = (
    KisskiModelOverride(
        input_name="claude-sonnet-5",
        provider_model_id="anthropic-claude-sonnet-5",
        display_name="Anthropic Claude Sonnet 5 (External)",
        context_window_tokens=200_000,
    ),
    KisskiModelOverride(
        input_name="qwen3.6-27b",
        provider_model_id="qwen3.6-27b",
        display_name="Qwen 3.6 27B",
    ),
    KisskiModelOverride(
        input_name="qwen3-coder-next",
        provider_model_id="qwen3-coder-next",
        display_name="Qwen 3 Coder Next",
    ),
    KisskiModelOverride(
        input_name="mistral-medium-3.5-128b",
        provider_model_id="mistral-medium-3.5-128b",
        display_name="Mistral Medium 3.5 128B",
    ),
    KisskiModelOverride(
        input_name="deepseek-v4-flash",
        provider_model_id="deepseek-v4-flash",
        display_name="DeepSeek V4 Flash",
    ),
)

_ALIASES: dict[str, KisskiModelOverride] = {}
for _override in _KISSKI_MODEL_OVERRIDES:
    _ALIASES[_override.input_name] = _override
    _ALIASES[_override.provider_model_id] = _override
    _ALIASES[_override.display_name.lower()] = _override


def list_kisski_model_overrides() -> tuple[KisskiModelOverride, ...]:
    return _KISSKI_MODEL_OVERRIDES


def resolve_kisski_model_override(
    model_name: str,
) -> KisskiModelOverride | None:
    normalized = (model_name or "").strip()
    if not normalized:
        return None
    return _ALIASES.get(normalized) or _ALIASES.get(normalized.lower())
