"""Personal Git prompt ownership, team reads, and blob revision checks."""

from __future__ import annotations

import pytest
import requests
import yaml
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from datamodel_workflow.auth import get_authorized_user
from datamodel_workflow.core.content_hash import utf8_sha256
from datamodel_workflow.corpus.config import CorpusSearchPolicy
from datamodel_workflow.datamodel_snapshots.models import git_blob_sha
from datamodel_workflow.datamodel_snapshots.models import SourceRequest
from datamodel_workflow.datamodel_snapshots.source import (
    PinnedDirectoryFile,
    SnapshotSourceError,
)
from datamodel_workflow.generation.prompt_repository import (
    BranchPrompt,
    PersonalPromptPage,
    PromptWriteReceipt,
    list_personal_branch,
)
from datamodel_workflow.generation.prompts import (
    bundled_annotation_prompt,
    bundled_modelling_prompt,
)
from datamodel_workflow.routes.prompts import create_prompt_router


from tests.support.prompt_routes import app_with_git


@pytest.mark.asyncio
async def test_starter_catalogue_pins_components_and_uses_file_change_dates(
    monkeypatch,
):
    monkeypatch.setattr(
        "datamodel_workflow.routes.prompts.read_pinned_prompt",
        lambda source: (
            bundled_annotation_prompt()
            if source.path == "prompts/default.yaml"
            else bundled_modelling_prompt()
        ),
    )
    dates = {
        "prompts/default.yaml": "2026-06-29T09:01:24Z",
        "prompts/modelling.yaml": "2026-09-23T10:47:26Z",
    }
    app = app_with_git(
        lambda *args: BranchPrompt("a" * 40, None, None),
        lambda *args: None,
        date_reader=lambda source: dates[source.path],
    )
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.get("/api/prompt-sets/starters?task=datamodel")
    assert response.status_code == 200, response.text
    combined, modern, cqs, tbox, abox, shacl, verification, assessment = (
        response.json()["items"]
    )
    assert combined["display_name"] == "NER & OPA"
    assert modern["display_name"] == "CQ & SHACL"
    assert cqs["id"] == "cq_only_v1"
    assert cqs["components"] == []
    assert [item["id"] for item in (tbox, abox, shacl)] == [
        "tbox_only_v1",
        "abox_only_v1",
        "shacl_only_v1",
    ]
    assert [item["id"] for item in (verification, assessment)] == [
        "rg_cq_shacl_verification_v1",
        "rg_cq_shacl_assessment_v1",
    ]
    assert cqs["modified_status"] == "unknown" and cqs["last_changed_at"] is None
    assert (
        combined["last_changed_at"]
        == modern["last_changed_at"]
        == dates["prompts/modelling.yaml"]
    )
    assert [
        component["last_changed_at"] for component in combined["components"]
    ] == list(dates.values())
    assert [stage["parser"] for stage in combined["prompt_set"]["stages"]] == [
        "annotation",
        "plan",
        "model",
    ]
    assert [stage["parser"] for stage in modern["prompt_set"]["stages"]] == [
        "plan",
        "tbox",
        "abox",
        "shacl",
        "model",
    ]
    assert (
        combined["prompt_set"]["based_on"]["components"][0]["source"]["commit_sha"]
        == "a" * 40
    )


@pytest.mark.asyncio
async def test_starter_date_failure_is_explicit_and_personal_date_is_selected_only(
    monkeypatch,
):
    monkeypatch.setattr(
        "datamodel_workflow.routes.prompts.read_pinned_prompt",
        lambda source: (
            bundled_annotation_prompt()
            if source.path == "prompts/default.yaml"
            else bundled_modelling_prompt()
        ),
    )
    reads = []

    def date_reader(source):
        reads.append(source.path)
        return None

    app = app_with_git(
        lambda *args: BranchPrompt("a" * 40, bundled_annotation_prompt(), "b" * 40),
        lambda *args: None,
        date_reader=date_reader,
        lister=lambda *args: PersonalPromptPage((), None),
    )
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        catalogue = await client.get("/api/prompt-sets/personal")
        assert catalogue.status_code == 200
        assert reads == []
        starter = await client.get("/api/prompt-sets/starters")
        assert all(
            item["modified_status"] == "unknown" and item["last_changed_at"] is None
            for item in starter.json()["items"]
        )
        selected = await client.get("/api/prompt-sets/personal/alice/rg_annotation_v1")
    assert selected.status_code == 200
    assert selected.json()["last_changed_at"] is None
    assert reads.count("prompts/personal/alice/rg_annotation_v1.yaml") == 1


