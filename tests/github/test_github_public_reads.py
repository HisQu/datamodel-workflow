"""Explicit read access never authorizes a GitHub mutation."""

from unittest.mock import Mock

import pytest

from datamodel_workflow.runtime import github_auth
from datamodel_workflow.runtime import github as github_io
from datamodel_workflow.application_settings import load_github_settings
from datamodel_workflow.runtime.snapshots import _github_request


@pytest.fixture
def unconfigured_auth(monkeypatch):
    auth = github_auth.GitHubAppAuth(
        app_id=None,
        installation_id=None,
        private_key=None,
        private_key_path=None,
    )
    monkeypatch.setattr(github_auth, "_github_auth", auth)
    return auth


def test_public_reads_are_disabled_by_default(unconfigured_auth):
    # The offline test environment contains no application configuration.
    assert github_auth.github_settings.public_reads is False
    assert github_auth.github_settings.read_token is None
    assert not unconfigured_auth.is_configured()
    with pytest.raises(RuntimeError):
        github_io.get_github_read_headers()


@pytest.mark.parametrize(
    "read",
    [
        lambda: github_io._read_github("https://api.github.com/repos/HisQu/repo/tags"),
        lambda: _github_request(
            "https://api.github.com/repos/HisQu/repo/git/ref/heads/main", {}
        ),
    ],
    ids=["fresh-metadata", "verified-snapshot"],
)
@pytest.mark.parametrize("access", ["public", "token"])
def test_explicit_read_access_does_not_request_app_credentials(
    monkeypatch, unconfigured_auth, read, access
):
    monkeypatch.setattr(
        github_auth,
        "github_settings",
        load_github_settings(
            environ={
                "GITHUB_PUBLIC_READS": "true" if access == "public" else "false",
                "GITHUB_READ_TOKEN": "test-read-token" if access == "token" else "",
            }
        ),
    )
    authenticate = Mock(side_effect=AssertionError("Read requested App credentials"))
    monkeypatch.setattr(unconfigured_auth, "headers", authenticate)

    def fetch(url, **kwargs):
        expected_headers = {"Accept": "application/vnd.github+json"}
        if access == "token":
            expected_headers["Authorization"] = "Bearer test-read-token"
        assert kwargs["headers"] == expected_headers
        assert kwargs["timeout"] == (5, 30)
        response = Mock(status_code=200)
        return response

    fetch_mock = Mock(side_effect=fetch)
    monkeypatch.setattr(github_io.session, "get", fetch_mock)
    monkeypatch.setattr(github_io.requests, "get", fetch_mock)
    assert read() is not None
    fetch_mock.assert_called_once()
    authenticate.assert_not_called()


def test_configured_authentication_takes_precedence_over_read_options(monkeypatch):
    monkeypatch.setattr(
        github_auth,
        "github_settings",
        load_github_settings(
            environ={
                "GITHUB_PUBLIC_READS": "true",
                "GITHUB_READ_TOKEN": "test-read-token",
            }
        ),
    )
    headers = {
        "Authorization": "Bearer test-token",
        "Accept": "application/vnd.github+json",
    }
    auth = Mock()
    auth.is_configured.return_value = True
    auth.headers.return_value = headers
    monkeypatch.setattr(github_auth, "_github_auth", auth)

    assert github_io.get_github_read_headers() == headers
    auth.headers.assert_called_once()


def test_configured_authentication_failure_does_not_fall_back_to_read_options(
    monkeypatch,
):
    monkeypatch.setattr(
        github_auth,
        "github_settings",
        load_github_settings(
            environ={
                "GITHUB_PUBLIC_READS": "true",
                "GITHUB_READ_TOKEN": "test-read-token",
            }
        ),
    )
    auth = Mock()
    auth.is_configured.return_value = True
    failure = RuntimeError("Configured authentication failed")
    auth.headers.side_effect = failure
    monkeypatch.setattr(github_auth, "_github_auth", auth)

    with pytest.raises(RuntimeError) as rejected:
        github_io.get_github_read_headers()
    assert rejected.value is failure
    auth.headers.assert_called_once_with()


def test_read_token_takes_precedence_over_public_access(monkeypatch, unconfigured_auth):
    monkeypatch.setattr(
        github_auth,
        "github_settings",
        load_github_settings(
            environ={
                "GITHUB_PUBLIC_READS": "true",
                "GITHUB_READ_TOKEN": "test-read-token",
            }
        ),
    )

    assert github_io.get_github_read_headers() == {
        "Authorization": "Bearer test-read-token",
        "Accept": "application/vnd.github+json",
    }


@pytest.mark.parametrize(
    "write",
    [
        lambda: github_io.put_github_file(
            "repo", "ontology.ttl", "ttl", "message", branch="main"
        ),
        lambda: github_io.create_branch_ref("repo", "draft"),
        lambda: github_io.create_branch_at_commit("repo", "draft", "commit-sha"),
        lambda: github_io.delete_branch_ref("repo", "draft"),
        lambda: github_io.create_tag_ref("repo", "main_v1.0.0", "commit-sha"),
        lambda: github_io.delete_tag_ref("repo", "main_v1.0.0"),
    ],
    ids=[
        "put-file",
        "create-branch",
        "create-pinned-branch",
        "delete-branch",
        "create-tag",
        "delete-tag",
    ],
)
@pytest.mark.parametrize("read_token", ["", "test-read-token"])
def test_read_access_never_authorizes_writes_or_their_preflight_http(
    monkeypatch, unconfigured_auth, write, read_token
):
    monkeypatch.setattr(
        github_auth,
        "github_settings",
        load_github_settings(
            environ={
                "GITHUB_PUBLIC_READS": "true",
                "GITHUB_READ_TOKEN": read_token,
            }
        ),
    )
    http = Mock(side_effect=AssertionError("Unauthenticated mutation attempted HTTP"))
    source = Mock(
        side_effect=AssertionError(
            "Unauthenticated mutation attempted source preflight"
        )
    )
    monkeypatch.setattr(github_io, "get_snapshot_source", source)
    monkeypatch.setattr(github_io.session, "get", http)
    for method in ("get", "post", "put", "delete", "patch", "request"):
        monkeypatch.setattr(github_io.requests, method, http)

    assert not unconfigured_auth.is_configured()
    with pytest.raises(RuntimeError):
        write()
    http.assert_not_called()
    source.assert_not_called()


def test_metadata_reads_never_reuse_stale_results_or_persist_headers(monkeypatch):
    from requests import Session

    assert type(github_io.session) is Session
    monkeypatch.setattr(
        github_io,
        "get_github_read_headers",
        lambda: {"Authorization": "Bearer fixture"},
    )
    replies = [Mock(status_code=200), Mock(status_code=503)]
    fetch = Mock(side_effect=replies)
    monkeypatch.setattr(github_io.session, "get", fetch)
    url = "https://api.github.com/repos/HisQu/example/tags"
    assert github_io._read_github(url) is replies[0]
    assert github_io._read_github(url) is replies[1]
    assert fetch.call_count == 2
    assert "Authorization" not in github_io.session.headers
