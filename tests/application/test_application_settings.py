from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError
from pydantic_settings import SettingsError

from datamodel_workflow.runtime.settings.application import (
    ApplicationSettings,
    load_application_settings,
)
from datamodel_workflow.projects.config import ProjectConfig


def test_resolved_project_keeps_its_snapshot_and_trusted_installation(tmp_path):
    path = tmp_path / "project.yml"
    path.write_text(
        "project: {corpus_policy: {max_characters: 200000}}\n", encoding="utf-8"
    )
    installed = load_application_settings(environ={}, config_files=[path])
    project = installed.project.model_copy(
        update={
            "corpus_policy": installed.project.corpus_policy.model_copy(
                update={"max_characters": 1000}
            )
        }
    )
    resolved = installed.with_project(project)
    assert installed.project.corpus_policy.max_characters == 200000
    assert resolved.current().project == project
    assert resolved.installation is installed
    path.write_text(
        "project: {corpus_policy: {max_characters: 500}}\n", encoding="utf-8"
    )
    assert resolved.current().project == project
    assert resolved.installation.current().project.corpus_policy.max_characters == 500
    assert "_installation" not in resolved.model_dump()


def test_foundation_defaults_need_no_future_credentials():
    settings = load_application_settings(environ={})

    assert settings.project.project_id == "rg"
    assert settings.project.corpus_adapter == "rg"
    assert settings.project.datamodel_source.repository == "Ontology-Development"
    assert settings.project.datamodel_source.owned_namespaces == ()
    with pytest.raises(ValidationError) as rejected:
        settings.project.corpus_id = "changed"
    assert [(e["type"], e["loc"]) for e in rejected.value.errors()] == [
        ("frozen_instance", ("corpus_id",))
    ]
    with pytest.raises(ValidationError) as rejected:
        settings.project.datamodel_source.raw_path = "changed.ttl"
    assert [(e["type"], e["loc"]) for e in rejected.value.errors()] == [
        ("frozen_instance", ("raw_path",))
    ]
    with pytest.raises(ValidationError) as rejected:
        settings.project = ProjectConfig(corpus_id="changed")
    assert [(e["type"], e["loc"]) for e in rejected.value.errors()] == [
        ("frozen_instance", ("project",))
    ]


def test_local_provider_deadline_must_fit_the_workflow():
    with pytest.raises(ValidationError) as rejected:
        load_application_settings(
            environ={},
            overrides={
                "runners": {
                    "enabled_completion_providers": ["anthropic"],
                    "completion_deadline_seconds": 301,
                },
            },
        )
    assert [(e["type"], e["loc"]) for e in rejected.value.errors()] == [
        ("value_error", ())
    ]
    configured = load_application_settings(
        environ={
            "DMW_RUNNERS__ENABLED_COMPLETION_PROVIDERS": '["anthropic"]',
            "DMW_RUNNERS__COMPLETION_DEADLINE_SECONDS": "150",
        }
    )
    assert configured.runners.completion_deadline_seconds == 150


def test_extraction_prompt_and_policy_load_from_project_yaml(tmp_path):
    config = tmp_path / "project.yml"
    config.write_text(
        "workflow:\n  extraction:\n    prompt_source:\n"
        "      repository: HisQu/datamodel-workflow\n      ref_type: commit\n"
        f"      ref_name: {'a' * 40}\n      path: prompts/extract.yaml\n"
        "    policy:\n      scope: document\n      require_shapes: true\n"
        "      require_reviewed: false\n      max_triples: 2000\n",
        encoding="utf-8",
    )
    settings = load_application_settings(environ={}, config_files=[config])
    extraction = settings.workflow.extraction
    assert extraction is not None
    assert extraction.prompt_source.path == "prompts/extract.yaml"
    assert extraction.policy.require_shapes
    assert extraction.policy.max_triples == 2000
    with pytest.raises(ValidationError) as rejected:
        extraction.max_output_tokens = 10
    assert [(e["type"], e["loc"]) for e in rejected.value.errors()] == [
        ("frozen_instance", ("max_output_tokens",))
    ]


