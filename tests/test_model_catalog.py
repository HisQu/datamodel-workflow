import pytest

from src.datamodel_workflow import model_catalog
from src.datamodel_workflow.settings import (
    DEFAULT_ANNOTATION_MODEL_NAME,
    DEFAULT_ONTOLOGY_MODEL_NAME,
)


@pytest.mark.asyncio
async def test_model_catalog_uses_workflow_specific_defaults(monkeypatch):
    async def fake_load_available_models():
        return (
            {"openai": set(), "google": set(), "kisski": {"qwen3.6-27b"}},
            {"openai": False, "google": False, "kisski": True},
        )

    monkeypatch.setattr(
        model_catalog,
        "_load_available_models",
        fake_load_available_models,
    )

    annotation_catalog = await model_catalog.build_model_catalog(use_case="ner")
    ontology_catalog = await model_catalog.build_model_catalog(use_case="ontology")

    assert annotation_catalog["default_model"] == DEFAULT_ANNOTATION_MODEL_NAME
    assert ontology_catalog["default_model"] == DEFAULT_ONTOLOGY_MODEL_NAME


@pytest.mark.asyncio
async def test_ontology_model_catalog_includes_test_mode(monkeypatch):
    async def fake_load_available_models():
        return (
            {"openai": set(), "google": set(), "kisski": set()},
            {"openai": False, "google": False, "kisski": False},
        )

    monkeypatch.setattr(
        model_catalog,
        "_load_available_models",
        fake_load_available_models,
    )

    ontology_catalog = await model_catalog.build_model_catalog(use_case="ontology")
    test_entry = next(
        item
        for item in ontology_catalog["models"]
        if item["input_name"] == model_catalog.ONTOLOGY_TEST_MODEL_NAME
    )

    assert test_entry["display_name"] == "Test mode (dummy ontology)"
    assert test_entry["provider"] == "test"
    assert test_entry["capability_source"] == "synthetic"
    assert test_entry["is_available"] is True


@pytest.mark.asyncio
async def test_model_catalog_uses_gta_kisski_models(monkeypatch):
    async def fake_load_available_models():
        return (
            {"openai": set(), "google": set(), "kisski": {"deepseek-v4-flash"}},
            {"openai": False, "google": False, "kisski": True},
        )

    monkeypatch.setattr(
        model_catalog,
        "_load_available_models",
        fake_load_available_models,
    )
    monkeypatch.setenv("KISSKI_MAX_TOKENS", "20000")

    catalog = await model_catalog.build_model_catalog(use_case="ontology")
    model_entry = next(
        item for item in catalog["models"] if item["input_name"] == "deepseek-v4-flash"
    )

    assert model_entry["display_name"] == "deepseek-v4-flash"
    assert model_entry["provider"] == "kisski"
    assert model_entry["provider_model_id"] == "deepseek-v4-flash"
    assert model_entry["capability_source"] == "static"
    assert model_entry["generation_params"]["max_tokens"] == 20_000
    assert model_entry["is_available"] is True


@pytest.mark.asyncio
async def test_model_catalog_excludes_models_not_reported_by_provider(monkeypatch):
    async def fake_load_available_models():
        return (
            {"openai": set(), "google": set(), "kisski": {"deepseek-v4-flash"}},
            {"openai": False, "google": False, "kisski": True},
        )

    monkeypatch.setattr(
        model_catalog, "_load_available_models", fake_load_available_models
    )

    catalog = await model_catalog.build_model_catalog(use_case="ner")

    assert {item["input_name"] for item in catalog["models"]} == {"deepseek-v4-flash"}
    assert catalog["default_model"] == "deepseek-v4-flash"


def test_local_model_entry_uses_gta_generation_parameters(monkeypatch):
    monkeypatch.setenv("KISSKI_MAX_TOKENS", "12345")
    monkeypatch.setenv("KISSKI_TEMPERATURE", "0.25")

    entry = model_catalog._build_local_model_entry("qwen/qwen3.6-27b")

    assert entry["generation_params"]["max_tokens"] == 12_345
    assert entry["generation_params"]["temperature"] == 0.25
    assert entry["generation_params"]["extra_body"] == {
        "min_p": 0.0,
        "top_k": 20,
    }