@pytest.mark.asyncio
async def test_missing_annotation_starter_preserves_modern_choice(monkeypatch):
    def read_pinned(source):
        if source.path == "prompts/default.yaml":
            raise SnapshotSourceError(
                "annotation prompt unavailable",
                code="snapshot.source.file_response_invalid",
            )
        return bundled_modelling_prompt()

    monkeypatch.setattr(
        "datamodel_workflow.routes.prompts.read_pinned_prompt", read_pinned
    )
    app = app_with_git(
        lambda *args: BranchPrompt("a" * 40, None, None), lambda *args: None
    )
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.get("/api/prompt-sets/starters")
    assert response.status_code == 200
    assert [item["id"] for item in response.json()["items"]] == [
        "rg_cq_shacl_v1",
        "cq_only_v1",
        "tbox_only_v1",
        "abox_only_v1",
        "shacl_only_v1",
        "rg_cq_shacl_verification_v1",
        "rg_cq_shacl_assessment_v1",
    ]
    assert response.json()["omitted"] == [
        {"id": "rg_ner_opa_v2", "reason": "annotation_source_unavailable"},
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "failure",
    [
        requests.ConnectionError("offline"),
        SnapshotSourceError(
            "unavailable", code="snapshot.source.file_response_invalid"
        ),
    ],
)
async def test_required_modelling_starter_source_failure_is_explicit(
    monkeypatch, failure
):
    def read_pinned(_source):
        raise failure

    monkeypatch.setattr(
        "datamodel_workflow.routes.prompts.read_pinned_prompt", read_pinned
    )
    app = app_with_git(
        lambda *args: BranchPrompt("a" * 40, None, None), lambda *args: None
    )
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.get("/api/prompt-sets/starters")
    assert response.status_code == 503
    assert response.json()["detail"] == "configured modelling source is unavailable"


@pytest.mark.asyncio
async def test_team_read_and_owner_write_use_server_path_and_blob_cas(monkeypatch):
    content = bundled_annotation_prompt()
    reads = []
    writes = []

    def reader(repository, branch, path):
        reads.append((repository, branch, path))
        return BranchPrompt(commit_sha="a" * 40, content=content, blob_sha="b" * 40)

    def writer(repository, branch, path, text, blob):
        writes.append((repository, branch, path, text, blob))
        return PromptWriteReceipt(
            commit_sha="e" * 40, blob_sha=git_blob_sha(text.encode("utf-8"))
        )

    monkeypatch.setattr(
        "datamodel_workflow.routes.prompts.read_pinned_prompt",
        lambda source: content,
    )
    async with AsyncClient(
        transport=ASGITransport(app=app_with_git(reader, writer)),
        base_url="http://test",
    ) as client:
        default = await client.get("/api/prompt-sets/default")
        assert default.status_code == 200, default.text
        assert default.json()["source"]["scope"] == "default"
        team = await client.get(
            "/api/prompt-sets/personal/alice/rg_annotation_v1",
            headers={"x-test-owner": "bob"},
        )
        assert team.status_code == 200, team.text
        assert team.json()["source"]["commit_sha"] == "a" * 40
        assert team.json()["blob_sha"] == "b" * 40
        assert team.json()["can_write"] is False
        assert team.json()["can_create_copy"] is True
        path = "prompts/personal/alice/rg_annotation_v1.yaml"
        assert reads[-1] == ("HisQu/Prompts", "main", path)
        stale = await client.put(
            "/api/prompt-sets/personal/rg_annotation_v1",
            json={"content": content, "expected_blob_sha": "c" * 40},
        )
        assert stale.status_code == 409
        assert writes == []
        saved = await client.put(
            "/api/prompt-sets/personal/rg_annotation_v1",
            json={"content": content, "expected_blob_sha": "b" * 40},
        )
        assert saved.status_code == 200, saved.text
        assert saved.json()["path"] == path
        assert saved.json()["source"]["commit_sha"] == "e" * 40
        assert saved.json()["blob_sha"] == git_blob_sha(content.encode("utf-8"))
        assert writes == [("HisQu/Prompts", "main", path, content, "b" * 40)]


