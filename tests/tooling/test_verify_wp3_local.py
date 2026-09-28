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


def test_setup_preserves_existing_owned_raw_copy_even_if_text_was_edited(monkeypatch, tmp_path):
    account = {"username": "wp3-reviewer", "email": "wp3-reviewer@example.com", "password": "pw"}
    login = tmp_path / "login.json"
    login.write_text(json.dumps(account), encoding="utf-8")
    monkeypatch.setattr(verify_wp3_local, "RUNTIME", tmp_path)
    monkeypatch.setattr(verify_wp3_local, "LOGIN", login)
    existing = {
        "id": verify_wp3_local.TEST_REGEST_ID, "header": "Deliberately edited copy",
        "wp3_local_provenance": {"source_regest_id": verify_wp3_local.SOURCE_REGEST_ID},
    }
    raw = Mock(find_one=Mock(return_value=existing))
    users = Mock(find_one=Mock(return_value={
        "_id": "reviewer", "email_lc": account["email"], "permission_level": 1,
    }))
    database = {"users": users, "RG_raw": raw}
    client = Mock()
    monkeypatch.setattr(verify_wp3_local, "local_database", lambda: (client, database))
    monkeypatch.setattr(verify_wp3_local, "request", lambda *a, **k: {"access_token": "local"})
    session = Mock()
    session.post.return_value.status_code = 409
    verify_wp3_local.setup(session)
    raw.update_one.assert_not_called()
    raw.insert_one.assert_not_called()
    users.update_one.assert_not_called()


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
