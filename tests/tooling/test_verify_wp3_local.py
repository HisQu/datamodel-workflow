"""WP3 acceptance helper stays on the disposable local instance."""

from __future__ import annotations

import json
from unittest.mock import Mock

import pytest

from scripts import verify_wp3_local


def test_local_database_rejects_a_changed_target_before_connecting(monkeypatch):
    connect = Mock(side_effect=AssertionError("must not connect"))
    monkeypatch.setattr(verify_wp3_local, "MongoClient", connect)
    monkeypatch.setattr(verify_wp3_local, "LOCAL_MONGO_URI", "mongodb://other:27017")
    with pytest.raises(RuntimeError, match="fixed WP2 localhost"):
        verify_wp3_local.local_database()
    connect.assert_not_called()


def test_credentials_refuse_a_different_local_account(monkeypatch, tmp_path):
    path = tmp_path / "login.json"
    path.write_text(json.dumps({
        "username": "wp2-reader", "email": "wp2-reader@example.com", "password": "pw",
    }), encoding="utf-8")
    monkeypatch.setattr(verify_wp3_local, "LOGIN", path)
    with pytest.raises(RuntimeError, match="unexpected account"):
        verify_wp3_local.credentials()


def test_catalogue_requires_explicit_unique_provider_model_pairs(monkeypatch):
    responses = iter([{
        "models": [{"provider": "test", "provider_model_id": "test", "input_name": "test"}],
        "default_provider": "test",
    }] * 2)
    monkeypatch.setattr(verify_wp3_local, "request", lambda *a, **k: next(responses))
    verify_wp3_local.verify_catalogue(Mock())
    duplicate = {"provider": "test", "provider_model_id": "test", "input_name": "test"}
    monkeypatch.setattr(verify_wp3_local, "request", lambda *a, **k: {
        "models": [duplicate, duplicate], "default_provider": "test",
    })
    with pytest.raises(RuntimeError, match="duplicate provider/model"):
        verify_wp3_local.verify_catalogue(Mock())


def test_stage_catalogue_requires_a_model_stage(monkeypatch):
    monkeypatch.setattr(verify_wp3_local, "request", lambda *a, **k: {
        "items": [{"type": "annotation"}, {"type": "model"}],
    })
    verify_wp3_local.verify_stage_catalogue(Mock())
    monkeypatch.setattr(verify_wp3_local, "request", lambda *a, **k: {
        "items": [{"type": "annotation"}],
    })
    with pytest.raises(RuntimeError, match="no model stage"):
        verify_wp3_local.verify_stage_catalogue(Mock())


def test_frontend_route_probe_requests_browser_html_and_requires_root_element():
    session = Mock()
    session.get.return_value = Mock(status_code=200, text='<div id="root"></div>')
    verify_wp3_local.verify_frontend_routes(session)
    assert session.get.call_count == 3
    for call in session.get.call_args_list:
        assert call.kwargs["headers"] == {"Accept": "text/html"}
        assert call.kwargs["allow_redirects"] is False

    session.get.return_value = Mock(status_code=404, text="not found")
    with pytest.raises(RuntimeError, match="frontend route /login"):
        verify_wp3_local.verify_frontend_routes(session)