@pytest.mark.asyncio
async def test_new_personal_file_requires_absent_sha_and_matching_yaml_id():
    writes = []

    def reader(repository, branch, path):
        return BranchPrompt(commit_sha="a" * 40, content=None, blob_sha=None)

    def writer(*args):
        writes.append(args)
        return PromptWriteReceipt(
            commit_sha="e" * 40, blob_sha=git_blob_sha(args[3].encode("utf-8"))
        )

    async with AsyncClient(
        transport=ASGITransport(app=app_with_git(reader, writer)),
        base_url="http://test",
    ) as client:
        missing = await client.get("/api/prompt-sets/personal/alice/rg_annotation_v1")
        assert missing.status_code == 404
        wrong = await client.put(
            "/api/prompt-sets/personal/another_set",
            json={"content": bundled_annotation_prompt()},
        )
        assert wrong.status_code == 422
        assert writes == []
        created = await client.put(
            "/api/prompt-sets/personal/rg_annotation_v1",
            json={"content": bundled_annotation_prompt()},
        )
        assert created.status_code == 200, created.text
        assert writes[0][-1] is None
        assert created.json()["source"]["commit_sha"] == "e" * 40


@pytest.mark.asyncio
async def test_unconfigured_write_branch_never_reads_or_writes():
    def forbidden(*args):
        raise AssertionError("no Git request without an explicit branch")

    async with AsyncClient(
        transport=ASGITransport(
            app=app_with_git(forbidden, forbidden, write_branch=None)
        ),
        base_url="http://test",
    ) as client:
        response = await client.put(
            "/api/prompt-sets/personal/rg_annotation_v1",
            json={"content": bundled_annotation_prompt()},
        )
        assert response.status_code == 409
        assert (
            await client.get("/api/prompt-sets/personal/alice/rg_annotation_v1")
        ).status_code == 409


@pytest.mark.asyncio
async def test_invalid_stored_yaml_returns_safe_integrity_error(
    monkeypatch,
):
    def reader(*args):
        return BranchPrompt(commit_sha="a" * 40, content="stages: [", blob_sha="b" * 40)

    monkeypatch.setattr(
        "datamodel_workflow.routes.prompts.read_pinned_prompt",
        lambda source: "stages: [",
    )
    async with AsyncClient(
        transport=ASGITransport(app=app_with_git(reader, lambda *args: None)),
        base_url="http://test",
    ) as client:
        default = await client.get("/api/prompt-sets/default")
        personal = await client.get("/api/prompt-sets/personal/alice/rg_annotation_v1")
    assert default.status_code == personal.status_code == 500
    assert default.json()["detail"]["code"] == "integrity_violation"
    assert personal.json()["detail"]["code"] == "integrity_violation"


@pytest.mark.asyncio
async def test_client_recipe_parse_preserves_field_location_without_echoing_input():
    recipe = yaml.safe_load(bundled_annotation_prompt())
    recipe["schema_version"] = "private recipe value"
    app = app_with_git(lambda *_args: None, lambda *_args: None)
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post(
            "/api/prompt-sets/preview",
            json={
                "task": "annotation",
                "content": yaml.safe_dump(recipe),
            },
        )
    assert response.status_code == 422
    detail = response.json()["detail"]
    assert detail["code"] == "prompt.recipe.syntax"
    assert detail["errors"] == [{"loc": ["schema_version"], "type": "literal_error"}]
    assert "private recipe value" not in response.text


