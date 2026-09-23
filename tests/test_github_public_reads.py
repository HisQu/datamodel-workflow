"""Explicit read access never authorizes a GitHub mutation."""

import base64
from pathlib import Path
from unittest.mock import Mock

import pytest
import requests
from urllib3.response import HTTPResponse

from src.datamodel_workflow import github_io


@pytest.fixture
def unconfigured_auth(monkeypatch):
    auth = github_io.GitHubAppAuth(
        app_id=None,
        installation_id=None,
        private_key=None,
        private_key_path=None,
    )
    monkeypatch.setattr(github_io, "_github_auth", auth)
    return auth


def test_public_reads_are_disabled_by_default(unconfigured_auth):
    # The offline test environment contains no application configuration.
    assert github_io.GITHUB_PUBLIC_READS is False
    assert github_io.GITHUB_READ_TOKEN == ""
    with pytest.raises(RuntimeError, match="INSTALLATION_ID is not configured"):
        github_io._get_file_from_branch("Ontology-Development", "ontology.ttl")


@pytest.mark.parametrize(
    "read",
    [
        lambda: github_io._get_file_sha("repo", "ontology.ttl"),
        lambda: github_io._get_github_tags("repo"),
        lambda: github_io._get_file_from_branch("repo", "ontology.ttl"),
        lambda: github_io._get_file_from_tag("repo", "ontology.ttl", "main_v1.0.0"),
        lambda: github_io._get_file_commit_sha("repo", "ontology.ttl", "main"),
        lambda: github_io.get_head_commit_sha("repo"),
    ],
    ids=["file-sha", "tags", "branch-file", "tag-file", "file-commit", "head"],
)
@pytest.mark.parametrize("access", ["public", "token"])
def test_explicit_read_access_does_not_request_app_credentials(
    monkeypatch, unconfigured_auth, read, access
):
    monkeypatch.setattr(github_io, "GITHUB_PUBLIC_READS", access == "public")
    monkeypatch.setattr(github_io, "GITHUB_READ_TOKEN", "test-read-token" if access == "token" else "")
    authenticate = Mock(side_effect=AssertionError("Read requested App credentials"))
    monkeypatch.setattr(unconfigured_auth, "headers", authenticate)

    def fetch(url, **kwargs):
        expected_headers = {"Accept": "application/vnd.github+json"}
        if access == "token":
            expected_headers["Authorization"] = "Bearer test-read-token"
        assert kwargs["headers"] == expected_headers
        assert kwargs["timeout"] == (5, 30)
        payload = {
            "sha": "blob-sha",
            "content": base64.b64encode(b"ontology content").decode("ascii"),
            "object": {"sha": "head-sha"},
        }
        if url.endswith("/tags"):
            payload = [{"name": "main_v1.0.0", "commit": {"sha": "tag-sha"}}]
        elif url.endswith("/commits"):
            payload = [{"sha": "commit-sha"}]
        response = Mock(status_code=200)
        response.json.return_value = payload
        return response

    fetch_mock = Mock(side_effect=fetch)
    monkeypatch.setattr(github_io.session, "get", fetch_mock)
    assert read() is not None
    fetch_mock.assert_called_once()
    authenticate.assert_not_called()


def test_configured_authentication_takes_precedence_over_read_options(monkeypatch):
    monkeypatch.setattr(github_io, "GITHUB_PUBLIC_READS", True)
    monkeypatch.setattr(github_io, "GITHUB_READ_TOKEN", "test-read-token")
    headers = {"Authorization": "Bearer test-token", "Accept": "application/vnd.github+json"}
    auth = Mock()
    auth.is_configured.return_value = True
    auth.headers.return_value = headers
    monkeypatch.setattr(github_io, "_github_auth", auth)

    assert github_io._get_github_read_headers() == headers
    auth.headers.assert_called_once()


def test_configured_authentication_failure_does_not_fall_back_to_read_options(monkeypatch):
    monkeypatch.setattr(github_io, "GITHUB_PUBLIC_READS", True)
    monkeypatch.setattr(github_io, "GITHUB_READ_TOKEN", "test-read-token")
    auth = Mock()
    auth.is_configured.return_value = True
    auth.headers.side_effect = RuntimeError("Configured authentication failed")
    monkeypatch.setattr(github_io, "_github_auth", auth)

    with pytest.raises(RuntimeError, match="Configured authentication failed"):
        github_io._get_github_read_headers()


def test_read_token_takes_precedence_over_public_access(monkeypatch, unconfigured_auth):
    monkeypatch.setattr(github_io, "GITHUB_PUBLIC_READS", True)
    monkeypatch.setattr(github_io, "GITHUB_READ_TOKEN", "test-read-token")

    assert github_io._get_github_read_headers() == {
        "Authorization": "Bearer test-read-token",
        "Accept": "application/vnd.github+json",
    }


@pytest.mark.parametrize(
    "write",
    [
        lambda: github_io._put_github_file("repo", "ontology.ttl", "ttl", "message", branch="main"),
        lambda: github_io.create_branch_ref("repo", "draft"),
        lambda: github_io.delete_branch_ref("repo", "draft"),
        lambda: github_io.create_tag_ref("repo", "main_v1.0.0", "commit-sha"),
        lambda: github_io.delete_tag_ref("repo", "main_v1.0.0"),
    ],
    ids=["put-file", "create-branch", "delete-branch", "create-tag", "delete-tag"],
)
@pytest.mark.parametrize("read_token", ["", "test-read-token"])
def test_read_access_never_authorizes_writes_or_their_preflight_http(
    monkeypatch, unconfigured_auth, write, read_token
):
    monkeypatch.setattr(github_io, "GITHUB_PUBLIC_READS", True)
    monkeypatch.setattr(github_io, "GITHUB_READ_TOKEN", read_token)
    http = Mock(side_effect=AssertionError("Unauthenticated mutation attempted HTTP"))
    monkeypatch.setattr(github_io.session, "get", http)
    for method in ("post", "put", "delete"):
        monkeypatch.setattr(github_io.requests, method, http)

    with pytest.raises(RuntimeError, match="INSTALLATION_ID is not configured"):
        write()
    http.assert_not_called()


def test_github_response_cache_does_not_persist_read_credentials():
    """Exercise the application's real cache serializer without a network call."""
    token = "fixture-read-token-must-not-be-persisted"
    response = requests.Response()
    response.status_code = 200
    response.url = "https://api.github.com/repos/HisQu/cache-redaction-fixture/contents/test.ttl"
    response.request = requests.Request(
        "GET", response.url, headers={"Authorization": f"Bearer {token}"}
    ).prepare()
    response._content = b'{"content": "fixture response"}'
    response.raw = HTTPResponse(body=response.content, request_url=response.url, status=200)
    cache = github_io.session.cache
    cache_key = cache.create_key(response.request)
    try:
        cache.save_response(response, cache_key=cache_key)
        restored = cache.responses[cache_key]
        assert token not in str(restored.request.headers)
        assert restored.content == response.content
        assert token.encode("utf-8") not in Path(cache.responses.db_path).read_bytes()
    finally:
        cache.delete(cache_key)
