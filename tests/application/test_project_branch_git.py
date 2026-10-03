"""GitHub branch adapter contract; no network or source activation."""

import requests
import pytest

from datamodel_workflow.core.errors import InvalidRequest, StateConflict
from datamodel_workflow.runtime import github as github_io
from datamodel_workflow.runtime.github_publisher import GitHubPublisher


def http_failure(status):
    response = requests.Response()
    response.status_code = status
    return requests.HTTPError(response=response)


def test_github_branch_read_and_exact_create_reuse_installed_ports(monkeypatch):
    adapter = GitHubPublisher("HisQu/test")
    calls = []

    def request(repository, method, path, *, json=None):
        calls.append((repository, method, path, json))
        if method == "GET":
            return {"object": {"sha": "a" * 40}}
        return {}

    monkeypatch.setattr(github_io, "git_request", request)
    monkeypatch.setattr(
        github_io, "invalidate_snapshot_refs", lambda *_args, **_kwargs: None
    )
    assert adapter.branch_head("HisQu/test", "main") == "a" * 40
    adapter.create_branch("HisQu/test", "review", "a" * 40)
    assert calls == [
        ("test", "GET", "/ref/heads/main", None),
        ("test", "POST", "refs", {"ref": "refs/heads/review", "sha": "a" * 40}),
    ]
    with pytest.raises(InvalidRequest):
        adapter.create_branch("HisQu/foreign", "review", "a" * 40)
    assert len(calls) == 2


@pytest.mark.parametrize("status", [404, 403])
def test_branch_head_only_treats_not_found_as_absent(monkeypatch, status):
    adapter = GitHubPublisher("HisQu/test")

    def rejected(*_args, **_kwargs):
        raise http_failure(status)

    monkeypatch.setattr(github_io, "git_request", rejected)
    if status == 404:
        assert adapter.branch_head("HisQu/test", "main") is None
    else:
        with pytest.raises(requests.HTTPError):
            adapter.branch_head("HisQu/test", "main")


def test_branch_creation_conflict_keeps_existing_reference(monkeypatch):
    adapter = GitHubPublisher("HisQu/test")

    def conflict(*_args, **_kwargs):
        raise http_failure(422)

    monkeypatch.setattr(github_io, "create_branch_at_commit", conflict)
    with pytest.raises(StateConflict) as error:
        adapter.create_branch("HisQu/test", "review", "a" * 40)
    assert error.value.code == "project.branch.create_conflict"
