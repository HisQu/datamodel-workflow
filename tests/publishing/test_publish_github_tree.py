"""New owned sources cannot overwrite files outside the pinned release closure."""

from __future__ import annotations

from dataclasses import replace

import pytest

from datamodel_workflow.core.errors import InvalidRequest

from datamodel_workflow.runtime.github_publisher import GitHubPublisher
from datamodel_workflow.runtime import github as github_io
from tests.support.publication import real_release_bundle


def test_new_owned_source_collision_fails_before_git_write(monkeypatch) -> None:
    baseline, _ = real_release_bundle()
    candidate = replace(
        baseline,
        source_files={**baseline.source_files, "new-shapes.ttl": b"new shape"},
        validation=replace(
            baseline.validation,
            candidate_owned_paths=(
                *baseline.validation.candidate_owned_paths,
                "new-shapes.ttl",
            ),
        ),
    )
    requests: list[tuple[str, str]] = []

    def request(_repo, method: str, path: str, **_kwargs):
        path = "/" + path.lstrip("/")
        requests.append((method, path))
        if path.startswith("/commits/"):
            return {"tree": {"sha": "b" * 40}}
        if path.startswith("/trees/"):
            return {
                "tree": [{"path": "new-shapes.ttl", "type": "blob"}],
                "truncated": False,
            }
        pytest.fail("Git write began before the new path was checked")

    monkeypatch.setattr(github_io, "git_request", request)
    with pytest.raises(InvalidRequest) as failure:
        GitHubPublisher("HisQu/test").commit(
            candidate, {"new-shapes.ttl": b"new shape"}, "2026-01-01T00:00:00Z"
        )
    assert failure.value.code == "publication.source.already_exists"
    assert [method for method, _ in requests] == ["GET", "GET"]


def test_existing_tracked_source_does_not_require_new_path_scan(monkeypatch) -> None:
    candidate, _ = real_release_bundle()
    requests: list[tuple[str, str]] = []

    def request(_repo, method: str, path: str, **_kwargs):
        path = "/" + path.lstrip("/")
        requests.append((method, path))
        if path.startswith("/commits/") and method == "GET":
            return {"tree": {"sha": "b" * 40}}
        if path == "/blobs":
            return {"sha": "c" * 40}
        if path == "/trees":
            return {"sha": "d" * 40}
        if path == "/commits":
            return {"sha": "e" * 40}
        pytest.fail(f"unexpected Git request: {method} {path}")

    monkeypatch.setattr(github_io, "git_request", request)
    result = GitHubPublisher("HisQu/test").commit(
        candidate,
        {"own.ttl": candidate.source_files["own.ttl"]},
        "2026-01-01T00:00:00Z",
    )
    assert result == "e" * 40
    assert not any(path.startswith("/trees/") for _, path in requests)


@pytest.mark.parametrize(
    "operation", ["head", "commit", "advance", "tag", "create_tag"]
)
def test_bound_publisher_rejects_other_repository_before_io(
    monkeypatch, operation
) -> None:
    def unexpected(*args, **kwargs):
        pytest.fail("Mismatched repository reached the Git transport")

    monkeypatch.setattr(github_io, "git_request", unexpected)
    publisher = GitHubPublisher("HisQu/test")
    candidate, _ = real_release_bundle()
    actions = {
        "head": lambda: publisher.head("HisQu/other", "main"),
        "commit": lambda: publisher.commit(
            replace(candidate, repository="HisQu/other"),
            {"own.ttl": b"content"},
            "2026-01-01T00:00:00Z",
        ),
        "advance": lambda: publisher.advance("HisQu/other", "main", "commit"),
        "tag": lambda: publisher.tag("HisQu/other", "v1"),
        "create_tag": lambda: publisher.create_tag("HisQu/other", "v1", "commit"),
    }
    with pytest.raises(InvalidRequest, match="repository differs") as failure:
        actions[operation]()
    assert failure.value.code == "publication.repository.adapter_mismatch"
