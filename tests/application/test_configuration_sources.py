"""Current policy replays selected configuration sources without ambient fallback."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError
import yaml

from datamodel_workflow.runtime.settings.application import (
    ApplicationSettings,
    load_application_settings,
)
from datamodel_workflow.corpus.config import CorpusPolicy
from datamodel_workflow.corpus.models import CorpusReadAccessDenied
from datamodel_workflow.datamodel_snapshots.config import SnapshotCatalog
from datamodel_workflow.datamodel_snapshots.models import ModuleRequest, SourceRequest
from datamodel_workflow.projects.config import ProjectConfig
from datamodel_workflow.runtime.inputs import CurrentCorpusAccess


@pytest.fixture(autouse=True)
def selected_configuration_only(monkeypatch):
    async def current_project(settings, database):
        return settings.current().project

    async def database(_name):
        return object()

    monkeypatch.setattr(
        "datamodel_workflow.runtime.inputs.load_current_project", current_project
    )
    monkeypatch.setattr("MongoDBAPI.database_connector.get_db", database)


@pytest.mark.parametrize(
    ("project", "code"),
    [
        ({"corpus_adapter": "import.arbitrary.Adapter"}, "adapter_invalid"),
        ({"corpus_policy": {"read_user_ids": [" "]}}, "grant_invalid"),
        ({"corpus_policy": {"read_user_ids": [7]}}, "grant_invalid"),
        ({"corpus_policy": {"read_user_ids": ["alice", "alice"]}}, "grant_invalid"),
        (
            {"corpus_policy": {"read_user_ids": ["alice"], "edit_user_ids": ["bob"]}},
            "grant_invalid",
        ),
        (
            {"datamodel_source": {"owned_namespaces": ["relative/"]}},
            "namespace_invalid",
        ),
        (
            {"datamodel_source": {"owned_namespaces": ["https://example.test"]}},
            "namespace_invalid",
        ),
        ({"datamodel_source": {"raw_path": "../outside.ttl"}}, "path_invalid"),
        ({"datamodel_source": {"processed_path": "/absolute.ttl"}}, "path_invalid"),
        ({"datamodel_source": {"guidelines_path": "C:\\outside.txt"}}, "path_invalid"),
    ],
)
def test_selected_project_file_rejects_invalid_configuration_before_use(
    tmp_path, project, code
):
    """Installed configuration is validated before use, independently of saved policy."""
    path = tmp_path / "project.yml"
    path.write_text("project: {}\n", encoding="utf-8")
    previous = load_application_settings(environ={}, config_files=[path])
    # Exercise the same owner for initial loading and a saved file's next reload.
    path.write_text(yaml.safe_dump({"project": project}), encoding="utf-8")
    for resolve in (
        lambda: load_application_settings(environ={}, config_files=[path]),
        previous.current,
    ):
        with pytest.raises(ValidationError) as rejected:
            resolve()
        assert {item["type"] for item in rejected.value.errors()} == {
            f"project.config.{code}"
        }
    assert previous.project == ProjectConfig()


@pytest.mark.parametrize("modelling", [False, True])
def test_default_prompt_cannot_alias_personal_namespace_at_config_load(
    tmp_path, modelling
):
    source = {
        "repository": "HisQu/Prompts",
        "ref_type": "commit",
        "ref_name": "a" * 40,
        "path": "prompts/personal/alice/default.yaml",
    }
    workflow = (
        {"modelling": {"target_module_id": "core", "prompt_source": source}}
        if modelling
        else {"prompt_source": source}
    )
    path = tmp_path / "project.yml"
    path.write_text(yaml.safe_dump({"workflow": workflow}), encoding="utf-8")
    with pytest.raises(ValidationError) as rejected:
        load_application_settings(environ={}, config_files=[path])
    assert {item["type"] for item in rejected.value.errors()} == {
        "project.config.default_prompt_path_invalid"
    }


def test_grant_owner_preserves_none_and_empty_deny_semantics():
    assert CorpusPolicy(read_user_ids=None, edit_user_ids=("bob",)).allows_edit("bob")
    assert CorpusPolicy(read_user_ids=("alice",), edit_user_ids=None).allows_edit(
        "alice"
    )
    assert not CorpusPolicy(read_user_ids=(), edit_user_ids=()).allows_edit("alice")
    with pytest.raises(ValidationError) as rejected:
        CorpusPolicy(read_user_ids=("alice",), edit_user_ids=("bob",))
    assert rejected.value.errors()[0]["type"] == "project.config.grant_invalid"


@pytest.mark.asyncio
async def test_current_preserves_explicit_grant_instead_of_broader_defaults(
    monkeypatch,
):
    settings = load_application_settings(
        environ={},
        overrides={
            "project": {"corpus_policy": {"read_user_ids": ["alice"]}},
        },
    )
    access = CurrentCorpusAccess(settings)
    assert await access.allows_read("alice")
    assert not settings.project.corpus_policy.allows_read("bob")
    monkeypatch.setenv("DMW_PROJECT__CORPUS_POLICY__READ_USER_IDS", '["bob"]')
    assert not await access.allows_read("bob")
    with pytest.raises(CorpusReadAccessDenied):
        await access.require_read("bob", "rg", "rg")


@pytest.mark.asyncio
async def test_current_preserves_copied_override_and_process_inputs():
    overrides = {
        "project": {
            "project_id": "equipment",
            "corpus_id": "archive",
            "corpus_adapter": "versioned",
            "corpus_policy": {"read_user_ids": ["alice"]},
        }
    }
    environment = {"DMW_PROJECT__DATAMODEL_SOURCE__REPOSITORY": "Approved"}
    settings = load_application_settings(overrides=overrides, environ=environment)
    original = settings.model_dump()
    overrides["project"]["project_id"] = "changed"
    overrides["project"]["corpus_policy"]["read_user_ids"].append("bob")
    environment["DMW_PROJECT__DATAMODEL_SOURCE__REPOSITORY"] = "Changed"
    assert settings.current().model_dump() == original
    access = CurrentCorpusAccess(settings)
    await access.require_read("alice", "equipment", "archive")
    assert not await access.allows_read("bob")
    assert "_configuration_source" not in settings.model_dump()


@pytest.mark.asyncio
async def test_direct_settings_retain_injected_project_without_loading_ambient_sources(
    monkeypatch,
):
    settings = ApplicationSettings(
        project=ProjectConfig(
            project_id="equipment",
            corpus_id="archive",
            corpus_adapter="versioned",
            corpus_policy=CorpusPolicy(read_user_ids=("alice",)),
        )
    )
    monkeypatch.setenv("DMW_PROJECT_CONFIG", "unapproved-missing-file.yml")

    def forbidden_read(_path):
        pytest.fail("Direct settings must not acquire a configuration file source")

    monkeypatch.setattr(
        "datamodel_workflow.runtime.settings.application._read_config", forbidden_read
    )
    assert settings.current() is settings
    access = CurrentCorpusAccess(settings)
    await access.require_read("alice", "equipment", "archive")
    assert not await access.allows_read("bob")


@pytest.mark.asyncio
async def test_current_preserves_typed_model_overrides_with_immutable_catalogue_mappings():
    project = ProjectConfig(
        project_id="equipment",
        corpus_id="archive",
        corpus_adapter="versioned",
        corpus_policy=CorpusPolicy(read_user_ids=("alice",)),
    )
    catalogue = SnapshotCatalog(
        root_module_ids=("core",),
        modules=(
            ModuleRequest(
                "core",
                "https://example.test/core",
                SourceRequest("HisQu/Fixture", "commit", "a" * 40, "core.ttl"),
            ),
        ),
        import_map={"https://example.test/alias": "https://example.test/core"},
    )
    settings = load_application_settings(
        environ={
            "DMW_PROJECT__CORPUS_POLICY__READ_USER_IDS": '["bob"]',
        },
        overrides={
            "project": project,
            "snapshot_catalog": catalogue,
        },
    )
    assert settings.current().model_dump(mode="json") == settings.model_dump(
        mode="json"
    )
    assert await CurrentCorpusAccess(settings).allows_read("alice")
    assert not await CurrentCorpusAccess(settings).allows_read("bob")


@pytest.mark.asyncio
async def test_explicit_empty_files_keep_environment_file_selection_disabled(tmp_path):
    ignored = tmp_path / "ignored.yml"
    ignored.write_text(
        "project:\n  corpus_policy:\n    read_user_ids: [bob]\n", encoding="utf-8"
    )
    settings = load_application_settings(
        environ={"DMW_PROJECT_CONFIG": str(ignored)},
        config_files=[],
    )
    ignored.write_text("project: [", encoding="utf-8")
    assert settings.current().model_dump() == settings.model_dump()
    assert await CurrentCorpusAccess(settings).allows_read("alice")


@pytest.mark.asyncio
async def test_current_keeps_file_order_and_partial_override_precedence_when_grants_change(
    tmp_path,
):
    base = tmp_path / "base.yml"
    selected = tmp_path / "deployment.yml"
    base.write_text(
        "project:\n  project_id: equipment\n  corpus_id: archive\n"
        "  corpus_adapter: versioned\n  datamodel_source:\n"
        "    repository: Base\n    raw_path: approved/raw.ttl\n",
        encoding="utf-8",
    )
    selected.write_text(
        "project:\n  corpus_policy:\n    read_user_ids: [alice]\n"
        "  datamodel_source:\n    repository: Deployment\n",
        encoding="utf-8",
    )
    settings = load_application_settings(
        environ={"DMW_PROJECT__DATAMODEL_SOURCE__REPOSITORY": "Process"},
        config_files=[base, selected],
        overrides={"project": {"datamodel_source": {"repository": "Explicit"}}},
    )
    process_settings = load_application_settings(
        environ={"DMW_PROJECT__DATAMODEL_SOURCE__REPOSITORY": "Process"},
        config_files=[base, selected],
    )
    file_settings = load_application_settings(environ={}, config_files=[base, selected])
    access = CurrentCorpusAccess(settings)
    await access.require_read("alice", "equipment", "archive")
    selected.write_text(
        "project:\n  corpus_policy:\n    read_user_ids: []\n"
        "  datamodel_source:\n    repository: RevisedDeployment\n",
        encoding="utf-8",
    )
    current = settings.current()
    assert current.project.datamodel_source.repository == "Explicit"
    assert process_settings.current().project.datamodel_source.repository == "Process"
    assert (
        file_settings.current().project.datamodel_source.repository
        == "RevisedDeployment"
    )
    assert current.project.datamodel_source.raw_path == "approved/raw.ttl"
    assert not await access.allows_read("alice")


@pytest.mark.parametrize("selection", ["environment", "file_list"])
@pytest.mark.asyncio
async def test_current_reloads_only_absolute_selected_paths_after_cwd_and_environment_change(
    tmp_path,
    monkeypatch,
    selection,
):
    approved = tmp_path / "approved"
    ambient = tmp_path / "ambient"
    approved.mkdir()
    ambient.mkdir()
    selected = approved / "project.yml"
    selected.write_text(
        "project:\n  corpus_policy:\n    read_user_ids: [alice]\n", encoding="utf-8"
    )
    replacement = ambient / "project.yml"
    replacement.write_text(
        "project:\n  corpus_policy:\n    read_user_ids: [bob]\n", encoding="utf-8"
    )
    monkeypatch.chdir(approved)
    paths = [Path("project.yml")]
    settings = (
        load_application_settings(environ={"DMW_PROJECT_CONFIG": "project.yml"})
        if selection == "environment"
        else load_application_settings(environ={}, config_files=paths)
    )
    paths[0] = replacement
    monkeypatch.chdir(ambient)
    monkeypatch.setenv("DMW_PROJECT_CONFIG", str(replacement))
    access = CurrentCorpusAccess(settings)
    assert await access.allows_read("alice")
    assert not await access.allows_read("bob")
    selected.write_text(
        "project:\n  corpus_policy:\n    read_user_ids: []\n", encoding="utf-8"
    )
    assert not await access.allows_read("alice")
