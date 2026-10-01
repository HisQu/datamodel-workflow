"""The thread completion boundary freezes exact provider and model identities."""

import pytest
from pydantic import ValidationError

from datamodel_workflow.generation.context import CompletionSelection


@pytest.mark.parametrize("provider", ["google", "openai", "kisski", "anthropic"])
def test_provider_pair_survives_prepared_selection_serialization(provider: str) -> None:
    selected = CompletionSelection(provider=provider, model="same-id")
    restored = CompletionSelection.model_validate_json(selected.model_dump_json())
    assert (restored.provider, restored.model) == (provider, "same-id")


def test_thread_test_selection_uses_no_personal_connection() -> None:
    selected = CompletionSelection(provider="test", model="test")
    assert selected.connection_id == "installation"
    with pytest.raises(ValidationError) as rejected:
        CompletionSelection(provider="test", model="test", connection_id="private-key")
    assert [(error["type"], error["loc"]) for error in rejected.value.errors()] == [
        ("value_error", ())
    ]
    assert selected.connection_id == "installation"


@pytest.mark.parametrize(
    ("provider", "model"),
    [
        ("test", "gpt-5-mini"),
        ("openai", "test"),
        ("unknown", "x"),
        ("openai", " bad "),
    ],
)
def test_unsupported_or_conflicting_modes_fail_explicitly(
    provider: str, model: str
) -> None:
    with pytest.raises(ValidationError):
        CompletionSelection.model_validate({"provider": provider, "model": model})


@pytest.mark.parametrize(
    ("provider", "model"),
    [
        ("openai", "o4-mini"),
        ("openai", "future-model"),
        ("google", "models/gemini-future"),
        ("kisski", "qwen3-omni-30b-a3b-instruct"),
    ],
)
def test_thread_selection_preserves_provider_and_raw_id(
    provider: str, model: str
) -> None:
    selected = CompletionSelection.model_validate(
        {"provider": provider, "model": model}
    )
    assert (selected.provider, selected.model) == (provider, model)


def test_configured_mock_mode_preserves_existing_saved_selection_wire() -> None:
    selected = CompletionSelection(provider="test", model="test")
    before = selected.model_dump(mode="json")
    assert before["connection_mode"] == "api"
    assert "completion_mode" not in before
    assert selected.completion_mode == "mock"
    restored = CompletionSelection.model_validate(before)
    assert restored.completion_mode == "mock"
    assert restored.model_dump(mode="json") == before


def test_api_model_temperature_support_is_not_inferred_from_provider() -> None:
    from gta.completion import connection_capabilities

    selected = CompletionSelection(provider="openai", model="future-model")
    assert selected.completion_mode == "api"
    assert (
        connection_capabilities(
            selected.provider, selected.completion_mode
        ).supports_temperature
        is None
    )
