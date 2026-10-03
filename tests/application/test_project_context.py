"""Scope is enforced by the service, not inferred from an HTTP route or ID."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import Any
from unittest.mock import Mock

from datamodel_workflow.core.content_hash import utf8_sha256
import pytest
from datamodel_workflow.github_errors import SourceReadError
from pydantic import ValidationError

from datamodel_workflow.runtime.settings.application import ApplicationSettings
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.projects.config import DatamodelSourceConfig, ProjectConfig
from datamodel_workflow.core.context import (
    ActorRef,
    DatamodelSelector,
    DatamodelSnapshotRef,
    RunContext,
)
from datamodel_workflow.datamodel.sources.reads import (
    ProjectAccessError,
    read_ontology_files,
)
from datamodel_workflow.core.text_references import document_reference


def _context(settings: ApplicationSettings, **changes: Any) -> RunContext:
    values: dict[str, Any] = {
        "project_id": settings.project.project_id,
        "actor": ActorRef(user_id="reader", permission_level=0),
        "configuration_sha256": utf8_sha256(settings.model_dump_json()),
        "operation": "ontology:read",
        "datamodel": DatamodelSelector(ref_type="branch", ref_name="feature/foo"),
    }
    values.update(changes)
    return RunContext(**values)


def test_equal_local_ids_in_different_projects_have_distinct_reference_keys() -> None:
    contexts = []
    for project_id in ("rg", "second-project"):
        settings = ApplicationSettings(project=ProjectConfig(project_id=project_id))
        document = document_reference(
            project_id=project_id,
            corpus_id="same-corpus",
            document_id="same-document",
            revision="1",
            text="same exact text",
        )
        context = _context(settings, document=document)
        assert RunContext.model_validate_json(context.model_dump_json()) == context
        contexts.append(context)
    assert contexts[0].reference_key() != contexts[1].reference_key()
    assert contexts[0].document != contexts[1].document


def test_document_from_another_project_cannot_enter_context() -> None:
    document = document_reference(
        project_id="other", corpus_id="rg", document_id="1", revision="1", text="x"
    )
    with pytest.raises(ValidationError) as rejected:
        _context(ApplicationSettings(), document=document)
    assert [(e["type"], e["loc"]) for e in rejected.value.errors()] == [
        ("value_error", ())
    ]
    assert document.project_id == "other"


@pytest.mark.parametrize(
    "changes",
    [
        {"project_id": "other"},
        {"operation": "ontology:publish"},
        {"configuration_sha256": "0" * 64},
    ],
)
def test_unsupported_operation_fails_before_source_io(changes: dict[str, Any]) -> None:
    settings = ApplicationSettings()
    fetch = Mock(side_effect=AssertionError("scope guard must precede I/O"))
    with pytest.raises(ProjectAccessError):
        read_ontology_files(
            project=settings.project,
            configuration_hash=utf8_sha256(settings.model_dump_json()),
            context=_context(settings, **changes),
            fetch_file=fetch,
        )
    fetch.assert_not_called()


def test_configuring_a_second_project_does_not_grant_legacy_rg_access() -> None:
    settings = ApplicationSettings(project=ProjectConfig(project_id="second-project"))
    fetch = Mock()
    with pytest.raises(ProjectAccessError):
        read_ontology_files(
            project=settings.project,
            configuration_hash=utf8_sha256(settings.model_dump_json()),
            context=_context(settings),
            fetch_file=fetch,
        )
    fetch.assert_not_called()


def test_context_from_previous_source_configuration_cannot_be_reused() -> None:
    previous = ApplicationSettings()
    current = ApplicationSettings(
        project=ProjectConfig(
            datamodel_source=DatamodelSourceConfig(repository="Changed")
        )
    )
    fetch = Mock()
    with pytest.raises(ProjectAccessError):
        read_ontology_files(
            project=current.project,
            configuration_hash=utf8_sha256(current.model_dump_json()),
            context=_context(previous),
            fetch_file=fetch,
        )
    fetch.assert_not_called()


def test_anonymous_actor_is_not_a_valid_context() -> None:
    with pytest.raises(ValidationError):
        ActorRef(user_id=" ")


def test_selector_is_never_a_resolved_snapshot() -> None:
    selector = DatamodelSelector(ref_type="tag", ref_name="main_v1.0.0")
    with pytest.raises(ValidationError):
        DatamodelSnapshotRef.model_validate(selector.model_dump())
    with pytest.raises(ValidationError):
        DatamodelSelector.model_validate(
            {**selector.model_dump(), "closure_sha256": "0" * 64}
        )
    settings = ApplicationSettings()
    fetch = Mock()
    snapshot = DatamodelSnapshotRef(commit_sha="a" * 40, closure_sha256="b" * 64)
    assert snapshot.kind == "snapshot"
    with pytest.raises(InvalidRequest) as failure:
        read_ontology_files(
            project=settings.project,
            configuration_hash=utf8_sha256(settings.model_dump_json()),
            context=_context(settings, datamodel=snapshot),
            fetch_file=fetch,
        )
    assert failure.value.code == "ontology.source.selector_required"
    fetch.assert_not_called()


def test_configurations_remain_independent_and_reader_level_zero_is_allowed() -> None:
    sources = [
        DatamodelSourceConfig(
            repository="First", raw_path="raw-a.ttl", processed_path="processed-a.ttl"
        ),
        DatamodelSourceConfig(
            repository="Second", raw_path="raw-b.ttl", processed_path="processed-b.ttl"
        ),
    ]
    for source in sources:
        settings = ApplicationSettings(project=ProjectConfig(datamodel_source=source))
        fetch = Mock(
            return_value=("@prefix : <urn:test:> .", "file-commit", "file-blob")
        )
        result = read_ontology_files(
            project=settings.project,
            configuration_hash=utf8_sha256(settings.model_dump_json()),
            context=_context(settings),
            fetch_file=fetch,
        )
        assert result["ontology_ref"]["repo"] == f"HisQu/{source.repository}"
        assert result["files"]["ttl_raw"]["path"] == source.raw_path
        assert [call.args for call in fetch.call_args_list] == [
            (source.repository, source.raw_path),
            (source.repository, source.processed_path),
        ]


@pytest.mark.parametrize("missing", ["ttl_raw", "ttl_processed", "both"])
def test_missing_files_preserve_the_existing_partial_response(missing: str) -> None:
    settings = ApplicationSettings()
    source = settings.project.datamodel_source

    def fetch(
        repo_name: str, path: str, *, ref_type: str, ref_name: str
    ) -> tuple[str, str, str]:
        key = "ttl_raw" if path == source.raw_path else "ttl_processed"
        if missing in {key, "both"}:
            raise SourceReadError("source unavailable")
        return "TTL", "file-commit", "blob"

    result = read_ontology_files(
        project=settings.project,
        configuration_hash=utf8_sha256(settings.model_dump_json()),
        context=_context(settings),
        fetch_file=fetch,
    )
    assert result["success"] is True
    for key in ("ttl_raw", "ttl_processed"):
        assert (result["files"][key] is None) == (missing in {key, "both"})
    assert (result["ontology_ref"] is None) == (missing in {"ttl_processed", "both"})


def test_foundation_imports_do_not_load_runtime_infrastructure() -> None:
    script = """
import importlib.abc
import sys
class NoRuntimeImports(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        forbidden = ('gta', 'haiu', 'MongoDBAPI', 'requests_cache')
        legacy = fullname.startswith('datamodel_workflow.') and fullname.endswith(('.github_io', '.branch_storage', '.auth'))
        if fullname.split('.')[0] in forbidden or legacy:
            raise AssertionError('Unexpected runtime import: ' + fullname)
sys.meta_path.insert(0, NoRuntimeImports())
from datamodel_workflow.datamodel.sources import references as ontology_references
from datamodel_workflow.runtime.settings import application as application_settings
import datamodel_workflow.core.context as context
from datamodel_workflow.datamodel.sources import reads as ontology_files
identity = ontology_references.OntologyVersionIdentity(branch='MAIN', version='v1.2.3')
assert identity.tag_name == 'main_v1.2.3'
assert application_settings.ApplicationSettings().project.project_id == 'rg'
"""
    result = subprocess.run(
        [sys.executable, "-c", script],
        cwd=Path(__file__).resolve().parents[2],
        capture_output=True,
        text=True,
        timeout=20,
    )
    assert result.returncode == 0, result.stderr
