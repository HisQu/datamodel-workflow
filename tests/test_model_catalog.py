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
            {
                "openai": set(),
                "google": set(),
                "kisski": {"qwen3.6-27b"},
                "codex-cli": {"codex-harness"},
            },
            {"openai": False, "google": False, "kisski": True, "codex-cli": True},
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
            {
                "openai": set(),
                "google": set(),
                "kisski": set(),
                "codex-cli": set(),
            },
            {"openai": False, "google": False, "kisski": False, "codex-cli": False},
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
            {
                "openai": set(),
                "google": set(),
                "kisski": {"deepseek-v4-flash"},
                "codex-cli": {"codex-harness"},
            },
            {"openai": False, "google": False, "kisski": True, "codex-cli": False},
        )

    monkeypatch.setattr(
        model_catalog,
        "_load_available_models",
        fake_load_available_models,
    )

    catalog = await model_catalog.build_model_catalog(use_case="ontology")
    model_entry = next(
        item for item in catalog["models"] if item["input_name"] == "deepseek-v4-flash"
    )

    assert model_entry["display_name"] == "deepseek-v4-flash"
    assert model_entry["provider"] == "kisski"
    assert model_entry["provider_model_id"] == "deepseek-v4-flash"
    assert model_entry["capability_source"] == "static"
    assert model_entry["is_available"] is True


@pytest.mark.asyncio
async def test_model_catalog_excludes_models_not_reported_by_provider(monkeypatch):
    async def fake_load_available_models():
        return (
            {
                "openai": set(),
                "google": set(),
                "kisski": {"deepseek-v4-flash"},
                "codex-cli": {"codex-harness"},
            },
            {"openai": False, "google": False, "kisski": True, "codex-cli": False},
        )

    monkeypatch.setattr(model_catalog, "_load_available_models", fake_load_available_models)

    catalog = await model_catalog.build_model_catalog(use_case="ner")

    assert {item["input_name"] for item in catalog["models"]} == {"deepseek-v4-flash"}
    assert catalog["default_model"] == "deepseek-v4-flash"


@pytest.mark.asyncio
async def test_model_catalog_includes_codex_harness(monkeypatch):
    async def fake_load_available_models():
        return (
            {
                "openai": set(),
                "google": set(),
                "kisski": set(),
                "codex-cli": {"codex-harness"},
            },
            {"openai": False, "google": False, "kisski": False, "codex-cli": True},
        )

    monkeypatch.setattr(model_catalog, "_load_available_models", fake_load_available_models)

    catalog = await model_catalog.build_model_catalog()

    model_entry = next(
        item for item in catalog["models"] if item["input_name"] == "codex-harness"
    )
    assert model_entry["provider"] == "codex-cli"
    assert model_entry["provider_model_id"] == "codex-harness"
    assert model_entry["is_available"] is True


@pytest.mark.asyncio
async def test_codex_catalog_provider_uses_codex_cli_interface(monkeypatch):
    requested_providers = []

    async def fake_list_available_models(*, provider):
        requested_providers.append(provider)
        return {"codex-cli": ["codex-harness"]}

    monkeypatch.setenv("GTA_CODEX_COMMAND", "npx tsx src/adapters/cli.ts")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.delenv("KISSKI_API_KEY", raising=False)
    monkeypatch.setattr(
        model_catalog, "list_available_models", fake_list_available_models
    )

    available_sets, provider_has_key = await model_catalog._load_available_models()

    assert requested_providers == ["codex-cli"]
    assert available_sets["codex-cli"] == {"codex-harness"}
    assert provider_has_key["codex-cli"] is True

@pytest.mark.asyncio
async def test_codex_harness_is_available():
    catalog = await model_catalog.build_model_catalog()
    # models = []
    # for item in catalog["models"]:
    #     models += [item['input_name']]

    # print(models)

    codex_entry = next(
        item for item in catalog["models"] if item["input_name"] == "codex-harness"
    )
    assert codex_entry["is_available"] is True