@pytest.mark.asyncio
async def test_personal_prompt_writer_fault_is_safe_server_error(caplog):
    def writer(*_args):
        raise ValueError("private writer response")

    app = app_with_git(lambda *_args: BranchPrompt("a" * 40, None, None), writer)
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.put(
            "/api/prompt-sets/personal/rg_annotation_v1",
            json={
                "content": bundled_annotation_prompt(),
            },
        )
    assert response.status_code == 500
    assert response.json()["detail"]["code"] == "internal_error"
    assert "private writer response" not in response.text + caplog.text
    assert response.json()["detail"]["error_id"] in caplog.text


@pytest.mark.asyncio
async def test_modelling_preview_and_personal_revision_use_modelling_repository(
    monkeypatch,
):
    content = bundled_modelling_prompt()
    calls = []

    def reader(repository, branch, path):
        calls.append((repository, branch, path))
        return BranchPrompt("c" * 40, content, "b" * 40)

    writes = []

    def writer(repository, branch, path, text, blob):
        writes.append((repository, branch, path, blob))
        return PromptWriteReceipt("e" * 40, git_blob_sha(text.encode("utf-8")))

    monkeypatch.setattr(
        "datamodel_workflow.routes.prompts.read_pinned_prompt",
        lambda source: content if source.repository == "HisQu/Models" else None,
    )
    async with AsyncClient(
        transport=ASGITransport(app=app_with_git(reader, writer)),
        base_url="http://test",
    ) as client:
        default = await client.get("/api/prompt-sets/default?task=datamodel")
        assert default.status_code == 200, default.text
        assert default.json()["source"]["repository"] == "HisQu/Models"
        assert default.json()["can_write"] is True
        preview = await client.post(
            "/api/prompt-sets/preview",
            json={"task": "datamodel", "content": content},
        )
        assert preview.status_code == 200, preview.text
        assert [stage["id"] for stage in preview.json()["prompt_set"]["stages"]] == [
            "plan",
            "turtle",
        ]
        assert preview.json()["prompt_sha256"] == utf8_sha256(content)
        assert preview.json()["prompt_set"]["id"] == "rg_modelling_v1"
        wrong_task = await client.post(
            "/api/prompt-sets/preview",
            json={"task": "annotation", "content": content},
        )
        assert wrong_task.status_code == 422
        saved = await client.put(
            "/api/prompt-sets/personal/rg_modelling_v1?task=datamodel",
            json={"content": content, "expected_blob_sha": "b" * 40},
        )
        assert saved.status_code == 200, saved.text
        assert saved.json()["source"]["repository"] == "HisQu/Models"
        invalid = await client.put(
            "/api/prompt-sets/personal/rg_modelling_v1?task=datamodel",
            json={
                "content": bundled_annotation_prompt(),
                "expected_blob_sha": "b" * 40,
            },
        )
        assert invalid.status_code == 422
    assert calls[-1] == (
        "HisQu/Models",
        "main",
        "prompts/personal/alice/rg_modelling_v1.yaml",
    )
    assert writes == [
        (
            "HisQu/Models",
            "main",
            "prompts/personal/alice/rg_modelling_v1.yaml",
            "b" * 40,
        )
    ]


@pytest.mark.asyncio
async def test_preview_and_default_read_work_without_write_branch(monkeypatch):
    content = bundled_modelling_prompt()
    monkeypatch.setattr(
        "datamodel_workflow.routes.prompts.read_pinned_prompt",
        lambda source: content,
    )

    def forbidden(*args):
        raise AssertionError("no branch operation")

    async with AsyncClient(
        transport=ASGITransport(
            app=app_with_git(forbidden, forbidden, write_branch=None)
        ),
        base_url="http://test",
    ) as client:
        default = await client.get("/api/prompt-sets/default?task=datamodel")
        preview = await client.post(
            "/api/prompt-sets/preview",
            json={"task": "datamodel", "content": content},
        )
    assert default.status_code == 200
    assert default.json()["can_write"] is False
    assert default.json()["write_reason"]
    assert preview.status_code == 200


