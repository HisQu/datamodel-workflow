"""Fixture-only accepted links retain project and current source authority."""

from dataclasses import replace
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit
from unittest.mock import AsyncMock, Mock
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError
from datamodel_workflow.core.errors import ResourceNotFound
from datamodel_workflow.corpus.models import CorpusReadAccessDenied
from datamodel_workflow.export.models import ExportCommand, ExportProgress
from datamodel_workflow.export.service import ExportService
from datamodel_workflow.export.researchspace import (
    ConnectionCheck,
    ResearchSpaceConfig,
    ResearchSpaceUnavailable,
    ResearchSpacePermissionDenied,
)
from datamodel_workflow.http_transport.auth_dependencies import get_authorized_user
from datamodel_workflow.projects.config import ProjectConfig
from datamodel_workflow.routes.researchspace import create_researchspace_router
from tests.support.export import accepted, reference

ENTITY = "urn:test:motor"
SECRET = "private-fixture-secret"


class FixtureReader:
    def __init__(self):
        self.calls = []
        self.exists = True
        self.unavailable = False
        self.status = "ready"
        self.denied = False

    async def connection(self, scope, destination):
        self.calls.append((scope.project_id, destination))
        if self.unavailable:
            raise ResearchSpaceUnavailable(SECRET)
        if self.denied:
            raise ResearchSpacePermissionDenied(SECRET)
        return ConnectionCheck(status=self.status)

    async def entity_exists(self, scope, destination, graph, entity):
        self.calls.append((scope.project_id, destination, graph, entity))
        if self.unavailable:
            raise ResearchSpaceUnavailable(SECRET)
        if self.denied:
            raise ResearchSpacePermissionDenied(SECRET)
        return self.exists


def setup(*, dynamic=False):
    reader = FixtureReader()
    projects, services, loaders, journals = {}, {}, {}, {}
    for name in ("a", "b"):
        record = accepted()
        source = record.source.model_copy(update={"project_id": name})
        record = replace(
            record,
            source=source,
            release=record.release.model_copy(update={"project_id": name}),
        )
        selection = reference(record).model_copy(
            update={"project_id": name, "source": source}
        )
        command = ExportCommand(
            project_id=name,
            owner_id="alice",
            operation_id="same-operation",
            selection=selection,
            destination_id="same-destination",
        )
        loader = AsyncMock(return_value=record)
        journal = SimpleNamespace(command=AsyncMock(), progress=AsyncMock())
        service = ExportService(
            journal,
            load_accepted=loader,
            destination=lambda *_: None,
            bounded_executor=lambda fn, args, **_: fn(*args),
        )
        projects[name] = ProjectConfig(
            project_id=name,
            researchspace=ResearchSpaceConfig(
                destination_id="same-destination",
                base_url=f"https://{name}.example/resource",
            ),
        )
        services[name], loaders[name], journals[name] = service, loader, journal
        journal.command.return_value = command
    factory = AsyncMock(side_effect=lambda project: services[project])
    project_reader = AsyncMock(side_effect=lambda project: projects.get(project))
    app = FastAPI()
    app.dependency_overrides[get_authorized_user] = lambda: {
        "_id": "alice",
        "permission_level": 1,
    }
    app.include_router(
        create_researchspace_router(
            projects=project_reader if dynamic else projects,
            exports=factory,
            reader=reader,
        )
    )
    return SimpleNamespace(
        reader=reader,
        projects=projects,
        services=services,
        loaders=loaders,
        journals=journals,
        factory=factory,
        project_reader=project_reader,
        app=app,
        client=TestClient(app),
    )


def test_dynamic_project_selected_once_and_revocation_precedes_store_access():
    from datamodel_workflow.corpus.config import CorpusPolicy

    installed = setup(dynamic=True)
    endpoint = "/api/projects/a/researchspace/connection"
    assert installed.client.get(endpoint).json() == {"status": "ready"}
    installed.project_reader.assert_awaited_once_with("a")
    installed.projects["a"] = installed.projects["a"].model_copy(
        update={"corpus_policy": CorpusPolicy(read_user_ids=())}
    )
    installed.reader.calls.clear()
    assert installed.client.get(endpoint).status_code == 403
    assert installed.reader.calls == []
    assert installed.project_reader.await_count == 2


def test_dynamic_project_configuration_used_for_same_scoped_request():
    installed = setup(dynamic=True)
    selected = installed.projects["a"]
    installed.project_reader.side_effect = [
        selected,
        selected.model_copy(update={"researchspace": None}),
    ]
    endpoint = "/api/projects/a/researchspace/connection"
    assert installed.client.get(endpoint).json() == {"status": "ready"}
    assert installed.client.get(endpoint).json() == {"status": "configuration_missing"}
    assert installed.project_reader.await_count == 2
    assert installed.reader.calls == [("a", "same-destination")]


@pytest.fixture
def installed():
    import asyncio

    value = setup()
    for name, service in value.services.items():
        command = value.journals[name].command.return_value
        package = asyncio.run(service.download(command, command.selection))
        value.loaders[name].reset_mock()
        value.journals[name].progress.return_value = ExportProgress(
            operation_id=command.operation_id,
            destination_id=command.destination_id,
            manifest_sha256=package.manifest_sha256,
            destination_sha256="6" * 64,
            state="complete",
            completed_graphs=tuple(g.descriptor.graph_iri for g in package.graphs),
            graph_count=len(package.graphs),
        )
    return value


