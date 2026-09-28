"""Developer research trial stays local and scripted replies fail closed."""

from __future__ import annotations

import json
from http.client import HTTPConnection
from threading import Thread

import pytest

from scripts.research_trial import __main__ as research_trial
from scripts.research_trial import provider as research_trial_provider
from src.datamodel_workflow.content_hash import utf8_sha256
from src.datamodel_workflow.runtime.inputs import source_document
from src.datamodel_workflow.text_references import document_reference


def test_trial_environments_are_isolated_and_frontend_has_no_secret(monkeypatch, tmp_path):
    monkeypatch.setattr(research_trial, "RUNTIME", tmp_path)
    for directory in ("config", "cache", "tmp"):
        (tmp_path / directory).mkdir()
    monkeypatch.setenv("OPENAI_API_KEY", "ambient-key")
    backend = research_trial._environment()
    frontend = research_trial._frontend_environment()
    assert backend["MONGO_DB"] == "dmw_research_trial"
    assert backend["KISSKI_BASE_URL"] == "http://127.0.0.1:8023/v1"
    assert backend["APPDATA"] == frontend["APPDATA"] == str(tmp_path / "config")
    assert backend["XDG_CACHE_HOME"] == frontend["XDG_CACHE_HOME"] == str(tmp_path / "cache")
    assert backend["TEMP"] == frontend["TEMP"] == str(tmp_path / "tmp")
    assert "OPENAI_API_KEY" not in backend
    assert "OPENAI_API_KEY" not in frontend
    assert "MONGO_URI" not in frontend and "DMW_CONNECTION_KEYRING" not in frontend


@pytest.mark.integration
def test_provider_rejects_unexpected_prompt_and_persists_cursor(tmp_path):
    key = "fixture-key-with-enough-characters"
    cursor = tmp_path / "cursor.txt"
    server = research_trial_provider.FixtureServer(("127.0.0.1", 0), key, cursor)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    def call(content: str):
        connection = HTTPConnection("127.0.0.1", server.server_port, timeout=2)
        body = json.dumps({
            "model": research_trial_provider.MODEL,
            "messages": [{"role": "user", "content": content}],
        })
        connection.request("POST", "/v1/chat/completions", body=body, headers={
            "Authorization": "Bearer " + key, "Content-Type": "application/json",
        })
        response = connection.getresponse()
        result = response.status, json.loads(response.read())
        connection.close()
        return result

    sources = []
    for document_id, text in (("99993101", "Alice petitioned."),
                              ("99993102", "Bob petitioned.")):
        document = document_reference(
            project_id="rg", corpus_id="rg", document_id=document_id,
            revision=utf8_sha256(text), text=text,
        )
        sources.append(source_document(document, (text,)).model_dump(mode="json"))
    block = "Exact selected source revisions and segment offsets:\n" + json.dumps(sources)
    try:
        assert call("unrelated prompt")[0] == 409
        assert server.step == 0 and not cursor.exists()
        initial = call("Research intent: Alice petitioned.\n" + block)
        assert initial[0] == 200
        assert json.loads(initial[1]["choices"][0]["message"]["content"])["questions"]
        assert cursor.read_text(encoding="utf-8") == "1"
        assert call("Research intent: Alice petitioned.\n" + block)[0] == 409
        model = call("Proposed interpretation and questions:\n" + block)
        assert model[0] == 200
        reply = json.loads(model[1]["choices"][0]["message"]["content"])
        assert reply["evidence"][0]["source_id"] == sources[0]["source_id"]
        assert server.step == 2
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
    resumed = research_trial_provider.FixtureServer(("127.0.0.1", 0), key, cursor)
    try:
        assert resumed.step == 2
    finally:
        resumed.server_close()


def test_replies_reset_only_when_stopped(monkeypatch, tmp_path):
    monkeypatch.setattr(research_trial, "RUNTIME", tmp_path)
    monkeypatch.setattr(research_trial, "_state", lambda: {"worker": {"pid": 1}})
    cursor = tmp_path / "provider-cursor.txt"
    cursor.write_text("6", encoding="utf-8")
    try:
        research_trial.reset_replies()
    except RuntimeError:
        pass
    else:
        raise AssertionError("live trial reset unexpectedly succeeded")
    assert cursor.read_text(encoding="utf-8") == "6"
    monkeypatch.setattr(research_trial, "_state", lambda: {})
    research_trial.reset_replies()
    assert cursor.read_text(encoding="utf-8") == "0"