@pytest.mark.asyncio
async def test_composed_annotation_then_model_recipe_previews_through_existing_route(
    monkeypatch,
):
    monkeypatch.setattr(
        "datamodel_workflow.routes.prompts.read_pinned_prompt",
        lambda source: (
            bundled_annotation_prompt()
            if source.repository == "HisQu/Prompts"
            else bundled_modelling_prompt()
        ),
    )

    def forbidden(*args):
        raise AssertionError("preview must not write to Git")

    async with AsyncClient(
        transport=ASGITransport(
            app=app_with_git(forbidden, forbidden, write_branch=None)
        ),
        base_url="http://test",
    ) as client:
        annotation = await client.get("/api/prompt-sets/default?task=annotation")
        modelling = await client.get("/api/prompt-sets/default?task=datamodel")
        assert annotation.status_code == modelling.status_code == 200
        composed = yaml.safe_load(modelling.json()["content"])
        stage = yaml.safe_load(annotation.json()["content"])["stages"][0]
        composed["stages"].insert(0, stage)
        plan = composed["stages"][1]
        plan["inputs"] = {"annotations": stage["id"]}
        plan["messages"][-1]["template"] += (
            "\n\nSelected source annotations:\n{input.annotations}"
        )
        preview = await client.post(
            "/api/prompt-sets/preview",
            json={
                "task": "datamodel",
                "content": yaml.safe_dump(composed),
            },
        )
        assert preview.status_code == 200, preview.text
        assert [item["parser"] for item in preview.json()["prompt_set"]["stages"]] == [
            "annotation",
            "plan",
            "model",
        ]


@pytest.mark.asyncio
async def test_unconfigured_annotation_default_returns_conflict():
    app = FastAPI()

    async def authorized():
        return {"_id": "alice"}

    app.dependency_overrides[get_authorized_user] = authorized
    app.include_router(
        create_prompt_router(
            default_source=None,
            modelling_source=None,
            write_branch=None,
        )
    )
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.get("/api/prompt-sets/default?task=annotation")
    assert response.status_code == 409


@pytest.mark.asyncio
async def test_unauthenticated_preview_and_save_do_not_touch_git():
    def forbidden(*args):
        raise AssertionError("unauthenticated call reached Git")

    app = FastAPI()
    app.include_router(
        create_prompt_router(
            default_source=SourceRequest(
                "HisQu/Prompts",
                "commit",
                "a" * 40,
                "prompts/default.yaml",
            ),
            modelling_source=None,
            write_branch="main",
            reader=forbidden,
            writer=forbidden,
        )
    )
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        preview = await client.post(
            "/api/prompt-sets/preview",
            json={"task": "annotation", "content": bundled_annotation_prompt()},
        )
        saved = await client.put(
            "/api/prompt-sets/personal/rg_annotation_v1",
            json={"content": bundled_annotation_prompt()},
        )
    assert preview.status_code == 401
    assert saved.status_code == 401


@pytest.mark.asyncio
async def test_personal_catalogue_lists_only_valid_owned_task_recipes():
    annotation = bundled_annotation_prompt()
    modelling = bundled_modelling_prompt()
    calls = []

    def lister(repository, branch, owner_id, cursor, limit):
        calls.append((repository, branch, owner_id, cursor, limit))
        return PersonalPromptPage(
            (
                (
                    "rg_annotation_v1",
                    BranchPrompt(
                        "a" * 40, annotation, git_blob_sha(annotation.encode())
                    ),
                ),
                (
                    "rg_modelling_v1",
                    BranchPrompt("a" * 40, modelling, git_blob_sha(modelling.encode())),
                ),
                ("broken", BranchPrompt("a" * 40, "stages: [", "b" * 40)),
            ),
            None,
        )

    def forbidden(*args):
        raise AssertionError("catalogue must not write or read another prompt")

    async with AsyncClient(
        transport=ASGITransport(app=app_with_git(forbidden, forbidden, lister=lister)),
        base_url="http://test",
    ) as client:
        annotation_response = await client.get(
            "/api/prompt-sets/personal", headers={"x-test-owner": "alice"}
        )
        modelling_response = await client.get(
            "/api/prompt-sets/personal?task=datamodel",
            headers={"x-test-owner": "bob"},
        )
        next_response = await client.get(
            "/api/prompt-sets/personal",
            params={"cursor": "a" * 40 + ":rg_annotation_v1", "limit": 1},
            headers={"x-test-owner": "alice"},
        )
    assert annotation_response.status_code == modelling_response.status_code == 200
    item = annotation_response.json()["items"][0]
    assert [entry["set_id"] for entry in annotation_response.json()["items"]] == [
        "rg_annotation_v1"
    ]
    assert item["source"]["path"] == "prompts/personal/alice/rg_annotation_v1.yaml"
    assert item["source"]["commit_sha"] == "a" * 40
    assert item["prompt_sha256"] == utf8_sha256(annotation)
    assert [entry["set_id"] for entry in modelling_response.json()["items"]] == [
        "rg_modelling_v1"
    ]
    assert modelling_response.json()["items"][0]["source"]["owner_id"] == "bob"
    assert next_response.status_code == 200
    assert calls == [
        ("HisQu/Prompts", "main", "alice", None, 50),
        ("HisQu/Models", "main", "bob", None, 50),
        ("HisQu/Prompts", "main", "alice", "a" * 40 + ":rg_annotation_v1", 1),
    ]