def test_sources_merge_nested_fields_in_documented_order(tmp_path):
    base = tmp_path / "base.yml"
    base.write_text(
        "project:\n  corpus_id: base\n  datamodel_source:\n"
        "    repository: Base\n    raw_path: source/original.ttl\n",
        encoding="utf-8",
    )
    deployment = tmp_path / "deployment.yml"
    deployment.write_text(
        "project:\n  corpus_id: deployment\n  datamodel_source:\n"
        "    repository: Deployment\n",
        encoding="utf-8",
    )
    environment = {"DMW_PROJECT__DATAMODEL_SOURCE__REPOSITORY": "Process"}

    from_files = load_application_settings(environ={}, config_files=[base, deployment])
    from_process = load_application_settings(
        environ=environment, config_files=[base, deployment]
    )
    explicit = load_application_settings(
        environ=environment,
        config_files=[base, deployment],
        overrides={"project": {"datamodel_source": {"repository": "Explicit"}}},
    )

    assert from_files.project.datamodel_source.repository == "Deployment"
    assert from_process.project.datamodel_source.repository == "Process"
    assert explicit.project.datamodel_source.repository == "Explicit"
    assert explicit.project.corpus_id == "deployment"
    assert explicit.project.datamodel_source.raw_path == "source/original.ttl"


