"""Spec: C1-05 requires identical turn binding and HTTP challenges at both doors."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from dmw.api.resources import ApplicationResources
from dmw.api.routes.connectors.source_inputs import source_input_router
from dmw.api.routes.connectors.tool_uploads import tool_upload_router
from dmw.kernel.ids import ConnectorId, TurnId
from dmw.threads.ports import ToolUploadGrant


@pytest.mark.parametrize(
    ("method", "path"), [("GET", "/source/{}/inputs/text"), ("PUT", "/upload/{}/file")]
)
@pytest.mark.parametrize(
    ("authorization", "turn", "accepted"),
    [
        (None, "same", False),
        ("Basic valid", "same", False),
        ("Bearer ", "same", False),
        ("Bearer valid", "malformed", False),
        ("Bearer valid", "other", False),
        ("Bearer valid", "same", True),
        ("bEaReR   valid  ", "same", True),
    ],
)
def test_both_routes_bind_the_bearer_to_its_turn(
    method: str, path: str, authorization: str | None, turn: str, *, accepted: bool
) -> None:
    turn_id, other = TurnId.generate(), TurnId.generate()
    grant = ToolUploadGrant(turn_id=turn_id, connector_id=ConnectorId.generate())
    threads = Mock(
        tool_upload_tokens=SimpleNamespace(
            authenticate=AsyncMock(side_effect=lambda value: grant if value == "valid" else None)
        ),
        ensure_storage_ready=AsyncMock(),
        source_inputs=SimpleNamespace(
            allowed=AsyncMock(),
            page=AsyncMock(return_value=SimpleNamespace(model_dump_json=lambda: '{"units":[]}')),
        ),
        tool_uploads=SimpleNamespace(
            receive=AsyncMock(return_value=SimpleNamespace(sha256="abc", size_bytes=0))
        ),
    )
    app = FastAPI()
    app.include_router(source_input_router("/source"))
    app.include_router(tool_upload_router("/upload"))
    client = TestClient(app)
    client.app_state["application_resources"] = ApplicationResources(
        database_connection=Mock(),
        accounts=Mock(),
        content=Mock(),
        threads=threads,
        knowledge=Mock(),
        session_tokens=Mock(),
    )
    target = {"same": str(turn_id), "other": str(other), "malformed": "bad"}[turn]
    headers = {} if authorization is None else {"Authorization": authorization}
    response = client.request(method, path.format(target), headers=headers)
    assert response.status_code == (200 if accepted else 401)
    if not accepted:
        assert response.content == b""
        assert response.headers["www-authenticate"] == 'Bearer error="invalid_token"'