@pytest.mark.asyncio
async def test_personal_catalogue_requires_configured_branch_and_auth():
    def forbidden(*args):
        raise AssertionError("catalogue reached Git")

    async with AsyncClient(
        transport=ASGITransport(
            app=app_with_git(
                forbidden,
                forbidden,
                write_branch=None,
                lister=forbidden,
            )
        ),
        base_url="http://test",
    ) as client:
        assert (await client.get("/api/prompt-sets/personal")).status_code == 409

    app = FastAPI()
    app.include_router(
        create_prompt_router(
            default_source=SourceRequest(
                "HisQu/Prompts", "commit", "a" * 40, "prompts/default.yaml"
            ),
            modelling_source=None,
            write_branch="main",
            lister=forbidden,
        )
    )
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        assert (await client.get("/api/prompt-sets/personal")).status_code == 401


def test_personal_catalogue_reads_one_pinned_commit_and_checks_blob(monkeypatch):
    from types import SimpleNamespace

    content = bundled_annotation_prompt().encode()
    blob = git_blob_sha(content)
    path = "prompts/personal/alice/rg_annotation_v1.yaml"
    second_path = "prompts/personal/alice/rg_annotation_v2.yaml"

    class Source:
        def __init__(self):
            self.calls = []

        def resolve_ref(self, repo, kind, branch):
            self.calls.append(("resolve", repo, kind, branch))
            return SimpleNamespace(commit_sha="a" * 40)

        def list_pinned_directory(self, repo, commit, directory):
            self.calls.append(("list", repo, commit, directory))
            return (
                PinnedDirectoryFile("rg_annotation_v1.yaml", path, blob),
                PinnedDirectoryFile("rg_annotation_v2.yaml", second_path, blob),
            )

        def read_pinned_file(self, repo, commit, filename):
            self.calls.append(("read", repo, commit, filename))
            return SimpleNamespace(content=content, expected_blob_sha=blob)

    source = Source()
    monkeypatch.setattr(
        "datamodel_workflow.runtime.snapshots.get_snapshot_source", lambda: source
    )
    listed = list_personal_branch(
        "HisQu/Prompts", "refactor/datamodel-workflow", "alice", limit=1
    )
    assert listed == PersonalPromptPage(
        (("rg_annotation_v1", BranchPrompt("a" * 40, content.decode(), blob)),),
        "a" * 40 + ":rg_annotation_v1",
    )
    assert source.calls[1] == (
        "list",
        "HisQu/Prompts",
        "a" * 40,
        "prompts/personal/alice",
    )
    assert source.calls[2] == ("read", "HisQu/Prompts", "a" * 40, path)
    next_page = list_personal_branch(
        "HisQu/Prompts",
        "refactor/datamodel-workflow",
        "alice",
        cursor=listed.next_cursor,
        limit=1,
    )
    assert next_page.items[0][0] == "rg_annotation_v2"
    assert next_page.next_cursor is None
    assert source.calls[-1] == ("read", "HisQu/Prompts", "a" * 40, second_path)
    assert len([call for call in source.calls if call[0] == "resolve"]) == 1