def test_config_path_requires_explicit_selection(tmp_path, monkeypatch):
    selected = tmp_path / "project.yml"
    selected.write_text("project:\n  corpus_id: selected\n", encoding="utf-8")
    (tmp_path / ".env").write_text("DMW_PROJECT__CORPUS_ID=private\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    assert load_application_settings(environ={}).project.corpus_id == "rg"
    assert (
        load_application_settings(
            environ={"DMW_PROJECT_CONFIG": str(selected)}
        ).project.corpus_id
        == "selected"
    )
    assert (
        load_application_settings(
            environ={"DMW_PROJECT_CONFIG": str(selected)}, config_files=[]
        ).project.corpus_id
        == "rg"
    )


def test_existing_launcher_option_is_outside_application_settings():
    environment = {"DMW_DEV_LOG_DIR": "launcher-logs"}

    assert load_application_settings(environ=environment).project.project_id == "rg"
    assert environment == {"DMW_DEV_LOG_DIR": "launcher-logs"}


def test_connection_encryption_key_is_outside_public_settings():
    environment = {"DMW_CONNECTION_KEYRING": "private-keyring-material"}

    settings = load_application_settings(environ=environment)

    assert settings.model_dump() == load_application_settings(environ={}).model_dump()
    assert "private-keyring-material" not in settings.model_dump_json()
    assert environment == {"DMW_CONNECTION_KEYRING": "private-keyring-material"}


def test_captured_process_values_survive_legacy_environment_mutation(monkeypatch):
    monkeypatch.setenv("DMW_PROJECT__CORPUS_ID", "process")
    captured = dict(os.environ)
    before = load_application_settings(environ=captured)
    monkeypatch.setenv("DMW_PROJECT__CORPUS_ID", "legacy-file")

    assert before.project.corpus_id == "process"
    assert load_application_settings(environ=captured).project.corpus_id == "process"
    assert load_application_settings().project.corpus_id == "legacy-file"
    assert load_application_settings(environ={}).project.corpus_id == "rg"
    assert ApplicationSettings().project.corpus_id == "rg"


@pytest.mark.parametrize(
    ("content", "field"),
    [
        ("project: [", "config_files"),
        ("- no\n- mapping", "config_files"),
        ("project:\n  corpuz_id: typo", "project.corpuz_id"),
        ("secret: forbidden-value", "secret"),
        ("project:\n  corpus_adapter: uninstalled", "project.corpus_adapter"),
        (
            "project:\n  datamodel_source:\n    raw_path: null",
            "project.datamodel_source.raw_path",
        ),
        (
            "project:\n  datamodel_source:\n    processed_path: ''",
            "project.datamodel_source.processed_path",
        ),
        (
            "project:\n  datamodel_source:\n    guidelines_path: ../other",
            "project.datamodel_source.guidelines_path",
        ),
        (
            "project:\n  datamodel_source:\n    repository: OtherOwner/Repo",
            "project.datamodel_source.repository",
        ),
        (
            "project:\n  datamodel_source:\n    owned_namespaces: [relative]",
            "project.datamodel_source.owned_namespaces",
        ),
    ],
)
def test_invalid_configuration_identifies_field_without_dumping_values(
    tmp_path, content, field
):
    config = tmp_path / "invalid.yml"
    config.write_text(content, encoding="utf-8")

    with pytest.raises((SettingsError, ValidationError)) as error:
        load_application_settings(environ={}, config_files=[config])

    assert field in str(error.value)
    assert "forbidden-value" not in str(error.value)


@pytest.mark.parametrize(
    "environment",
    [
        {"DMW_PROJECT__CORPUZ_ID": "typo"},
        {"DMW_UNKNOWN": "never-print-this"},
        {"DMW_PROJECT": "invalid-json"},
    ],
)
def test_invalid_environment_fails_with_actionable_setting(environment):
    with pytest.raises((SettingsError, ValidationError)) as error:
        load_application_settings(environ=environment)

    assert "project" in str(error.value).lower()
    assert "never-print-this" not in str(error.value)


def test_missing_selected_config_is_an_error(tmp_path):
    missing = tmp_path / "missing.yml"
    assert not missing.exists()
    with pytest.raises(SettingsError) as rejected:
        load_application_settings(environ={}, config_files=[missing])
    assert rejected.value.__cause__ is None
    assert isinstance(rejected.value.__context__, FileNotFoundError)
    assert Path(rejected.value.__context__.filename) == missing
    assert rejected.value.__suppress_context__
    assert not missing.exists()


def test_explicit_overrides_cannot_enable_private_settings_sources(monkeypatch):
    from pydantic_settings.sources.providers.dotenv import DotEnvSettingsSource

    def forbidden_file_read(*args, **kwargs):
        raise AssertionError("Overrides enabled an unapproved private file source")

    monkeypatch.setattr(DotEnvSettingsSource, "_read_env_file", forbidden_file_read)
    with pytest.raises(ValidationError) as rejected:
        load_application_settings(environ={}, overrides={"_env_file": "private.env"})
    assert [(e["type"], e["loc"]) for e in rejected.value.errors()] == [
        ("extra_forbidden", ("_env_file",))
    ]


def test_json_environment_and_nested_override_reuse_pydantic_rules():
    settings = load_application_settings(
        environ={
            "DMW_PROJECT": '{"corpus_id":"json","datamodel_source":{"repository":"Json"}}',
            "DMW_PROJECT__DATAMODEL_SOURCE__REPOSITORY": "Nested",
        }
    )

    assert settings.project.corpus_id == "json"
    assert settings.project.datamodel_source.repository == "Nested"


def test_settings_import_does_not_start_legacy_configuration():
    # Fresh interpreter detects imports hidden by the main test session's caches.
    script = """
import importlib.abc
import sys
import dotenv
def forbidden_config(*args, **kwargs):
    raise AssertionError('Foundation loaded private dotenv configuration')
dotenv.dotenv_values = forbidden_config
dotenv.load_dotenv = forbidden_config
class BlockLegacy(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] in {'gta', 'haiu', 'MongoDBAPI', 'requests_cache'}:
            raise AssertionError('Foundation imported legacy runtime: ' + fullname)
sys.meta_path.insert(0, BlockLegacy())
from datamodel_workflow.runtime.settings.application import load_application_settings
settings = load_application_settings()
assert settings.project.project_id == 'rg'
assert 'private-keyring-material' not in settings.model_dump_json()
"""
    environment = {
        name: value
        for name, value in os.environ.items()
        if not name.upper().startswith("DMW_")
    }
    environment["DMW_CONNECTION_KEYRING"] = "private-keyring-material"
    result = subprocess.run(
        [sys.executable, "-c", script],
        cwd=Path(__file__).resolve().parents[2],
        env=environment,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
