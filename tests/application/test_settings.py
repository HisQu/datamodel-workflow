from __future__ import annotations

import importlib

import src.datamodel_workflow.settings as settings_module


def test_default_model_name_accepts_future_raw_ids_without_a_static_alias_table(monkeypatch):
    monkeypatch.setenv("DEFAULT_MODEL_NAME", "future-model-id")
    reloaded = importlib.reload(settings_module)

    assert reloaded.DEFAULT_MODEL_NAME == "future-model-id"


def test_default_model_name_uses_valid_env(monkeypatch):
    monkeypatch.setenv("DEFAULT_MODEL_NAME", "gemini-2.5-pro")
    reloaded = importlib.reload(settings_module)

    assert reloaded.DEFAULT_MODEL_NAME == "gemini-2.5-pro"


def test_default_model_name_accepts_dmw_kisski_override(monkeypatch):
    monkeypatch.setenv("DEFAULT_MODEL_NAME", "qwen3.6-27b")
    reloaded = importlib.reload(settings_module)

    assert reloaded.DEFAULT_MODEL_NAME == "qwen3.6-27b"


def test_workflow_model_defaults_ignore_generic_default_env(monkeypatch):
    monkeypatch.setenv("DEFAULT_MODEL_NAME", "gemini-2.5-pro")
    monkeypatch.delenv("DEFAULT_ANNOTATION_MODEL_NAME", raising=False)
    monkeypatch.delenv("DEFAULT_ONTOLOGY_MODEL_NAME", raising=False)
    reloaded = importlib.reload(settings_module)

    assert reloaded.DEFAULT_ANNOTATION_MODEL_NAME == "qwen3.6-27b"
    assert reloaded.DEFAULT_ONTOLOGY_MODEL_NAME == "qwen3.6-27b"


def test_workflow_model_defaults_use_specific_env(monkeypatch):
    monkeypatch.setenv("DEFAULT_ANNOTATION_MODEL_NAME", "glm-4.7")
    monkeypatch.setenv("DEFAULT_ONTOLOGY_MODEL_NAME", "qwen3.6-27b")
    reloaded = importlib.reload(settings_module)

    assert reloaded.DEFAULT_ANNOTATION_MODEL_NAME == "glm-4.7"
    assert reloaded.DEFAULT_ONTOLOGY_MODEL_NAME == "qwen3.6-27b"
