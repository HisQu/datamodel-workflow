from types import ModuleType, SimpleNamespace
import sys
from unittest.mock import AsyncMock
import asyncio
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.datamodel_workflow.auth import get_authorized_user, get_current_user
from src.datamodel_workflow.github_io import ONTOLOGY_TTL_PROCESSED, ONTOLOGY_TTL_RAW
from src.datamodel_workflow.github_errors import MovedReleaseTagError
from src.datamodel_workflow.ontology_refs import ttl_sha256
from src.datamodel_workflow.routes import ontology as ontology_routes
from src.datamodel_workflow.routes.ontology import create_ontology_router
from src.datamodel_workflow.services import ontology_identity, ontology_preview
from src.datamodel_workflow.application_settings import ApplicationSettings
from src.datamodel_workflow.projects.config import DatamodelSourceConfig, ProjectConfig


# These tests characterize DMW's HTTP/preview adapter, not OPA's implementation.
# Supply only the two upstream entry points that the tests explicitly replace.
nlp_ont_pipeline = ModuleType("opa.nlp_ont_pipeline")
nlp_ont_pipeline.preview_ontology_stage1_prompt = None
opa_ontology_context = ModuleType("opa.rag.ontology_context")
opa_ontology_context.describe_ontology_workspace = None


@pytest.fixture(autouse=True)
def isolated_opa_boundary(monkeypatch):
    monkeypatch.setitem(sys.modules, "opa.nlp_ont_pipeline", nlp_ont_pipeline)
    monkeypatch.setitem(sys.modules, "opa.rag.ontology_context", opa_ontology_context)


def _build_test_client(settings: ApplicationSettings | None = None) -> TestClient:
    app = FastAPI()
    app.include_router(create_ontology_router(schedule_progress_update=lambda *_: None, settings=settings))
    app.dependency_overrides[get_authorized_user] = lambda: {"_id": "user-1"}
    app.dependency_overrides[get_current_user] = lambda: {
        "_id": "user-1",
        "permission_level": 0,
    }
    return TestClient(app)


@pytest.mark.parametrize("params,expected_status", [
    ({"ref_type": "branch", "ref_name": "main", "project_id": "other"}, 403),
    ({"ref_type": "branch", "ref_name": " "}, 422),
    ({"ref_type": "unsupported", "ref_name": "main"}, 422),
])
def test_scoped_source_route_rejects_invalid_inputs_before_fetch(monkeypatch, params, expected_status):
    def unexpected_fetch(*args, **kwargs):
        pytest.fail("Invalid scope or selector reached the source adapter")

    monkeypatch.setattr(ontology_routes, "_get_file_from_ref", unexpected_fetch)
    response = _build_test_client().get("/api/github_ontology/files/by-ref", params=params)
    assert response.status_code == expected_status


def test_scoped_source_route_requires_authentication_before_fetch(monkeypatch):
    def unexpected_fetch(*args, **kwargs):
        pytest.fail("Anonymous request reached the source adapter")

    monkeypatch.setattr(ontology_routes, "_get_file_from_ref", unexpected_fetch)
    client = _build_test_client()
    client.app.dependency_overrides.pop(get_current_user)
    response = client.get("/api/github_ontology/files/by-ref", params={"ref_type": "branch", "ref_name": "main"})
    assert response.status_code == 401


def test_scoped_source_route_uses_only_its_injected_settings(monkeypatch):
    observed = []

    def fetch(repo_name, path, *, ref_type, ref_name):
        observed.append((repo_name, path, ref_name))
        return "TTL", "file-commit", "blob"

    monkeypatch.setattr(ontology_routes, "_get_file_from_ref", fetch)
    monkeypatch.setenv("DMW_PROJECT__DATAMODEL_SOURCE__REPOSITORY", "MustNotLeak")
    for repo in ("First", "Second"):
        settings = ApplicationSettings(project=ProjectConfig(datamodel_source=DatamodelSourceConfig(repository=repo)))
        response = _build_test_client(settings).get("/api/github_ontology/files/by-ref", params={"ref_type": "branch", "ref_name": "feature/foo"})
        assert response.status_code == 200
        assert response.json()["ontology_ref"]["repo"] == f"HisQu/{repo}"
    assert [call[0] for call in observed] == ["First", "First", "Second", "Second"]