def test_personal_catalogue_skips_invalid_utf8_and_advances_cursor(monkeypatch):
    from types import SimpleNamespace

    names = ("bad", "good")
    contents = {"bad": b"\xff", "good": bundled_annotation_prompt().encode()}

    class Source:
        def resolve_ref(self, repo, kind, branch):
            return SimpleNamespace(commit_sha="a" * 40)

        def list_pinned_directory(self, repo, commit, directory):
            return tuple(
                PinnedDirectoryFile(
                    f"{name}.yaml",
                    f"{directory}/{name}.yaml",
                    git_blob_sha(contents[name]),
                )
                for name in names
            )

        def read_pinned_file(self, repo, commit, path):
            body = contents[path.rsplit("/", 1)[-1].removesuffix(".yaml")]
            return SimpleNamespace(content=body, expected_blob_sha=git_blob_sha(body))

    monkeypatch.setattr(
        "datamodel_workflow.runtime.snapshots.get_snapshot_source", Source
    )
    first = list_personal_branch("HisQu/Prompts", "main", "alice", limit=1)
    assert first.items == ()
    assert first.next_cursor == "a" * 40 + ":bad"
    second = list_personal_branch(
        "HisQu/Prompts", "main", "alice", first.next_cursor, 1
    )
    assert [name for name, _ in second.items] == ["good"]
    assert second.next_cursor is None


@pytest.mark.asyncio
async def test_stage_type_catalogue_is_authenticated_and_uses_installed_registry():
    from datamodel_workflow.generation.pipelines import stage_type_catalogue

    async with AsyncClient(
        transport=ASGITransport(app=app_with_git(lambda *_: None, lambda *_: None)),
        base_url="http://test",
    ) as client:
        response = await client.get("/api/prompt-sets/stage-types?task=datamodel")
        unsupported = await client.get("/api/prompt-sets/stage-types?task=annotation")
    assert response.status_code == 200
    assert response.json() == {"items": stage_type_catalogue()}
    assert all(
        "corpus_search" not in item["tools"] for item in response.json()["items"]
    )
    assert unsupported.status_code == 422

    configured = FastAPI()
    configured.dependency_overrides[get_authorized_user] = lambda: {"_id": "alice"}
    configured.include_router(
        create_prompt_router(
            default_source=None,
            modelling_source=None,
            write_branch=None,
            corpus_search_policy=CorpusSearchPolicy(),
        )
    )
    async with AsyncClient(
        transport=ASGITransport(app=configured), base_url="http://test"
    ) as client:
        available = await client.get("/api/prompt-sets/stage-types?task=datamodel")
    assert available.status_code == 200
    assert available.json() == {
        "items": stage_type_catalogue(search_policy=CorpusSearchPolicy())
    }
    assert "corpus_search" in next(
        item["tools"] for item in available.json()["items"] if item["type"] == "cq"
    )

    unauthenticated = FastAPI()
    unauthenticated.include_router(
        create_prompt_router(
            default_source=None,
            modelling_source=None,
            write_branch=None,
        )
    )
    async with AsyncClient(
        transport=ASGITransport(app=unauthenticated),
        base_url="http://test",
    ) as client:
        assert (
            await client.get("/api/prompt-sets/stage-types?task=datamodel")
        ).status_code == 401


@pytest.mark.asyncio
async def test_missing_inline_block_preview_is_a_caller_error():
    recipe = yaml.safe_load(bundled_annotation_prompt())
    recipe["stages"][0]["messages"][-1]["template"] += "\n{block.absent}"
    app = app_with_git(lambda *_args: None, lambda *_args: None)
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post(
            "/api/prompt-sets/preview",
            json={
                "task": "annotation",
                "content": yaml.safe_dump(recipe),
            },
        )
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "prompt.recipe.syntax"
    assert response.json()["detail"]["errors"] == [{"loc": [], "type": "value_error"}]


@pytest.mark.asyncio
async def test_personal_prompt_cursor_rejects_invalid_set_id_with_cursor_rule():
    app = app_with_git(lambda *_args: None, lambda *_args: None)
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.get(
            "/api/prompt-sets/personal", params={"cursor": "a" * 40 + ":../invalid"}
        )
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "prompt.cursor_invalid"
