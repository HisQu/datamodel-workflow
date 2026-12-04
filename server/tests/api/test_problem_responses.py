"""Every failure leaves the API as problem details, correlated with its log lines (NFR-5)."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from fastapi.responses import StreamingResponse
from fastapi.testclient import TestClient

from dmw.api.application import create_app
from dmw.api.problem_responses import PROBLEM_JSON_MEDIA_TYPE
from dmw.api.request_ids import REQUEST_ID_HEADER
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import INTERNAL_ERROR_MESSAGE, DmwError
from dmw.kernel.ids import RequestId

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Iterator

    from fastapi import FastAPI

    from dmw.kernel.config import DmwSettings
    from tests.support import JsonLogCapture

LEAKED_INTERNAL_TEXT = "fictional internal detail that must stay in the logs"


async def _raise_dmw_error() -> None:
    raise DmwError(
        ErrorCode.ILLEGAL_STATE_TRANSITION,
        "Fictional change set cannot be merged while open.",
        details={"state": "open"},
    )


async def _raise_unexpected_error() -> None:
    raise RuntimeError(LEAKED_INTERNAL_TEXT)


async def _validated(count: int) -> dict[str, int]:
    return {"count": count}


async def _fail_while_streaming() -> StreamingResponse:
    async def chunks() -> AsyncIterator[bytes]:
        yield b"first chunk"
        raise RuntimeError(LEAKED_INTERNAL_TEXT)

    return StreamingResponse(chunks())


@pytest.fixture
def application(unreachable_mongo_settings: DmwSettings) -> FastAPI:
    application = create_app(unreachable_mongo_settings)
    application.add_api_route("/fictional/dmw-error", _raise_dmw_error)
    application.add_api_route("/fictional/unexpected-error", _raise_unexpected_error)
    application.add_api_route("/fictional/validated", _validated)
    application.add_api_route("/fictional/streaming-failure", _fail_while_streaming)
    return application


@pytest.fixture
def client(application: FastAPI) -> Iterator[TestClient]:
    with TestClient(application) as client:
        yield client


def _assert_problem(response_body: object, *, status: int, code: str, path: str) -> None:
    assert isinstance(response_body, dict)
    assert response_body["status"] == status
    assert response_body["code"] == code
    assert response_body["type"] == f"urn:dmw:error:{code}"
    assert response_body["instance"] == path


def test_dmw_error_keeps_its_code_status_and_details(client: TestClient) -> None:
    response = client.get("/fictional/dmw-error")

    assert response.status_code == 409
    assert response.headers["content-type"] == PROBLEM_JSON_MEDIA_TYPE
    body = response.json()
    _assert_problem(body, status=409, code="illegal_state_transition", path="/fictional/dmw-error")
    assert body["detail"] == "Fictional change set cannot be merged while open."
    assert body["details"] == {"state": "open"}
    assert body["request_id"] == response.headers[REQUEST_ID_HEADER]


def test_unknown_exception_is_500_problem_and_logged_with_traceback(
    client: TestClient, json_logs: JsonLogCapture
) -> None:
    response = client.get("/fictional/unexpected-error")

    assert response.status_code == 500
    assert response.headers["content-type"] == PROBLEM_JSON_MEDIA_TYPE
    body = response.json()
    _assert_problem(body, status=500, code="internal_error", path="/fictional/unexpected-error")
    assert body["detail"] == INTERNAL_ERROR_MESSAGE
    assert LEAKED_INTERNAL_TEXT not in response.text
    request_id = RequestId.parse(body["request_id"])
    assert response.headers[REQUEST_ID_HEADER] == str(request_id)

    (error_entry,) = json_logs.entries_at_level("error")
    assert error_entry["request_id"] == str(request_id)
    exception_text = error_entry["exception"]
    assert isinstance(exception_text, str)
    assert f"RuntimeError: {LEAKED_INTERNAL_TEXT}" in exception_text
    assert "_raise_unexpected_error" in exception_text, "the original traceback is kept"


def test_request_validation_failure_is_422_problem_without_echoing_input(
    client: TestClient,
) -> None:
    response = client.get("/fictional/validated", params={"count": "fictional-not-a-number"})

    assert response.status_code == 422
    body = response.json()
    _assert_problem(body, status=422, code="request_validation_failed", path="/fictional/validated")
    problems = body["details"]["problems"]
    assert [problem["location"] for problem in problems] == [["query", "count"]]
    assert "fictional-not-a-number" not in response.text


def test_unknown_route_is_404_problem(client: TestClient) -> None:
    response = client.get("/fictional/no-such-route")

    assert response.status_code == 404
    _assert_problem(
        response.json(), status=404, code="route_not_found", path="/fictional/no-such-route"
    )


def test_wrong_method_is_405_problem_with_allow_header(client: TestClient) -> None:
    response = client.post("/api/health/live")

    assert response.status_code == 405
    _assert_problem(response.json(), status=405, code="method_not_allowed", path="/api/health/live")
    assert response.headers["allow"] == "GET"


def test_failure_after_response_started_is_logged_and_re_raised(
    client: TestClient, json_logs: JsonLogCapture
) -> None:
    with pytest.raises(RuntimeError, match=LEAKED_INTERNAL_TEXT):
        client.get("/fictional/streaming-failure")

    (error_entry,) = json_logs.entries_at_level("error")
    assert error_entry["message"] == "Request failed after its response started"
    assert f"RuntimeError: {LEAKED_INTERNAL_TEXT}" in str(error_entry["exception"])


def test_every_request_gets_a_new_request_id_and_one_log_line(
    client: TestClient, json_logs: JsonLogCapture
) -> None:
    first = client.get("/api/health/live", headers={REQUEST_ID_HEADER: "client-chosen-value"})
    second = client.get("/api/health/live")

    first_request_id = RequestId.parse(first.headers[REQUEST_ID_HEADER])
    second_request_id = RequestId.parse(second.headers[REQUEST_ID_HEADER])
    assert first_request_id != second_request_id
    request_lines = [
        entry for entry in json_logs.entries() if entry["message"] == "Request completed"
    ]
    assert [entry["request_id"] for entry in request_lines] == [
        str(first_request_id),
        str(second_request_id),
    ]
    fields = request_lines[0]["fields"]
    assert isinstance(fields, dict)
    assert (fields["method"], fields["path"], fields["status"]) == ("GET", "/api/health/live", 200)
    assert isinstance(fields["duration_milliseconds"], float)
