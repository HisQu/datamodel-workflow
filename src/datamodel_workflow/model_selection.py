"""Application selection policy; provider implementations remain in GTA."""

from typing import Annotated, Literal, Self, get_args

from pydantic import BaseModel, ConfigDict, StringConstraints, model_validator

GenerationProvider = Literal["openai", "google", "kisski", "test"]
GENERATION_PROVIDERS = frozenset(get_args(GenerationProvider)) - {"test"}


class ModelSelection(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    provider: GenerationProvider
    model: Annotated[str, StringConstraints(min_length=1)]

    @model_validator(mode="after")
    def consistent_test_mode(self) -> Self:
        if self.model != self.model.strip():
            raise ValueError("Use the exact model ID without surrounding whitespace.")
        if (self.provider == "test") != (self.model == "test"):
            raise ValueError("Test mode requires provider='test' and model='test'.")
        return self


def resolve_generation_selection(
    *, model: str, provider: str | None, default_model: str, default_provider: str,
) -> ModelSelection:
    """Only the configured default pair and explicit test mode may omit provider."""
    if provider is None:
        if model == "test":
            provider = "test"
        elif model == default_model:
            provider = default_provider
        else:
            raise ValueError("Select a provider together with the exact model ID.")
    return ModelSelection.model_validate({"provider": provider, "model": model})
