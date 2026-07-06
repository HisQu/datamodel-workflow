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
            {"openai": set(), "google": set(), "kisski": set()},
            {"openai": False, "google": False, "kisski": False},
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
async def test_model_catalog_includes_dmw_kisski_overrides(monkeypatch):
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

    catalog = await model_catalog.build_model_catalog(use_case="ontology")
    qwen_entry = next(
        item for item in catalog["models"] if item["input_name"] == "qwen3.6-27b"
    )

    assert qwen_entry["display_name"] == "Qwen 3.6 27B"
    assert qwen_entry["provider"] == "kisski"
    assert qwen_entry["provider_model_id"] == "qwen3.6-27b"
    assert qwen_entry["capability_source"] == "dmw_static"
    assert qwen_entry["is_available"] is True
