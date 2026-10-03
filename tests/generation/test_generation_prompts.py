"""Recipe sources are pinned Git bytes with bounded, explicit substitutions."""

from __future__ import annotations

from importlib import resources

import pytest

from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest
from datamodel_workflow.datamodel.snapshots.models import PinnedSource, git_blob_sha
from datamodel_workflow.generation.prompts import (
    PromptSource,
    personal_prompt_path,
    placeholders,
)
from datamodel_workflow.pipeline.recipes import load_recipe
from datamodel_workflow.runtime.prompt_repository import (
    read_pinned_prompt,
    write_personal_branch,
)

RECIPE = (
    resources.files("datamodel_workflow.generation")
    .joinpath("prompt_sets/annotation_recipe.yaml")
    .read_text(encoding="utf-8")
)


def source() -> PromptSource:
    return PromptSource(
        repository="HisQu/Prompts",
        commit_sha="a" * 40,
        path=personal_prompt_path("one", "annotation"),
        scope="personal",
        owner_id="one",
    )


def test_placeholder_parser_preserves_repeated_safe_values():
    assert placeholders("{intent} and {examples:2} then {intent}") == (
        ("intent", None),
        ("examples", 2),
        ("intent", None),
    )
    with pytest.raises(ValueError):
        placeholders("{__import__('os').system('x')}")


def test_pinned_git_prompt_uses_exact_commit_and_verified_bytes(monkeypatch):
    requested = []

    class Reader:
        def read_pinned_file(self, repository, commit_sha, path):
            requested.append((repository, commit_sha, path))
            return PinnedSource(
                repository=repository,
                commit_sha=commit_sha,
                path=path,
                content=RECIPE.encode(),
            )

    monkeypatch.setattr(
        "datamodel_workflow.runtime.snapshots.get_snapshot_source", lambda: Reader()
    )
    assert load_recipe(read_pinned_prompt(source()), source()).id == "annotation"
    assert requested == [
        ("HisQu/Prompts", "a" * 40, "prompts/personal/one/annotation.yaml")
    ]


def test_personal_git_write_returns_exact_new_commit_and_blob(monkeypatch):
    content = RECIPE
    calls = []

    def put(*args, **kwargs):
        calls.append((args, kwargs))
        return {
            "commit": {"sha": "e" * 40},
            "content": {"sha": git_blob_sha(content.encode("utf-8"))},
        }

    monkeypatch.setattr("datamodel_workflow.runtime.github.put_github_file", put)
    receipt = write_personal_branch(
        "HisQu/Prompts",
        "prompt-edits",
        personal_prompt_path("alice", "rg_annotation_v1"),
        content,
        "b" * 40,
    )
    assert receipt.commit_sha == "e" * 40
    assert receipt.blob_sha == git_blob_sha(content.encode("utf-8"))
    assert calls[0][1] == {"branch": "prompt-edits", "sha": "b" * 40}

    unverified = {"commit": {"sha": "e" * 40}, "content": {"sha": "f" * 40}}

    def put_unverified(*args, **kwargs):
        calls.append((args, kwargs))
        return unverified

    monkeypatch.setattr(
        "datamodel_workflow.runtime.github.put_github_file", put_unverified
    )
    with pytest.raises(IntegrityViolation) as failure:
        write_personal_branch(
            "HisQu/Prompts",
            "prompt-edits",
            personal_prompt_path("alice", "rg_annotation_v1"),
            content,
            None,
        )
    assert failure.value.code == "integrity_violation"
    assert len(calls) == 2
    assert calls[-1][0][2] == content
    assert calls[-1][1] == {"branch": "prompt-edits", "sha": None}
    assert unverified["content"]["sha"] != git_blob_sha(content.encode("utf-8"))


@pytest.mark.parametrize(
    "path",
    [
        "prompts/default.yaml",
        "prompts/personal/alice/../default.yaml",
        "prompts/personal/alice/default.yaml/extra",
    ],
)
def test_personal_writer_rejects_default_and_alias_paths_before_git(monkeypatch, path):
    def forbidden_write(*args, **kwargs):
        pytest.fail("Rejected personal path must never reach the Git writer")

    monkeypatch.setattr(
        "datamodel_workflow.runtime.github.put_github_file", forbidden_write
    )
    with pytest.raises(InvalidRequest):
        write_personal_branch("HisQu/Prompts", "main", path, RECIPE, "b" * 40)


def test_shared_github_writer_uses_bounded_timeout_and_blob_cas(monkeypatch):
    from datamodel_workflow.runtime import github as github_io

    calls = []

    class Response:
        def raise_for_status(self):
            pass

        def json(self):
            return {"commit": {"sha": "e" * 40}}

    def put(url, **kwargs):
        calls.append((url, kwargs))
        return Response()

    monkeypatch.setattr(github_io, "get_github_write_headers", lambda: {})
    monkeypatch.setattr(github_io.requests, "put", put)
    monkeypatch.setattr(
        github_io, "invalidate_snapshot_refs", lambda *args, **kwargs: None
    )
    result = github_io.put_github_file(
        "Prompts",
        "prompts/a.yaml",
        "text",
        "update",
        branch="prompt-edits",
        sha="b" * 40,
    )
    assert result["commit"]["sha"] == "e" * 40
    assert calls[0][1]["timeout"] == (5, 30)
    assert calls[0][1]["json"]["sha"] == "b" * 40
    assert calls[0][1]["json"]["branch"] == "prompt-edits"
