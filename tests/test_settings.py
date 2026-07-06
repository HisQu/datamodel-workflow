from __future__ import annotations

import importlib

import src.datamodel_workflow.settings as settings_module


def test_default_model_name_falls_back_for_invalid_env(monkeypatch):
    monkeypatch.setenv("DEFAULT_MODEL_NAME", "this-model-does-not-exist")
    reloaded = importlib.reload(settings_module)

    assert reloaded.DEFAULT_MODEL_NAME == "gpt-oss-120b"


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

    assert reloaded.DEFAULT_ANNOTATION_MODEL_NAME == "gpt-oss-120b"
    assert reloaded.DEFAULT_ONTOLOGY_MODEL_NAME == "gpt-oss-120b"


def test_workflow_model_defaults_use_specific_env(monkeypatch):
    monkeypatch.setenv("DEFAULT_ANNOTATION_MODEL_NAME", "glm-4.7")
    monkeypatch.setenv(
        "DEFAULT_ONTOLOGY_MODEL_NAME", "mistral-large-3-675b-instruct-2512"
    )
    reloaded = importlib.reload(settings_module)

    assert reloaded.DEFAULT_ANNOTATION_MODEL_NAME == "glm-4.7"
    assert reloaded.DEFAULT_ONTOLOGY_MODEL_NAME == "mistral-large-3-675b-instruct-2512"


def test_batch_warning_threshold_uses_default_for_invalid_env(monkeypatch):
    monkeypatch.setenv("BATCH_WARNING_REGEST_THRESHOLD", "0")
    reloaded = importlib.reload(settings_module)

    assert reloaded.BATCH_WARNING_REGEST_THRESHOLD == 15


def test_batch_estimated_minutes_uses_env(monkeypatch):
    monkeypatch.setenv("BATCH_ESTIMATED_MINUTES_PER_REGEST", "7.5")
    reloaded = importlib.reload(settings_module)

    assert reloaded.BATCH_ESTIMATED_MINUTES_PER_REGEST == 7.5
