import pytest
from pydantic import ValidationError

from src.datamodel_workflow.api_models import NERRequest, OntologyPromptPreviewRequest
from src.datamodel_workflow.model_selection import ModelSelection


def test_provider_is_required_for_arbitrary_model_before_generation():
    with pytest.raises(ValidationError, match="Select a provider"):
        NERRequest(model="same-id", guideline_version="1.0.0", regest_ids=["1"])


@pytest.mark.parametrize("provider", ["google", "openai", "kisski"])
def test_provider_pair_survives_request_serialization(provider):
    request = OntologyPromptPreviewRequest(
        regest_id="1", ontology_version="1.0.0", user_input="Compare places",
        model_name="same-id", provider=provider,
    )
    restored = OntologyPromptPreviewRequest.model_validate_json(request.model_dump_json())
    assert (restored.provider, restored.model_name) == (provider, "same-id")


def test_existing_test_mode_requires_no_provider_credentials():
    request = NERRequest(model="test", guideline_version="1.0.0", regest_ids=["1"])
    assert request.provider == "test"


@pytest.mark.parametrize("provider,model", [
    ("test", "gpt-5-mini"), ("openai", "test"), ("unknown", "x"),
    ("anthropic", "claude"), ("openai", " bad "),
])
def test_unsupported_or_conflicting_modes_fail_explicitly(provider, model):
    with pytest.raises(ValidationError):
        ModelSelection(provider=provider, model=model)


@pytest.mark.parametrize("model", ["text-embedding-3-large", "sora-2", "o4-mini-deep-research"])
def test_stale_specialist_selection_is_rejected_before_generation(model):
    with pytest.raises(ValidationError, match="Select a text-generation model"):
        NERRequest(
            model=model, provider="openai", guideline_version="1.0.0", regest_ids=["1"],
        )


@pytest.mark.parametrize("provider,model", [
    ("openai", "o4-mini"), ("openai", "future-model"),
    ("google", "models/gemini-future"), ("kisski", "qwen3-omni-30b-a3b-instruct"),
])
def test_text_candidates_preserve_provider_and_raw_id(provider, model):
    selected = NERRequest(
        provider=provider, model=model, guideline_version="1.0.0", regest_ids=["1"],
    )
    assert (selected.provider, selected.model) == (provider, model)
