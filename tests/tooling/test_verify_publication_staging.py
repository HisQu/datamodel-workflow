"""Offline boundary checks for the opt-in WP12 staging publication harness."""

from __future__ import annotations

from datamodel_workflow.runtime.bounded_execution import run_bounded

import json
from copy import deepcopy
from unittest.mock import Mock

import pytest

from datamodel_workflow.datamodel_snapshots.models import git_blob_sha
from datamodel_workflow.publishing.core import check_candidate
from scripts import verify_publication_staging as harness


REPOSITORY = "HisQu/datamodel-workflow"
BRANCH = "staging-wp12"
HEAD = "a" * 40


class ReadOnlyGit:
    def __init__(self, head: str = HEAD, tag: str | None = None) -> None:
        self.current = head
        self.existing_tag = tag

    def head(self, repository: str, branch: str) -> str:
        assert (repository, branch) == (REPOSITORY, BRANCH)
        return self.current

    def tag(self, repository: str, tag: str) -> str | None:
        assert repository == REPOSITORY
        return self.existing_tag


def test_synthetic_candidate_passes_authoritative_checker_and_preflight_is_read_only(
    monkeypatch,
):
    candidate = harness.staging_candidate(REPOSITORY, BRANCH, HEAD)
    assert not check_candidate(candidate, bounded_executor=run_bounded).report.blocking
    read = []

    def source(repo, path, *, ref_type, ref_name):
        assert (repo, ref_type, ref_name) == ("datamodel-workflow", "commit", HEAD)
        read.append(path)
        content = candidate.source_files[path]
        return content.decode("utf-8"), HEAD, git_blob_sha(content)

    monkeypatch.setattr(harness.github_io, "read_github_file_at_ref", source)
    report = harness.preflight(candidate, "staging-wp12_v0.0.1", ReadOnlyGit())
    assert report["checks"] == "passed"
    assert read == sorted(candidate.source_files)


def test_preflight_rejects_wrong_head_seed_and_occupied_tag(monkeypatch):
    candidate = harness.staging_candidate(REPOSITORY, BRANCH, HEAD)
    before = deepcopy(candidate)
    source = Mock(side_effect=AssertionError("must reject before reading source"))
    monkeypatch.setattr(harness.github_io, "read_github_file_at_ref", source)
    with pytest.raises(ValueError):
        harness.preflight(candidate, "staging-wp12_v0.0.1", ReadOnlyGit("b" * 40))
    with pytest.raises(ValueError):
        harness.preflight(candidate, "staging-wp12_v0.0.1", ReadOnlyGit(tag="b" * 40))
    source.assert_not_called()
    assert candidate == before
    bad_source = Mock(return_value=("wrong", HEAD, "b" * 40))
    monkeypatch.setattr(harness.github_io, "read_github_file_at_ref", bad_source)
    with pytest.raises(ValueError):
        harness.preflight(candidate, "staging-wp12_v0.0.1", ReadOnlyGit())
    bad_source.assert_called_once()
    assert candidate == before


def test_explicit_recovery_commit_allows_advanced_ref_and_tag(monkeypatch):
    candidate = harness.staging_candidate(REPOSITORY, BRANCH, HEAD)
    commit = "c" * 40
    monkeypatch.setattr(
        harness.github_io,
        "read_github_file_at_ref",
        lambda repo, path, **kwargs: (
            candidate.source_files[path].decode("utf-8"),
            HEAD,
            git_blob_sha(candidate.source_files[path]),
        ),
    )
    report = harness.preflight(
        candidate,
        "staging-wp12_v0.0.1",
        ReadOnlyGit(commit, commit),
        recovery_commit=commit,
    )
    assert report["recovery_commit"] == commit


def test_seed_is_explicit_local_output_and_target_guards(tmp_path):
    destination = tmp_path / "synthetic"
    paths = harness.write_seed(destination)
    candidate = harness.staging_candidate(REPOSITORY, BRANCH, HEAD)
    assert paths == sorted(candidate.source_files)
    assert {
        path: (destination / path).read_bytes() for path in paths
    } == candidate.source_files
    with pytest.raises(ValueError):
        harness.write_seed(destination)
    assert {
        path: (destination / path).read_bytes() for path in paths
    } == candidate.source_files
    assert (
        sorted(
            path.relative_to(destination).as_posix()
            for path in destination.rglob("*")
            if path.is_file()
        )
        == paths
    )
    assert harness.validate_target(REPOSITORY, BRANCH, HEAD) == BRANCH
    with pytest.raises(ValueError):
        harness.validate_target(REPOSITORY, "main", HEAD)
    with pytest.raises(ValueError):
        harness.validate_target(REPOSITORY, BRANCH, "short")


def test_cli_preflight_does_not_open_mongo_or_publish(monkeypatch, capsys):
    candidate = harness.staging_candidate(REPOSITORY, BRANCH, HEAD)
    monkeypatch.setattr(harness, "GitHubPublisher", lambda repository: ReadOnlyGit())
    monkeypatch.setattr(
        harness.github_io,
        "read_github_file_at_ref",
        lambda repo, path, **kwargs: (
            candidate.source_files[path].decode("utf-8"),
            HEAD,
            git_blob_sha(candidate.source_files[path]),
        ),
    )
    monkeypatch.setattr(
        harness,
        "AsyncMongoClient",
        lambda *args, **kwargs: pytest.fail("preflight opened Mongo"),
    )
    monkeypatch.setattr(
        harness, "publish", lambda *args, **kwargs: pytest.fail("preflight published")
    )
    assert (
        harness.main(
            [
                "--repository",
                REPOSITORY,
                "--branch",
                BRANCH,
                "--expected-head",
                HEAD,
                "--version",
                "0.0.1",
                "--operation-id",
                "wp12-staging-1",
            ]
        )
        == 0
    )
    assert json.loads(capsys.readouterr().out)["mode"] == "preflight"
