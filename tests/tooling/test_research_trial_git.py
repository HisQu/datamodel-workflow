"""The developer prompt adapter uses real Git commits and immutable cache bytes."""

from __future__ import annotations

import subprocess
import importlib.util
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest
import requests
from fastapi import APIRouter, FastAPI

from scripts.research_trial import git as research_trial_git
from datamodel_workflow.datamodel_snapshots.models import git_blob_sha
from datamodel_workflow.datamodel_snapshots.models import SourceRequest


class Cache:
    def __init__(self):
        self.sources = {}

    def put_source(self, source):
        self.sources[(source.commit_sha, source.path)] = source

    def ensure_ref(self, *_):
        return {"generation": 0}

    def put_ref(self, *_, **__):
        return True


def test_local_git_prompt_save_read_list_and_stale_blob(tmp_path: Path, monkeypatch):
    cache = Cache()
    monkeypatch.setattr(research_trial_git, "snapshot_cache", lambda _database: cache)
    initial = b"schema_version: 1\nid: default\n"
    commit = research_trial_git.seed_repository(
        tmp_path / "repository",
        object(),
        {
            "modelling.yaml": initial,
        },
    )
    git = research_trial_git.LocalPromptGit(tmp_path / "repository", cache)
    assert (
        subprocess.check_output(
            [
                "git",
                "rev-parse",
                "HEAD",
            ],
            cwd=git.path,
        )
        .decode()
        .strip()
        == commit
    )
    assert cache.sources[(commit, "modelling.yaml")].content == initial
    assert (
        git.read(
            research_trial_git.REPOSITORY,
            "main",
            "prompts/personal/alice/my_recipe.yaml",
        ).content
        is None
    )

    path = "prompts/personal/alice/my_recipe.yaml"
    content = "schema_version: 1\nid: my_recipe\n"
    first = git.write(research_trial_git.REPOSITORY, "main", path, content, None)
    assert first.blob_sha == git_blob_sha(content.encode())
    assert first.commit_sha != commit
    assert git.read(
        research_trial_git.REPOSITORY, "main", path
    ) == research_trial_git.BranchPrompt(
        first.commit_sha,
        content,
        first.blob_sha,
    )
    assert (
        git.list(research_trial_git.REPOSITORY, "main", "alice").items[0][0]
        == "my_recipe"
    )
    assert git.list(research_trial_git.REPOSITORY, "main", "bob").items == ()
    assert cache.sources[(first.commit_sha, path)].content == content.encode()

    with pytest.raises(requests.HTTPError) as error:
        git.write(
            research_trial_git.REPOSITORY, "main", path, content + "# stale\n", None
        )
    assert error.value.response.status_code == 409
    assert git._head() == first.commit_sha

    updated = content + "# changed\n"
    second = git.write(
        research_trial_git.REPOSITORY, "main", path, updated, first.blob_sha
    )
    assert second.commit_sha != first.commit_sha
    assert cache.sources[(first.commit_sha, path)].content == content.encode()
    assert cache.sources[(second.commit_sha, path)].content == updated.encode()
    restarted = research_trial_git.seed_repository(
        tmp_path / "repository",
        object(),
        {
            "modelling.yaml": initial,
        },
    )
    assert restarted == second.commit_sha
    assert git.read(research_trial_git.REPOSITORY, "main", path).content == updated


def test_trial_app_keeps_auth_and_mounts_one_prompt_router(monkeypatch):
    application = FastAPI()
    auth = APIRouter(prefix="/auth")
    prompt = APIRouter(prefix="/api/prompt-sets")
    auth.add_api_route("/ping", lambda: {"ok": True}, methods=["GET"])
    prompt.add_api_route("/default", lambda: {"old": True}, methods=["GET"])
    application.include_router(auth)
    application.include_router(prompt)
    source = SourceRequest(
        research_trial_git.REPOSITORY, "commit", "a" * 40, "annotation.yaml"
    )
    modelling = SourceRequest(
        research_trial_git.REPOSITORY, "commit", "a" * 40, "modelling.yaml"
    )
    fake_app = ModuleType("datamodel_workflow.app")
    fake_app.app = application
    fake_app.application_settings = SimpleNamespace(
        workflow=SimpleNamespace(
            prompt_write_branch="main",
            prompt_source=source,
            modelling=SimpleNamespace(prompt_source=modelling, corpus_search=None),
        )
    )
    monkeypatch.setitem(sys.modules, "datamodel_workflow.app", fake_app)
    from datamodel_workflow.runtime import snapshots

    monkeypatch.setattr(
        snapshots, "get_snapshot_source", lambda: SimpleNamespace(cache=Cache())
    )
    repository = (
        Path(__file__).resolve().parents[2] / ".local" / "research-trial" / "repository"
    )
    monkeypatch.setenv("RESEARCH_TRIAL_GIT_REPO", str(repository))
    monkeypatch.setenv("MONGO_DB", "dmw_research_trial")
    module_path = (
        Path(__file__).resolve().parents[2] / "scripts" / "research_trial" / "app.py"
    )
    spec = importlib.util.spec_from_file_location(
        "scripts.research_trial._app_wiring_test", module_path
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert "/auth/ping" in application.openapi()["paths"]
    assert (
        sum(
            getattr(getattr(route, "original_router", None), "prefix", "")
            == "/api/prompt-sets"
            for route in application.router.routes
        )
        == 1
    )
    paths = application.openapi()["paths"]
    assert {
        "/api/prompt-sets/default",
        "/api/prompt-sets/personal",
        "/api/prompt-sets/personal/{set_id}",
    } <= paths.keys()
    operation_ids = [
        operation["operationId"]
        for path, methods in paths.items()
        if path.startswith("/api/prompt-sets")
        for operation in methods.values()
        if isinstance(operation, dict) and "operationId" in operation
    ]
    assert len(operation_ids) == len(set(operation_ids))
