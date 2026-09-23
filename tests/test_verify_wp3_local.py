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


def test_stale_draft_reset_filter_requires_own_empty_placeholder():
    raw = {"id": verify_wp3_local.TEST_REGEST_ID,
           "wp3_local_provenance": {"source_regest_id": verify_wp3_local.SOURCE_REGEST_ID}}
    draft = {
        "_id": "draft-id", "regest_id": verify_wp3_local.TEST_REGEST_ID,
        "version": verify_wp3_local.TEST_VERSION,
        "type": verify_wp3_local.GENERATION_PLACEHOLDER_TYPE,
        "value": verify_wp3_local.GENERATION_PLACEHOLDER_VALUE,
        "header_entities": [], "subentry_entities": [],
    }
    assert verify_wp3_local.stale_test_draft_filter(raw, draft)["_id"] == "draft-id"
    assert verify_wp3_local.stale_test_draft_filter(raw, {**draft, "header_entities": [{"value": "a"}]}) is None
    assert verify_wp3_local.stale_test_draft_filter(raw, {**draft, "type": None}) is None
    assert verify_wp3_local.stale_test_draft_filter(raw, {**draft, "version": "1.0.0"}) is None
    assert verify_wp3_local.stale_test_draft_filter({**raw, "wp3_local_provenance": {}}, draft) is None


def test_test_generation_accepts_reviewable_draft_and_confirms_edit(monkeypatch):
    raw = {"id": verify_wp3_local.TEST_REGEST_ID,
           "wp3_local_provenance": {"source_regest_id": verify_wp3_local.SOURCE_REGEST_ID}}
    prior = {"type": verify_wp3_local.GENERATION_PLACEHOLDER_TYPE,
             "header_entities": [{"type": "Person", "value": "Albrecht"}]}
    database = {
        "RG_raw": Mock(find_one=Mock(return_value=raw)),
        "annotations__main": Mock(find_one=Mock(return_value=prior)),
    }
    client = Mock()
    monkeypatch.setattr(verify_wp3_local, "local_database", lambda: (client, database))
    review = iter([
        {"success": True, "data": {"generation_placeholder": True, "has_entities": True,
                                   "header_entities": [{"type": "Person", "value": "Albrecht"}],
                                   "subentry_entities": []}},
        {"success": True, "data": {"generation_placeholder": False, "has_entities": True,
                                   "header_entities": [{"type": "Ort", "value": "Albrecht"}],
                                   "subentry_entities": []}},
    ])
    calls = []

    def fake_request(_session, method, path, **kwargs):
        calls.append((method, path, kwargs))
        return {"success": True} if path == "/api/ner/accept" else next(review)

    monkeypatch.setattr(verify_wp3_local, "request", fake_request)
    verify_wp3_local.verify_test_generation(Mock())
    accepted = [kwargs["json"] for _, path, kwargs in calls if path == "/api/ner/accept"]
    assert accepted[0]["header_entities"] == [{"type": "Ort", "value": "Albrecht"}]
    database["annotations__main"].delete_one.assert_not_called()