def test_get_ontology_files_by_ref_returns_explicit_ref_payload(monkeypatch):
    def _fake_get_file_from_ref(repo_name, file_path, *, ref_type, ref_name):
        assert repo_name == ontology_routes.ONTOLOGY_REPO_NAME
        assert ref_type == ("branch" if file_path == ONTOLOGY_TTL_RAW else "commit")
        assert ref_name == ("feature/foo" if file_path == ONTOLOGY_TTL_RAW else "a" * 40)
        content = "RAW_TTL" if file_path == ONTOLOGY_TTL_RAW else "PROCESSED_TTL"
        return content, "a" * 40, f"blob-{file_path}"

    monkeypatch.setattr(
        ontology_routes, "_get_file_from_ref", _fake_get_file_from_ref
    )

    response = _build_test_client().get(
        "/api/github_ontology/files/by-ref",
        params={
            "ref_type": "branch",
            "ref_name": "feature/foo",
            "base_ref_name": "main",
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["success"] is True
    assert payload["files"]["ttl_raw"]["content"] == "RAW_TTL"
    assert payload["files"]["ttl_processed"]["content"] == "PROCESSED_TTL"
    assert payload["files"]["ttl_processed"]["blob_sha"] == (
        f"blob-{ONTOLOGY_TTL_PROCESSED}"
    )
    assert payload["files"]["ttl_processed"]["ttl_sha256"] == ttl_sha256(
        "PROCESSED_TTL"
    )
    assert payload["ontology_ref"] == {
        "repo": "HisQu/Ontology-Development",
        "ref_type": "branch",
        "ref_name": "feature/foo",
        "base_ref_name": "main",
        "commit_sha": "a" * 40,
        "file_path": ONTOLOGY_TTL_PROCESSED,
        "ttl_sha256": ttl_sha256("PROCESSED_TTL"),
        "ontology_family_id": "HisQu/Ontology-Development",
    }


def test_get_ontology_files_legacy_tag_route_uses_ref_payload(monkeypatch):
    async def _fake_resolve_branch_context(branch):
        assert branch == "feature_foo"
        return SimpleNamespace(branch_slug="feature_foo")

    def _fake_get_file_from_ref(repo_name, file_path, *, ref_type, ref_name):
        assert repo_name == ontology_routes.ONTOLOGY_REPO_NAME
        assert ref_type == ("tag" if file_path == ONTOLOGY_TTL_RAW else "commit")
        assert ref_name == ("feature_foo_v1.2.3" if file_path == ONTOLOGY_TTL_RAW else "a" * 40)
        content = "RAW_TTL" if file_path == ONTOLOGY_TTL_RAW else "PROCESSED_TTL"
        return content, "a" * 40, f"blob-{file_path}"

    monkeypatch.setattr(
        ontology_routes.branch_storage,
        "resolve_branch_context",
        _fake_resolve_branch_context,
    )
    monkeypatch.setattr(
        ontology_routes, "_get_file_from_ref", _fake_get_file_from_ref
    )
    monkeypatch.setattr(
        ontology_routes,
        "get_changelog_entry_for_tag",
        lambda repo_name, tag: f"changes for {tag}",
    )

    response = _build_test_client().get(
        "/api/github_ontology/files/v1.2.3",
        params={"branch": "feature_foo"},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["success"] is True
    assert payload["version"] == "feature_foo_v1.2.3"
    assert payload["ref_type"] == "tag"
    assert payload["ref_name"] == "feature_foo_v1.2.3"
    assert payload["base_ref_name"] == "feature_foo"
    assert payload["changelog_entry"] == "changes for feature_foo_v1.2.3"
    assert payload["files"]["ttl_processed"]["blob_sha"] == (
        f"blob-{ONTOLOGY_TTL_PROCESSED}"
    )
    assert payload["ontology_ref"]["ref_name"] == "feature_foo_v1.2.3"
    assert payload["ontology_ref"]["ttl_sha256"] == ttl_sha256("PROCESSED_TTL")


@pytest.mark.parametrize("path,params", [
    ("/api/github_ontology/files/by-ref", {"ref_type": "tag", "ref_name": "main_v1.2.3"}),
    ("/api/github_ontology/viewer/v1.2.3", {}),
    ("/api/github_ontology/files/v1.2.3", {}),
])
def test_moved_release_tag_returns_explicit_conflict(monkeypatch, path, params):
    async def branch_context(branch):
        return SimpleNamespace(branch_slug="main")

    def moved(*args, **kwargs):
        raise MovedReleaseTagError("Release tag moved; select its recorded commit.")

    monkeypatch.setattr(ontology_routes.branch_storage, "resolve_branch_context", branch_context)
    monkeypatch.setattr(ontology_routes, "_get_file_from_ref", moved)
    monkeypatch.setattr(ontology_routes, "get_changelog_entry_for_tag", lambda *args: "")
    response = _build_test_client().get(path, params=params)
    assert response.status_code == 409
    assert "recorded commit" in response.json()["detail"]


def test_legacy_tag_route_fetches_changelog_and_files_off_event_loop(monkeypatch):
    async def branch_context(branch):
        return SimpleNamespace(branch_slug="main")

    def off_loop() -> None:
        with pytest.raises(RuntimeError, match="no running event loop"):
            asyncio.get_running_loop()

    def changelog(*args):
        off_loop()
        return "release notes"

    def files(**kwargs):
        off_loop()
        return {"success": True, "files": {}}

    monkeypatch.setattr(ontology_routes.branch_storage, "resolve_branch_context", branch_context)
    monkeypatch.setattr(ontology_routes, "get_changelog_entry_for_tag", changelog)
    monkeypatch.setattr(ontology_routes, "_build_ontology_files_response", files)
    response = _build_test_client().get("/api/github_ontology/files/v1.2.3")
    assert response.status_code == 200
    assert response.json()["changelog_entry"] == "release notes"


def test_by_ref_route_fetches_files_off_event_loop(monkeypatch):
    def fetch(repo_name, file_path, *, ref_type, ref_name):
        with pytest.raises(RuntimeError, match="no running event loop"):
            asyncio.get_running_loop()
        return "TTL", "a" * 40, "b" * 40

    monkeypatch.setattr(ontology_routes, "_get_file_from_ref", fetch)
    response = _build_test_client().get(
        "/api/github_ontology/files/by-ref",
        params={"ref_type": "branch", "ref_name": "main"},
    )
    assert response.status_code == 200
    assert response.json()["files"]["ttl_raw"]["content"] == "TTL"


def test_prompt_preview_passes_scoped_ontology_ref(monkeypatch):
    async def _fake_resolve_branch_context(branch):
        assert branch == "feature_foo"
        return SimpleNamespace(
            branch_slug="feature_foo",
            github_branch="feature/foo",
        )

    preview_mock = AsyncMock(
        return_value={
            "promptTokenReport": {
                "stage1": {
                    "requested_total_tokens": 42,
                    "effective_total_tokens": 42,
                }
            },
            "contextExamplesUsed": 0,
            "referenceOntologyChars": 8,
            "estimateKind": "cached_rag",
            "ragCacheReady": True,
            "liveOntologyRetrievalUsed": True,
            "stage1PromptAssembly": {
                "system_prompt": "SYS",
                "instruction_prompt": "INSTR",
                "reference_ontology_ttl": "RAG_TTL",
                "estimate_kind": "cached_rag",
            },
        }
    )

    monkeypatch.setattr(
        ontology_routes.branch_storage,
        "resolve_branch_context",
        _fake_resolve_branch_context,
    )
    monkeypatch.setattr(
        ontology_identity,
        "_get_file_from_ref",
        lambda *args, **kwargs: ("RAG_TTL", "a" * 40, "b" * 40),
    )
    monkeypatch.setattr(
        nlp_ont_pipeline,
        "preview_ontology_stage1_prompt",
        preview_mock,
    )
    ontology_preview.PROMPT_PREVIEW_CACHE.clear()

    response = _build_test_client().post(
        "/api/ontology/prompt-preview",
        json={
            "regest_id": "10300011",
            "branch": "feature_foo",
            "ontology_version": "1.2.3",
            "user_input": "test input",
            "model_name": "gpt-5-mini",
            "provider": "openai",
            "context_mode": "rag",
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["success"] is True
    assert payload["estimated_prompt_tokens"] == 42
    assert payload["estimate_kind"] == "cached_rag"
    assert payload["rag_cache_ready"] is True
    assert payload["live_ontology_retrieval_used"] is True
    assert payload["provider"] == "openai"
    assert preview_mock.await_args.kwargs["provider"] == "openai"
    assert preview_mock.await_args.kwargs["ontology_ref"] == {
        "repo": "HisQu/Ontology-Development",
        "ref_type": "tag",
        "ref_name": "feature_foo_v1.2.3",
        "base_ref_name": "feature/foo",
        "commit_sha": "a" * 40,
        "file_path": ONTOLOGY_TTL_PROCESSED,
        "ttl_sha256": ttl_sha256("RAG_TTL"),
        "ontology_family_id": "HisQu/Ontology-Development",
    }
    assert list(ontology_preview.PROMPT_PREVIEW_CACHE.values()) == [
        {
            "system_prompt": "SYS",
            "instruction_prompt": "INSTR",
            "reference_ontology_ttl": "RAG_TTL",
            "estimate_kind": "cached_rag",
        }
    ]


def test_workspace_diagnostics_returns_branch_scoped_haiu_paths(monkeypatch):
    async def _fake_resolve_branch_context(branch):
        assert branch == "feature_foo"
        return SimpleNamespace(
            branch_slug="feature_foo",
            github_branch="feature/foo",
        )

    captured: dict[str, object] = {}

    def _fake_describe_ontology_workspace(*, ontology_ref, ontology_ttl):
        captured["ontology_ref"] = ontology_ref
        captured["ontology_ttl"] = ontology_ttl
        return SimpleNamespace(
            model_dump=lambda: {
                "resolved_parent_workdir": "workdirs/feature_foo_v1.2.3",
                "canonical_workspace": "canonical",
                "embedding_cache_db": "cache/feature_foo_v1.2.3.sqlite",
                "manifest_exists": True,
                "manifest_matches_request": True,
                "sync_skipped": True,
            }
        )

    monkeypatch.setattr(
        ontology_routes.branch_storage,
        "resolve_branch_context",
        _fake_resolve_branch_context,
    )
    monkeypatch.setattr(
        ontology_identity,
        "_get_file_from_ref",
        lambda *args, **kwargs: ("RAG_TTL", "a" * 40, "b" * 40),
    )
    monkeypatch.setattr(
        opa_ontology_context,
        "describe_ontology_workspace",
        _fake_describe_ontology_workspace,
    )

    response = _build_test_client().get(
        "/api/ontology/workspace-diagnostics",
        params={"branch": "feature_foo", "ontology_version": "1.2.3"},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["success"] is True
    assert payload["branch"] == "feature_foo"
    assert payload["ontology_version"] == "1.2.3"
    assert payload["ontology_ref"]["ref_name"] == "feature_foo_v1.2.3"
    assert payload["ontology_ref"]["ttl_sha256"] == ttl_sha256("RAG_TTL")
    assert payload["diagnostics"]["manifest_matches_request"] is True
    assert captured["ontology_ref"]["ref_name"] == "feature_foo_v1.2.3"
    assert captured["ontology_ttl"] == "RAG_TTL"


def test_generate_fails_when_ontology_identity_cannot_be_resolved(monkeypatch):
    async def _fake_resolve_branch_context(branch):
        assert branch == "feature_foo"
        return SimpleNamespace(
            branch_slug="feature_foo",
            github_branch="feature/foo",
        )

    async def _noop(*args, **kwargs):
        return None

    async def _fake_ensure_absent(*args, **kwargs):
        return None

    async def _fail_identity(*args, **kwargs):
        raise ValueError("no ontology")

    monkeypatch.setattr(
        ontology_routes.branch_storage,
        "resolve_branch_context",
        _fake_resolve_branch_context,
    )
    monkeypatch.setattr(
        ontology_routes,
        "validate_regest_and_optional_annotation",
        _noop,
    )
    monkeypatch.setattr(ontology_routes, "ensure_ontology_absent", _fake_ensure_absent)
    monkeypatch.setattr(
        ontology_identity,
        "resolve_tag_ontology_identity",
        _fail_identity,
    )

    response = _build_test_client().post(
        "/api/ontology/generate",
        json={
            "regest_id": "10300011",
            "version": "1.0.0",
            "branch": "feature_foo",
            "ontology_version": "1.2.3",
            "user_input": "Generate",
            "model_name": "gpt-5-mini",
            "provider": "openai",
            "context_mode": "rag",
        },
    )

    assert response.status_code == 502


def test_prompt_preview_keeps_sequential_branch_identities_separate(monkeypatch):
    async def _fake_resolve_branch_context(branch):
        return SimpleNamespace(
            branch_slug=branch,
            github_branch=branch.replace("_", "/"),
        )

    calls: list[tuple[str, str]] = []

    async def _fake_preview_ontology_stage1_prompt(**kwargs):
        ontology_ref = kwargs["ontology_ref"]
        calls.append((ontology_ref["ref_name"], kwargs["ontology_ttl_string"]))
        return {
            "promptTokenReport": {
                "stage1": {
                    "requested_total_tokens": len(calls),
                    "effective_total_tokens": len(calls),
                }
            },
            "stage1PromptAssembly": {
                "instruction_prompt": ontology_ref["ref_name"],
                "reference_ontology_ttl": kwargs["ontology_ttl_string"],
                "estimate_kind": "cached_rag",
            },
        }

    monkeypatch.setattr(
        ontology_routes.branch_storage,
        "resolve_branch_context",
        _fake_resolve_branch_context,
    )
    monkeypatch.setattr(
        ontology_identity,
        "_get_file_from_ref",
        lambda *args, ref_name, **kwargs: ("TTL::" + "::".join(ref_name.rsplit("_v", 1)), "a" * 40, "b" * 40),
    )
    monkeypatch.setattr(
        nlp_ont_pipeline,
        "preview_ontology_stage1_prompt",
        _fake_preview_ontology_stage1_prompt,
    )
    ontology_preview.PROMPT_PREVIEW_CACHE.clear()
    ontology_preview.PROMPT_PREVIEW_INFLIGHT.clear()
    client = _build_test_client()

    base_payload = {
        "regest_id": "10300011",
        "ontology_version": "1.2.3",
        "user_input": "test input",
        "model_name": "gpt-5-mini",
        "provider": "openai",
        "context_mode": "rag",
    }
    for branch in ("feature_a", "feature_b", "feature_a"):
        response = client.post(
            "/api/ontology/prompt-preview",
            json={**base_payload, "branch": branch},
        )
        assert response.status_code == 200
        assert response.json()["success"] is True

    assert calls == [
        ("feature_a_v1.2.3", "TTL::feature_a::1.2.3"),
        ("feature_b_v1.2.3", "TTL::feature_b::1.2.3"),
        ("feature_a_v1.2.3", "TTL::feature_a::1.2.3"),
    ]


def test_prompt_preview_handles_concurrent_branch_requests(monkeypatch):
    async def _fake_resolve_branch_context(branch):
        return SimpleNamespace(
            branch_slug=branch,
            github_branch=branch.replace("_", "/"),
        )

    calls: list[str] = []

    async def _fake_preview_ontology_stage1_prompt(**kwargs):
        await asyncio.sleep(0.01)
        ref_name = kwargs["ontology_ref"]["ref_name"]
        calls.append(ref_name)
        token_total = 101 if ref_name.startswith("feature_a") else 202
        return {
            "promptTokenReport": {
                "stage1": {
                    "requested_total_tokens": token_total,
                    "effective_total_tokens": token_total,
                }
            },
            "stage1PromptAssembly": {
                "instruction_prompt": ref_name,
                "reference_ontology_ttl": kwargs["ontology_ttl_string"],
                "estimate_kind": "cached_rag",
            },
        }

    monkeypatch.setattr(
        ontology_routes.branch_storage,
        "resolve_branch_context",
        _fake_resolve_branch_context,
    )
    monkeypatch.setattr(
        ontology_identity,
        "_get_file_from_ref",
        lambda *args, ref_name, **kwargs: ("TTL::" + "::".join(ref_name.rsplit("_v", 1)), "a" * 40, "b" * 40),
    )
    monkeypatch.setattr(
        nlp_ont_pipeline,
        "preview_ontology_stage1_prompt",
        _fake_preview_ontology_stage1_prompt,
    )
    ontology_preview.PROMPT_PREVIEW_CACHE.clear()
    ontology_preview.PROMPT_PREVIEW_INFLIGHT.clear()

    def _post(branch: str) -> dict:
        client = _build_test_client()
        response = client.post(
            "/api/ontology/prompt-preview",
            json={
                "regest_id": "10300011",
                "branch": branch,
                "ontology_version": "1.2.3",
                "user_input": "test input",
                "model_name": "gpt-5-mini",
                "provider": "openai",
                "context_mode": "rag",
            },
        )
        assert response.status_code == 200
        return response.json()

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(_post, ["feature_a", "feature_b"]))

    assert sorted(result["estimated_prompt_tokens"] for result in results) == [
        101,
        202,
    ]
    assert sorted(calls) == ["feature_a_v1.2.3", "feature_b_v1.2.3"]


def test_await_prompt_preview_assembly_uses_cached_value():
    ontology_preview.PROMPT_PREVIEW_CACHE.clear()
    ontology_preview.PROMPT_PREVIEW_INFLIGHT.clear()
    ontology_preview.store_prompt_preview_assembly(
        "cache-key",
        {
            "instruction_prompt": "INSTR",
            "reference_ontology_ttl": "RAG_TTL",
            "estimate_kind": "cached_rag",
        },
    )

    result = asyncio.run(
        ontology_preview.await_prompt_preview_assembly("cache-key")
    )

    assert result == {
        "instruction_prompt": "INSTR",
        "reference_ontology_ttl": "RAG_TTL",
        "estimate_kind": "cached_rag",
    }
    assert "cache-key" not in ontology_preview.PROMPT_PREVIEW_CACHE


def test_await_prompt_preview_assembly_uses_inflight_value():
    async def _run():
        ontology_preview.PROMPT_PREVIEW_CACHE.clear()
        ontology_preview.PROMPT_PREVIEW_INFLIGHT.clear()
        task = asyncio.create_task(
            asyncio.sleep(
                0,
                result={
                    "stage1PromptAssembly": {
                        "instruction_prompt": "INSTR",
                        "reference_ontology_ttl": "RAG_TTL",
                        "estimate_kind": "cached_rag",
                    }
                },
            )
        )
        ontology_preview.PROMPT_PREVIEW_INFLIGHT["cache-key"] = task
        return await ontology_preview.await_prompt_preview_assembly("cache-key")

    assert asyncio.run(_run()) == {
        "instruction_prompt": "INSTR",
        "reference_ontology_ttl": "RAG_TTL",
        "estimate_kind": "cached_rag",
    }


def _branch(**kwargs):
    data = {
        "branch_slug": "main",
        "branch_name": "Main",
        "github_branch": "main",
        "latest_version": "1.0.0",
    }
    data.update(kwargs)
    return SimpleNamespace(model_dump=lambda: data)


def test_get_ontology_refs_returns_branch_and_tag_refs(monkeypatch):
    async def _fake_list_branches():
        return [
            _branch(),
            _branch(
                branch_slug="feature_foo",
                branch_name="Feature Foo",
                github_branch="feature_foo",
                latest_version="0.2.0",
            ),
        ]

    def _fake_get_github_tags(repo_name, branch_slug):
        assert repo_name == ontology_routes.ONTOLOGY_REPO_NAME
        return [
            {
                "name": "v1.0.0",
                "scoped_name": f"{branch_slug}_v1.0.0",
                "commit": f"commit-{branch_slug}",
            }
        ]

    monkeypatch.setattr(
        ontology_routes.branch_storage, "list_branches", _fake_list_branches
    )
    monkeypatch.setattr(ontology_routes, "_get_github_tags", _fake_get_github_tags)

    response = _build_test_client().get("/api/github_ontology/refs")

    assert response.status_code == 200
    payload = response.json()
    assert payload["success"] is True
    assert payload["repo"] == "HisQu/Ontology-Development"
    assert payload["refs"] == [
        {
            "ref_type": "branch",
            "ref_name": "main",
            "branch_slug": "main",
            "branch_name": "Main",
            "base_ref_name": None,
            "latest_version": "1.0.0",
            "commit_sha": None,
        },
        {
            "ref_type": "tag",
            "ref_name": "main_v1.0.0",
            "branch_slug": "main",
            "branch_name": "Main",
            "base_ref_name": "main",
            "version": "v1.0.0",
            "commit_sha": "commit-main",
        },
        {
            "ref_type": "branch",
            "ref_name": "feature_foo",
            "branch_slug": "feature_foo",
            "branch_name": "Feature Foo",
            "base_ref_name": None,
            "latest_version": "0.2.0",
            "commit_sha": None,
        },
        {
            "ref_type": "tag",
            "ref_name": "feature_foo_v1.0.0",
            "branch_slug": "feature_foo",
            "branch_name": "Feature Foo",
            "base_ref_name": "feature_foo",
            "version": "v1.0.0",
            "commit_sha": "commit-feature_foo",
        },
    ]


def test_get_ontology_refs_can_skip_tags(monkeypatch):
    async def _fake_list_branches():
        return [_branch()]

    def _unexpected_get_github_tags(*_args, **_kwargs):
        raise AssertionError("tags should not be fetched")

    monkeypatch.setattr(
        ontology_routes.branch_storage, "list_branches", _fake_list_branches
    )
    monkeypatch.setattr(
        ontology_routes, "_get_github_tags", _unexpected_get_github_tags
    )

    response = _build_test_client().get(
        "/api/github_ontology/refs",
        params={"include_tags": "false"},
    )

    assert response.status_code == 200
    assert response.json()["refs"] == [
        {
            "ref_type": "branch",
            "ref_name": "main",
            "branch_slug": "main",
            "branch_name": "Main",
            "base_ref_name": None,
            "latest_version": "1.0.0",
            "commit_sha": None,
        }
    ]
