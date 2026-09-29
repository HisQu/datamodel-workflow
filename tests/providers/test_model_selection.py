"""The thread completion boundary freezes exact provider and model identities."""

import pytest
from pydantic import ValidationError

from src.datamodel_workflow.generation.context import CompletionSelection


@pytest.mark.parametrize("provider", ["google", "openai", "kisski", "anthropic"])
def test_provider_pair_survives_prepared_selection_serialization(provider: str) -> None:
    selected = CompletionSelection(provider=provider, model="same-id")
    restored = CompletionSelection.model_validate_json(selected.model_dump_json())
    assert (restored.provider, restored.model) == (provider, "same-id")


def test_thread_test_selection_uses_no_personal_connection() -> None:
    selected = CompletionSelection(provider="test", model="test")
    assert selected.connection_id == "installation"
    with pytest.raises(ValidationError, match="test mode does not use a personal connection"):
        CompletionSelection(provider="test", model="test", connection_id="private-key")


@pytest.mark.parametrize(("provider", "model"), [
    ("test", "gpt-5-mini"), ("openai", "test"), ("unknown", "x"),
    ("openai", " bad "),
])
def test_unsupported_or_conflicting_modes_fail_explicitly(provider: str, model: str) -> None:
    with pytest.raises(ValidationError):
        CompletionSelection.model_validate({"provider": provider, "model": model})


@pytest.mark.parametrize(("provider", "model"), [
    ("openai", "o4-mini"), ("openai", "future-model"),
    ("google", "models/gemini-future"), ("kisski", "qwen3-omni-30b-a3b-instruct"),
])
def test_thread_selection_preserves_provider_and_raw_id(provider: str, model: str) -> None:
    selected = CompletionSelection.model_validate({"provider": provider, "model": model})
    assert (selected.provider, selected.model) == (provider, model)
