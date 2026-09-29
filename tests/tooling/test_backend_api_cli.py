from __future__ import annotations

import pytest
from unittest.mock import patch

from src.datamodel_workflow import api
with patch("src.datamodel_workflow.env.load_runtime_env"):
    from src.datamodel_workflow import cli
from src.datamodel_workflow.services import ontology_preview


@pytest.mark.asyncio
async def test_api_preview_ontology_builds_typed_request(monkeypatch):
    captured = {}

    async def _fake_preview_ontology_prompt(*, request, user_id):
        captured["request"] = request
        captured["user_id"] = user_id
        return {"success": True, "estimated_prompt_tokens": 42}

    monkeypatch.setattr(
        ontology_preview,
        "preview_ontology_prompt",
        _fake_preview_ontology_prompt,
    )

    result = await api.preview_ontology(
        regest_id="10300011",
        branch="feature_foo",
        ontology_version="1.2.3",
        user_input="Generate",
        min_example_version="1.0.0",
        model_name="gpt5-mini",
        provider="openai",
        context_mode="rag",
        user_id="user-1",
        include_annotations=False,
    )

    assert result == {"success": True, "estimated_prompt_tokens": 42}
    assert captured["user_id"] == "user-1"
    assert captured["request"].branch == "feature_foo"
    assert captured["request"].ontology_version == "1.2.3"
    assert captured["request"].include_annotations is False
    assert captured["request"].provider == "openai"
    assert captured["request"].model_name == "gpt5-mini"


def test_cli_preview_dispatches_to_api(monkeypatch, capsys):
    async def _fake_preview_ontology(**kwargs):
        assert kwargs["branch"] == "feature_foo"
        assert kwargs["ontology_version"] == "1.2.3"
        assert kwargs["user_input"] == "Generate"
        assert kwargs["include_annotations"] is False
        assert kwargs["provider"] == "google"
        assert kwargs["model_name"] == "gpt5-mini"
        return {"success": True, "estimated_prompt_tokens": 42}

    monkeypatch.setattr(cli.api, "preview_ontology", _fake_preview_ontology)

    exit_code = cli.main(
        [
            "ontology",
            "preview",
            "--regest-id",
            "10300011",
            "--branch",
            "feature_foo",
            "--ontology-version",
            "1.2.3",
            "--message",
            "Generate",
            "--model",
            "gpt5-mini",
            "--provider",
            "google",
            "--context-mode",
            "rag",
            "--no-annotations",
        ]
    )

    assert exit_code == 0
    assert '"estimated_prompt_tokens": 42' in capsys.readouterr().out


def test_cli_diagnostics_dispatches_to_api(monkeypatch, capsys):
    async def _fake_diagnostics(**kwargs):
        assert kwargs == {"branch": "feature_foo", "ontology_version": "1.2.3"}
        return {"success": True, "diagnostics": {"sync_skipped": True}}

    monkeypatch.setattr(
        cli.api,
        "ontology_workspace_diagnostics",
        _fake_diagnostics,
    )

    exit_code = cli.main(
        [
            "ontology",
            "diagnostics",
            "--branch",
            "feature_foo",
            "--ontology-version",
            "1.2.3",
        ]
    )

    assert exit_code == 0
    assert '"sync_skipped": true' in capsys.readouterr().out


def test_cli_progress_still_uses_owner_scoped_session_reader(monkeypatch, capsys):
    from src.datamodel_workflow import progress_sessions

    async def progress(*, session_id: str, owner_user_id: str):
        assert (session_id, owner_user_id) == ("e2e-session", "alice")
        return {"step": "complete", "percent": 1.0, "result": {"success": True}}

    monkeypatch.setattr(progress_sessions, "get_progress", progress)

    exit_code = cli.main([
        "ontology", "progress", "--session-id", "e2e-session", "--user-id", "alice",
    ])

    assert exit_code == 0
    assert '"step": "complete"' in capsys.readouterr().out


def test_cli_models_dispatches_to_api(monkeypatch, capsys):
    async def _fake_model_catalog(**kwargs):
        assert kwargs == {"use_case": "ontology", "prefer_live_capabilities": False}
        return {"use_case": "ontology", "models": []}

    monkeypatch.setattr(cli.api, "model_catalog", _fake_model_catalog)

    exit_code = cli.main(["models", "--use-case", "ontology"])

    assert exit_code == 0
    assert '"use_case": "ontology"' in capsys.readouterr().out
