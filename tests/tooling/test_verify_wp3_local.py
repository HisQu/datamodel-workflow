"""WP3 acceptance helper stays on the disposable local instance."""

from __future__ import annotations

import json
from copy import deepcopy
from unittest.mock import Mock

import pytest

from scripts import verify_wp3_local


def test_local_database_rejects_a_changed_target_before_connecting(monkeypatch):
    connect = Mock(side_effect=AssertionError("must not connect"))
    monkeypatch.setattr(verify_wp3_local, "MongoClient", connect)
    monkeypatch.setattr(verify_wp3_local, "LOCAL_MONGO_URI", "mongodb://other:27017")
    with pytest.raises(RuntimeError):
        verify_wp3_local.local_database()
    connect.assert_not_called()


def test_credentials_refuse_a_different_local_account(monkeypatch, tmp_path):
    path = tmp_path / "login.json"
    valid = {
        "username": "wp3-reviewer",
        "email": "wp3-reviewer@example.com",
        "password": "pw",
    }
    path.write_text(json.dumps(valid), encoding="utf-8")
    monkeypatch.setattr(verify_wp3_local, "LOGIN", path)
    valid_bytes = path.read_bytes()
    assert verify_wp3_local.credentials() == valid
    assert path.read_bytes() == valid_bytes
    path.write_text(
        json.dumps(
            {
                "username": "wp2-reader",
                "email": "wp2-reader@example.com",
                "password": "pw",
            }
        ),
        encoding="utf-8",
    )
    before = path.read_bytes()
    with pytest.raises(RuntimeError):
        verify_wp3_local.credentials()
    assert path.read_bytes() == before


def test_catalogue_requires_explicit_unique_provider_model_pairs(monkeypatch):
    responses = iter(
        [
            {
                "models": [
                    {
                        "provider": "test",
                        "provider_model_id": "test",
                        "input_name": "test",
                    }
                ],
                "default_provider": "test",
            }
        ]
        * 2
    )
    monkeypatch.setattr(verify_wp3_local, "request", lambda *a, **k: next(responses))
    verify_wp3_local.verify_catalogue(Mock())
    duplicate = {"provider": "test", "provider_model_id": "test", "input_name": "test"}
    payload = {
        "models": [duplicate, duplicate],
        "default_provider": "test",
    }
    before = deepcopy(payload)
    request = Mock(return_value=payload)
    monkeypatch.setattr(verify_wp3_local, "request", request)
    with pytest.raises(RuntimeError):
        verify_wp3_local.verify_catalogue(Mock())
    request.assert_called_once()
    assert payload == before


def test_stage_catalogue_requires_a_model_stage(monkeypatch):
    monkeypatch.setattr(
        verify_wp3_local,
        "request",
        lambda *a, **k: {
            "items": [{"type": "annotation"}, {"type": "model"}],
        },
    )
    verify_wp3_local.verify_stage_catalogue(Mock())
    payload = {
        "items": [{"type": "annotation"}],
    }
    before = deepcopy(payload)
    request = Mock(return_value=payload)
    monkeypatch.setattr(verify_wp3_local, "request", request)
    with pytest.raises(RuntimeError):
        verify_wp3_local.verify_stage_catalogue(Mock())
    request.assert_called_once()
    assert payload == before


def test_frontend_route_probe_requests_browser_html_and_requires_root_element():
    session = Mock()
    session.get.return_value = Mock(status_code=200, text='<div id="root"></div>')
    verify_wp3_local.verify_frontend_routes(session)
    assert session.get.call_count == 3
    for call in session.get.call_args_list:
        assert call.kwargs["headers"] == {"Accept": "text/html"}
        assert call.kwargs["allow_redirects"] is False

    session.get.return_value = Mock(status_code=404, text="not found")
    session.get.reset_mock()
    with pytest.raises(RuntimeError):
        verify_wp3_local.verify_frontend_routes(session)
    session.get.assert_called_once()
    assert session.get.call_args.args[0].endswith("/login")
