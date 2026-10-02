"""Protected downloads and explicit destination write authorization."""

from datamodel_workflow.runtime.bounded_execution import run_bounded

from unittest.mock import AsyncMock, MagicMock, Mock

from fastapi import FastAPI
import httpx
import pytest

from datamodel_workflow.http_transport.auth_dependencies import get_authorized_user
from datamodel_workflow.runtime.settings.application import load_application_settings
from datamodel_workflow.export.config import (
    ExportConfig,
    ExportTarget,
    GraphStoreConfig,
)
from datamodel_workflow.export.errors import ExportWriteDenied
from datamodel_workflow.export.service import ExportService
from datamodel_workflow.runtime.settings.application import (
    capture_application_environment,
)
from datamodel_workflow.routes.extraction_exports import create_extraction_export_router
from datamodel_workflow.routes.thread_contracts import thread_scope_dependency
from datamodel_workflow.runtime.exports import export_service
from datamodel_workflow.core.scopes import ThreadScope
from tests.support.export import Loader, accepted, reference


def mount(service):
    state = {"user": {"_id": "alice"}}
    app = FastAPI()
    app.dependency_overrides[get_authorized_user] = lambda: state["user"]
    app.include_router(
        create_extraction_export_router(
            scope=thread_scope_dependency(project_id="engineering"),
            service_factory=AsyncMock(return_value=service),
            check_branch=AsyncMock(),
        ),
        prefix="/exports",
    )
    return app, state


def test_named_export_token_rotation_and_invalid_headers_preserve_authorization(
    monkeypatch,
):
    target = ExportTarget(
        destination_id="store",
        transport=GraphStoreConfig(
            "isolated-instance", "http://127.0.0.1/data", "http://127.0.0.1/query"
        ),
        writer_ids=("alice",),
        bearer_token_env="SYNTHETIC_STORE_TOKEN",
    )
    environment = {"SYNTHETIC_STORE_TOKEN": "first-synthetic-token"}
    transport = Mock()
    monkeypatch.setattr(
        "datamodel_workflow.runtime.exports.GraphStoreDestination", transport
    )
    service = export_service(
        MagicMock(),
        project_id="engineering",
        config=lambda: ExportConfig(destinations=(target,)),
        check_sources=AsyncMock(),
        environ=environment,
    )
    scope = ThreadScope(project_id="engineering", owner_id="alice")
    service.destination("store", scope)
    assert transport.call_args.kwargs["headers"] == {
        "Authorization": "Bearer first-synthetic-token"
    }
    environment["SYNTHETIC_STORE_TOKEN"] = "rotated-synthetic-token"
    service.destination("store", scope)
    assert transport.call_args.kwargs["headers"] == {
        "Authorization": "Bearer rotated-synthetic-token"
    }
    for invalid in ("", "broken\rheader", "broken\nheader"):
        environment["SYNTHETIC_STORE_TOKEN"] = invalid
        with pytest.raises(ExportWriteDenied):
            service.destination("store", scope)
    assert transport.call_count == 2


@pytest.mark.asyncio
async def test_configured_writer_denial_precedes_loader_or_network(monkeypatch):
    policy = ExportConfig(
        destinations=(
            ExportTarget(
                destination_id="local-store",
                transport=GraphStoreConfig(
                    "isolated-instance",
                    "http://127.0.0.1/data",
                    "http://127.0.0.1/query",
                ),
                writer_ids=("bob",),
            ),
        )
    )
    transport = Mock(
        side_effect=AssertionError("unauthorized writer created transport")
    )
    monkeypatch.setattr(
        "datamodel_workflow.runtime.exports.GraphStoreDestination", transport
    )
    service = export_service(
        MagicMock(),
        project_id="engineering",
        config=lambda: policy,
        check_sources=AsyncMock(),
        environ={},
    )
    service.load_accepted = AsyncMock(
        side_effect=AssertionError("unauthorized writer loaded accepted data")
    )
    app, state = mount(service)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post(
            "/exports",
            json={
                "operation_id": "export-op",
                "destination_id": "local-store",
                "selection": reference(accepted()).model_dump(mode="json"),
            },
        )
        assert response.status_code == 403
        assert response.json()["detail"]["code"] == "export_write_denied"
        service.load_accepted.assert_not_awaited()
        transport.assert_not_called()
        state["user"] = {}
        assert (
            await client.post(
                "/exports",
                json={
                    "operation_id": "export-op",
                    "destination_id": "local-store",
                    "selection": reference(accepted()).model_dump(mode="json"),
                },
            )
        ).status_code == 401