def link(installed, project="a", entity=ENTITY):
    return installed.client.get(
        f"/api/projects/{project}/researchspace/entity-link",
        params={"operation_id": "same-operation", "entity_iri": entity},
    )


def test_project_switching_is_scoped_and_urls_encode_entity(installed):
    replies = [link(installed, project).json() for project in ("a", "b", "a")]
    assert [r["project_id"] for r in replies] == ["a", "b", "a"]
    assert (
        replies[0] == replies[2] and replies[0]["graph_iri"] != replies[1]["graph_iri"]
    )
    for project, reply in zip(("a", "b", "a"), replies, strict=True):
        assert urlsplit(reply["url"]).hostname == f"{project}.example"
        assert parse_qs(urlsplit(reply["url"]).query) == {"uri": [ENTITY]}
        assert "%3A" in reply["url"]
    assert [call[0] for call in installed.reader.calls] == ["a", "b", "a"]
    for name, journal in installed.journals.items():
        assert all(
            call.args[1].project_id == name for call in journal.command.call_args_list
        )
        assert installed.loaders[name].await_count == (2 if name == "a" else 1)


@pytest.mark.parametrize(
    "project,user,status", [("unknown", "alice", 404), ("a", "bob", 403)]
)
def test_acl_precedes_any_export_or_store_reads(installed, project, user, status):
    from datamodel_workflow.corpus.config import CorpusPolicy

    installed.projects["a"] = installed.projects["a"].model_copy(
        update={"corpus_policy": CorpusPolicy(read_user_ids=("alice",))}
    )
    installed.app.dependency_overrides[get_authorized_user] = lambda: {
        "_id": user,
        "permission_level": 1,
    }
    assert link(installed, project).status_code == status
    installed.factory.assert_not_awaited()
    assert installed.reader.calls == []
    for journal in installed.journals.values():
        journal.command.assert_not_awaited()


@pytest.mark.parametrize(
    "failure,status,code",
    [
        ("missing_entity", 404, "not_found"),
        ("pending", 409, "researchspace.export_incomplete"),
        ("broken", 404, "researchspace.link_missing"),
        ("outage", 503, "researchspace.store_unavailable"),
        ("permission", 403, "researchspace.store_read_denied"),
        ("foreign", 404, "not_found"),
        ("revoked", 403, "corpus_read_denied"),
    ],
)
def test_recoverable_failures_and_revocation_are_sanitized(
    installed, failure, status, code
):
    if failure == "pending":
        progress = installed.journals["a"].progress.return_value
        installed.journals["a"].progress.return_value = progress.model_copy(
            update={"state": "pending"}
        )
    if failure == "broken":
        installed.reader.exists = False
    if failure == "outage":
        installed.reader.unavailable = True
    if failure == "permission":
        installed.reader.denied = True
    if failure == "foreign":
        installed.journals["a"].command.side_effect = ResourceNotFound(SECRET)
    if failure == "revoked":
        installed.loaders["a"].side_effect = CorpusReadAccessDenied(SECRET)
    response = link(
        installed, entity="urn:absent" if failure == "missing_entity" else ENTITY
    )
    assert response.status_code == status and response.json()["detail"]["code"] == code
    assert SECRET not in response.text
    if failure in {"missing_entity", "pending", "foreign", "revoked"}:
        assert installed.reader.calls == []


def test_safe_connection_checks_and_truthful_absence(installed):
    endpoint = "/api/projects/a/researchspace/connection"
    for status in ("ready", "permission_denied", "configuration_missing"):
        installed.reader.status = status
        assert installed.client.get(endpoint).json() == {"status": status}
    installed.reader.unavailable = True
    assert installed.client.get(endpoint).json() == {"status": "unavailable"}
    installed.projects["a"] = installed.projects["a"].model_copy(
        update={"researchspace": None}
    )
    assert installed.client.get(endpoint).json() == {"status": "configuration_missing"}
    assert link(installed).status_code == 503
    installed.factory.assert_not_awaited()


@pytest.mark.parametrize(
    "url",
    [
        "https://user:secret@example.org",
        "https://example.org/?token=secret",
        "file:///private",
        "https://example.org/#secret",
        "https://@example.org",
        "https://example.org/?",
        "https://example.org/#",
        "https://exam ple.org",
    ],
)
def test_connection_configuration_cannot_embed_credentials(url):
    with pytest.raises(ValidationError):
        ResearchSpaceConfig(destination_id="store", base_url=url)


def test_authentication_required_before_any_reads(installed):
    installed.app.dependency_overrides.clear()
    assert link(installed).status_code == 401
    installed.factory.assert_not_awaited()
    assert installed.reader.calls == []


def test_link_checks_membership_once_with_accepted_execution_limits(installed):
    service = installed.services["a"]
    executor = Mock(side_effect=service.bounded_executor)
    service.bounded_executor = executor
    assert link(installed).status_code == 200
    installed.loaders["a"].assert_awaited_once()
    executor.assert_called_once()
    record, subject = executor.call_args.args[1]
    assert subject == ENTITY
    assert (
        executor.call_args.kwargs["seconds"]
        == record.validation_contract.policy.max_seconds
    )
