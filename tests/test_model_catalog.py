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