@pytest.mark.asyncio
async def test_owned_download_needs_no_store_and_foreign_owner_cannot_read():
    record = accepted()
    destination = Mock(
        side_effect=AssertionError("file download contacted destination")
    )
    service = ExportService(
        None,
        load_accepted=Loader(record),
        destination=destination,
        bounded_executor=run_bounded,
    )
    app, state = mount(service)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post(
            "/exports/download", json=reference(record).model_dump(mode="json")
        )
        assert response.status_code == 200
        assert response.headers["content-type"] == "application/zip"
        assert response.headers["cache-control"] == "private, no-store"
        assert response.content.startswith(b"PK")
        state["user"] = {"_id": "bob"}
        forbidden = await client.post(
            "/exports/download", json=reference(record).model_dump(mode="json")
        )
        assert forbidden.status_code == 404
        destination.assert_not_called()


def test_yaml_configuration_is_explicit_nonsecret_and_denies_writes_by_default(
    tmp_path,
):
    assert load_application_settings(environ={}).exports.destinations == ()
    config = tmp_path / "deployment.yml"
    config.write_text(
        "exports:\n  destinations:\n    - destination_id: store\n"
        "      transport:\n        deployment_id: isolated-instance\n        data_url: http://127.0.0.1/data\n"
        "        query_url: http://127.0.0.1/query\n      writer_ids: [alice]\n"
        "      bearer_token_env: SYNTHETIC_STORE_TOKEN\n",
        encoding="utf-8",
    )
    settings = load_application_settings(
        environ={"SYNTHETIC_STORE_TOKEN": "synthetic-secret"}, config_files=[config]
    )
    target = settings.exports.destinations[0]
    assert target.writer_ids == ("alice",)
    assert target.bearer_token_env == "SYNTHETIC_STORE_TOKEN"
    assert "synthetic-secret" not in settings.model_dump_json()
    assert target.model_copy(update={"writer_ids": ()}).writer_ids == ()


@pytest.mark.asyncio
async def test_application_export_resolves_explicit_runtime_token_outside_settings_snapshot(
    monkeypatch,
):
    from datamodel_workflow import app as application

    token_name = "SYNTHETIC_STORE_TOKEN"
    token = "synthetic-runtime-secret"
    monkeypatch.setenv(token_name, token)
    assert token_name not in capture_application_environment()
    assert token_name not in application.application_environment
    policy = ExportConfig(
        destinations=(
            ExportTarget(
                destination_id="local-store",
                transport=GraphStoreConfig(
                    "isolated-instance",
                    "http://127.0.0.1/data",
                    "http://127.0.0.1/query",
                ),
                writer_ids=("alice",),
                bearer_token_env=token_name,
            ),
        )
    )
    assert token not in policy.model_dump_json()
    monkeypatch.setattr(application, "get_db", AsyncMock(return_value=MagicMock()))
    monkeypatch.setattr(application, "_current_export_config", lambda: policy)
    transport = Mock()
    monkeypatch.setattr(
        "datamodel_workflow.runtime.exports.GraphStoreDestination", transport
    )

    service = await application._export_service()
    sink = service.destination(
        "local-store",
        ThreadScope(
            project_id=application.application_settings.project.project_id,
            owner_id="alice",
        ),
    )
    assert sink is transport.return_value
    transport.assert_called_once_with(
        policy.destinations[0].transport,
        headers={"Authorization": "Bearer " + token},
        bounded_executor=run_bounded,
    )
