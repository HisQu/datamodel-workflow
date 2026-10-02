"""Source and branch rules remain distinct from frozen integrity failures."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

from datamodel_workflow.core.content_hash import utf8_sha256
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pymongo.errors import DuplicateKeyError

from datamodel_workflow.runtime import ontology_branches as branch_storage
from datamodel_workflow.runtime.settings.application import ApplicationSettings
from datamodel_workflow.http_transport.auth_dependencies import get_authorized_user
from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest
from datamodel_workflow.core.context import (
    ActorRef,
    DatamodelSelector,
    DatamodelSnapshotRef,
    RunContext,
)
from datamodel_workflow.routes.ontology_branches import create_ontology_branches_router
from datamodel_workflow.ontology.ontology_source_reads import (
    read_ontology_files,
)


def test_source_read_requires_selector_before_fetch_and_pins_both_files():
    settings = ApplicationSettings()
    selector = DatamodelSelector(ref_type="branch", ref_name="main")
    context = RunContext(
        project_id="rg",
        actor=ActorRef(user_id="reader"),
        configuration_sha256=utf8_sha256(settings.model_dump_json()),
        operation="ontology:read",
        datamodel=selector,
    )
    fetch = Mock(
        return_value=("<urn:Class> <urn:predicate> <urn:object> .", "a" * 40, "b" * 40)
    )
    snapshot = DatamodelSnapshotRef(commit_sha="a" * 40, closure_sha256="c" * 64)
    with pytest.raises(InvalidRequest) as failure:
        read_ontology_files(
            project=settings.project,
            configuration_hash=utf8_sha256(settings.model_dump_json()),
            context=context.model_copy(update={"datamodel": snapshot}),
            fetch_file=fetch,
        )
    assert failure.value.code == "ontology.source.selector_required"
    fetch.assert_not_called()
    assert (
        read_ontology_files(
            project=settings.project,
            configuration_hash=utf8_sha256(settings.model_dump_json()),
            context=context,
            fetch_file=fetch,
        )["success"]
        is True
    )
    assert fetch.call_args_list[1].kwargs == {
        "ref_type": "commit",
        "ref_name": "a" * 40,
    }
    fetch.side_effect = [("raw", "a" * 40, "b" * 40), ("processed", "c" * 40, "d" * 40)]
    with pytest.raises(IntegrityViolation) as failure:
        read_ontology_files(
            project=settings.project,
            configuration_hash=utf8_sha256(settings.model_dump_json()),
            context=context,
            fetch_file=fetch,
        )
    assert failure.value.code == "integrity_violation"


@pytest.mark.asyncio
@pytest.mark.parametrize("existing", ["main", "review"])
async def test_existing_branch_has_one_semantic_code_and_valid_creation_neighbor(
    monkeypatch, existing
):
    insert = AsyncMock(
        side_effect=DuplicateKeyError("duplicate") if existing == "review" else None
    )
    monkeypatch.setattr(branch_storage, "ensure_branch_registry_indexes", AsyncMock())
    monkeypatch.setattr(
        branch_storage,
        "ensure_branch_collections",
        AsyncMock(
            side_effect=branch_storage.build_branch_context,
        ),
    )
    monkeypatch.setattr(
        branch_storage,
        "_registry_collection",
        AsyncMock(
            return_value=SimpleNamespace(insert_one=insert),
        ),
    )
    with pytest.raises(branch_storage.BranchAlreadyExistsError) as failure:
        await branch_storage.create_branch_record(
            branch_slug=existing, branch_name=None, creator_id="editor"
        )
    assert failure.value.code == "ontology.branch.already_exists"
    if existing == "main":
        insert.assert_not_awaited()
    insert.side_effect = None
    assert (
        await branch_storage.create_branch_record(
            branch_slug="other",
            branch_name=None,
            creator_id="editor",
        )
    ).branch_slug == "other"


def test_branch_import_rejects_same_branch_with_original_status_and_code(monkeypatch):
    resolve = AsyncMock(side_effect=branch_storage.build_branch_context)
    monkeypatch.setattr(branch_storage, "resolve_branch_context", resolve)
    monkeypatch.setattr(
        branch_storage,
        "get_branch",
        AsyncMock(return_value=SimpleNamespace(latest_version="1.0.0")),
    )
    monkeypatch.setattr(
        branch_storage, "list_annotated_regest_ids", AsyncMock(return_value=[])
    )
    app = FastAPI()
    app.include_router(create_ontology_branches_router())
    app.dependency_overrides[get_authorized_user] = lambda: {"_id": "editor"}
    with TestClient(app) as client:
        response = client.post(
            "/api/github_ontology/branches/import",
            json={
                "source_branch": "main",
                "target_branch": "main",
                "import_all": True,
            },
        )
        assert response.status_code == 400
        assert response.json()["detail"] == {
            "code": "ontology.branch.import_same_branch",
            "message": "Source and target branch must be different.",
        }
        resolve.assert_not_awaited()
        accepted = client.post(
            "/api/github_ontology/branches/import",
            json={
                "source_branch": "main",
                "target_branch": "other",
                "import_all": True,
            },
        )
    assert accepted.status_code == 200
    assert accepted.json()["requested_count"] == 0


@pytest.mark.parametrize(
    "content", ["not Turtle!!!", "@base <mid:foo@example> . <../foo> <urn:p> <urn:o> ."]
)
def test_publication_rdf_syntax_rejection_has_its_existing_rule(content):
    from datamodel_workflow.routes.ontology_publication import _validate_turtle_content

    with pytest.raises(InvalidRequest) as rejected:
        _validate_turtle_content(content)
    assert rejected.value.code == "ontology.publication.turtle_syntax"


def test_publication_parser_helper_fault_is_not_a_request_rejection(monkeypatch):
    from datamodel_workflow.routes import ontology_publication

    failure = ValueError("synthetic publication helper fault")

    def fault(*_args, **_kwargs):
        raise failure

    monkeypatch.setattr(ontology_publication, "parse_rdf_syntax", fault)
    with pytest.raises(ValueError) as raised:
        ontology_publication._validate_turtle_content("<urn:s> <urn:p> <urn:o> .")
    assert raised.value is failure


def test_publication_retains_syntax_only_policy_without_bounded_parser_limits(
    monkeypatch,
):
    from datamodel_workflow.routes import ontology_publication
    from rdflib import Graph

    content = "<urn:s> <urn:p> <urn:o> ." + " " * 20_000_001
    monkeypatch.setattr(Graph, "__len__", lambda _self: 100_001)
    ontology_publication._validate_turtle_content(content)
