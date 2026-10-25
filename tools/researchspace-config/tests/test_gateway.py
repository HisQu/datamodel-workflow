"""Exercise the gateway against fictional HTTP services."""

from __future__ import annotations

import importlib.util
import json
import sys
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import ModuleType
from typing import TYPE_CHECKING, NamedTuple
from uuid import UUID

import pytest

if TYPE_CHECKING:
    from stack.gateway import GatewayServer


def load_gateway() -> ModuleType:
    path = Path(__file__).parents[1] / "stack" / "gateway.py"
    spec = importlib.util.spec_from_file_location("rs_gateway", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


gateway = load_gateway()
FICTIONAL_CREDENTIAL = "fictional-gateway-credential"
SUBJECT = "fictional_historian_123"
UPDATES = ['INSERT DATA { <urn:fictional:s> <urn:fictional:p> "example" }']
SAVE_PATH = "/app/rest/form-persistence/sparql"


class SeenRequest(NamedTuple):
    method: str
    path: str
    headers: list[tuple[str, str]]
    body: bytes

    def header(self, name: str) -> str | None:
        return next((value for key, value in self.headers if key.lower() == name.lower()), None)


@dataclass
class State:
    rs_requests: list[SeenRequest] = field(default_factory=list)
    captures: list[SeenRequest] = field(default_factory=list)
    actor_status: int = 200
    actor_body: bytes = field(
        default_factory=lambda: json.dumps(
            {
                "results": {
                    "bindings": [{"u": {"type": "uri", "value": gateway.USER_PREFIX + SUBJECT}}]
                }
            }
        ).encode()
    )
    dmw_statuses: list[int] = field(default_factory=lambda: [202])
    dmw_body: bytes = b'{"proposal_id":"fictional-proposal","state":"recorded"}'
    rs_location: str = "/fictional-login?next=%2Fpage"


@contextmanager
def serving[ServerT: ThreadingHTTPServer](server: ServerT) -> Iterator[ServerT]:
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
    thread.start()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
        assert not thread.is_alive()


def handlers(state: State) -> tuple[type[BaseHTTPRequestHandler], type[BaseHTTPRequestHandler]]:
    class QuietHandler(BaseHTTPRequestHandler):
        def log_message(self, *_args: object) -> None:
            pass

        def seen(self) -> SeenRequest:
            body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
            return SeenRequest(self.command, self.path, list(self.headers.items()), body)

        def reply(self, status: int, body: bytes) -> None:
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    class ResearchSpace(QuietHandler):
        def do_GET(self) -> None:
            state.rs_requests.append(self.seen())
            self.send_response(302)
            self.send_header("Location", state.rs_location)
            self.send_header("Set-Cookie", "fictional-a=one; HttpOnly")
            self.send_header("Set-Cookie", "fictional-b=two; Path=/")
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Connection", "close, X-Hop-Response")
            self.send_header("X-Hop-Response", "discard")
            self.send_header("Content-Length", "8")
            self.end_headers()
            self.wfile.write(b"redirect")

        def do_POST(self) -> None:
            seen = self.seen()
            state.rs_requests.append(seen)
            if self.path == "/sparql":
                self.reply(state.actor_status, state.actor_body)
            else:
                self.reply(200, b"unexpected save")

        def do_PATCH(self) -> None:
            state.rs_requests.append(self.seen())
            self.reply(201, b"patched")

    class DMW(QuietHandler):
        def do_POST(self) -> None:
            state.captures.append(self.seen())
            status = state.dmw_statuses[min(len(state.captures) - 1, len(state.dmw_statuses) - 1)]
            self.reply(status, state.dmw_body)

    return ResearchSpace, DMW


@dataclass
class Rig:
    state: State
    server: GatewayServer

    def request(
        self,
        method: str = "POST",
        path: str = SAVE_PATH,
        body: bytes | None = None,
        headers: dict[str, str] | None = None,
        *,
        chunked: bool = False,
    ) -> tuple[int, list[tuple[str, str]], bytes]:
        connection = HTTPConnection("127.0.0.1", self.server.server_port, timeout=10)
        try:
            request_body = json.dumps(UPDATES).encode() if body is None else body
            connection.request(
                method,
                path,
                [request_body] if chunked else request_body,
                headers or {"Cookie": "fictional-session=valid"},
                encode_chunked=chunked,
            )
            response = connection.getresponse()
            return response.status, response.getheaders(), response.read()
        finally:
            connection.close()


@pytest.fixture
def rig() -> Iterator[Rig]:
    state = State()
    rs_handler, dmw_handler = handlers(state)
    with (
        serving(ThreadingHTTPServer(("127.0.0.1", 0), rs_handler)) as rs,
        serving(ThreadingHTTPServer(("127.0.0.1", 0), dmw_handler)) as dmw,
    ):
        config = gateway.Config(
            upstream=f"http://127.0.0.1:{rs.server_port}",
            dmw_url=f"http://127.0.0.1:{dmw.server_port}",
            app_id="fictional-rs",
            issuer="https://fictional.example/issuer",
            service_token=FICTIONAL_CREDENTIAL,
        )
        with serving(gateway.GatewayServer(("127.0.0.1", 0), config)) as server:
            yield Rig(state, server)


def test_get_preserves_redirect_cookies_and_request_headers(rig: Rig) -> None:
    status, headers, body = rig.request(
        "GET",
        "/page?fictional=one%20two",
        b"",
        {
            "Host": "fictional.example:10217",
            "Cookie": "fictional-session=valid",
            "Connection": "close, X-Hop-Request",
            "X-Hop-Request": "discard",
        },
    )
    assert status == 302
    assert body == b"redirect"
    assert [value for key, value in headers if key.lower() == "set-cookie"] == [
        "fictional-a=one; HttpOnly",
        "fictional-b=two; Path=/",
    ]
    assert dict(headers)["Location"] == "/fictional-login?next=%2Fpage"
    assert dict(headers)["Content-Type"] == "text/plain; charset=utf-8"
    assert not any(key.lower() in {"connection", "x-hop-response"} for key, _ in headers)
    assert len(rig.state.rs_requests) == 1
    seen = rig.state.rs_requests[0]
    assert seen.path == "/page?fictional=one%20two"
    assert seen.header("Host") == "fictional.example:10217"
    assert seen.header("Cookie") == "fictional-session=valid"
    assert seen.header("X-Hop-Request") is None


@pytest.mark.parametrize("chunked", [False, True])
def test_other_method_and_body_pass_through(rig: Rig, chunked: bool) -> None:
    body = b"fictional bytes\x00\xff"
    status, _, response = rig.request("PATCH", "/resource?x=1", body, chunked=chunked)
    assert (status, response) == (201, b"patched")
    assert rig.state.rs_requests[0].body == body
    assert rig.state.rs_requests[0].method == "PATCH"
    assert not rig.state.captures


def test_proxy_accepts_100_mib_body(rig: Rig) -> None:
    body = b"x" * (100 * 1024 * 1024)
    assert rig.request("PATCH", "/large-fictional-body", body)[0] == 201
    assert rig.state.rs_requests[0].body == body


def test_save_captures_server_actor_and_returns_dmw_body(rig: Rig) -> None:
    updates = [*UPDATES, '# {"actor":{"subject":"forged-user"},"user":"forged-user"}']
    status, _, body = rig.request(
        path=SAVE_PATH + "?repository=fictional-repo&graph=urn%3Afictional%3Aversion",
        body=json.dumps(updates).encode(),
        headers={
            "Cookie": "fictional-session=valid",
            "X-User": "forged-user",
            "Authorization": "Bearer fictional-browser-credential",
            "Referer": "https://fictional.example/editor",
        },
    )
    assert (status, body) == (200, rig.state.dmw_body)
    assert len(rig.state.captures) == 1
    seen = rig.state.captures[0]
    assert seen.path == "/api/companion-apps/fictional-rs/captures"
    assert seen.header("Authorization") == "Bearer " + FICTIONAL_CREDENTIAL
    assert seen.header("Cookie") is None
    capture = json.loads(seen.body)
    assert UUID(capture.pop("capture_id")).version == 4
    captured_at = capture.pop("captured_at")
    assert captured_at.endswith("Z")
    assert datetime.fromisoformat(captured_at).utcoffset() is not None
    assert capture == {
        "schema": "dmw-companion-capture/1",
        "actor": {"issuer": "https://fictional.example/issuer", "subject": SUBJECT},
        "marker_graph": "urn:fictional:version",
        "repository": "fictional-repo",
        "updates": updates,
        "software": "dmw-rs-gateway/1",
        "page": "https://fictional.example/editor",
    }
    assert len(rig.state.rs_requests) == 1
    identity = rig.state.rs_requests[0]
    assert identity.path == "/sparql"
    assert identity.body == gateway.USER_QUERY
    assert identity.header("Cookie") == "fictional-session=valid"
    assert identity.header("Content-Type") == "application/sparql-query"
    assert identity.header("Accept") == "application/sparql-results+json"
    assert identity.header("X-User") is None
    assert identity.header("Authorization") is None


def test_optional_capture_fields_default(rig: Rig) -> None:
    assert rig.request()[0] == 200
    capture = json.loads(rig.state.captures[0].body)
    assert capture["repository"] == "default"
    assert capture["marker_graph"] is None
    assert capture["page"] is None


@pytest.mark.parametrize("status", [302, 401, 403, 500])
def test_identity_failure_does_not_capture(rig: Rig, status: int) -> None:
    rig.state.actor_status = status
    assert rig.request()[0] == 401
    assert not rig.state.captures
    assert [request.path for request in rig.state.rs_requests] == ["/sparql"]


@pytest.mark.parametrize(
    "body",
    [
        b"not json",
        b'{"results":{"bindings":[]}}',
        b'{"results":{"bindings":[{"u":{"type":"uri","value":"urn:anonymous"}}]}}',
        json.dumps(
            {
                "results": {
                    "bindings": [{"u": {"type": "uri", "value": gateway.USER_PREFIX + "anonymous"}}]
                }
            }
        ).encode(),
        json.dumps(
            {"results": {"bindings": [{"u": {"type": "literal", "value": SUBJECT}}]}}
        ).encode(),
        json.dumps(
            {
                "results": {
                    "bindings": [{"u": {"type": "uri", "value": gateway.USER_PREFIX + "bad!"}}]
                }
            }
        ).encode(),
        b'{"results":{"bindings":[{},{}]}}',
        b"null",
    ],
)
def test_anonymous_or_invalid_identity_does_not_capture(rig: Rig, body: bytes) -> None:
    rig.state.actor_body = body
    assert rig.request()[0] == 401
    assert not rig.state.captures


@pytest.mark.parametrize(
    "body",
    [
        b"not json",
        b"[]",
        b'["valid",4]',
        b'{"actor":"forged-user","updates":["valid"]}',
        json.dumps(["x"] * 201).encode(),
        json.dumps(["x" * (1024 * 1024 + 1)]).encode(),
        b'["\\ud800"]',
    ],
    ids=["bad-json", "empty", "not-string", "forged-object", "too-many", "too-large", "surrogate"],
)
def test_malformed_save_sends_nothing_on(rig: Rig, body: bytes) -> None:
    status, headers, response = rig.request(body=body)
    assert status == 400
    assert dict(headers)["Content-Type"] == "application/problem+json"
    assert json.loads(response)["status"] == 400
    assert not rig.state.rs_requests
    assert not rig.state.captures


def test_dmw_422_passes_through(rig: Rig) -> None:
    rig.state.dmw_statuses = [422]
    rig.state.dmw_body = b'{"detail":"fictional unsupported edit"}'
    status, _, body = rig.request()
    assert (status, body) == (422, rig.state.dmw_body)
    assert len(rig.state.captures) == 1


def test_dmw_retry_reuses_identical_capture_bytes(rig: Rig) -> None:
    rig.state.dmw_statuses = [503, 503, 202]
    assert rig.request()[0] == 200
    assert len(rig.state.captures) == 3
    assert len({seen.body for seen in rig.state.captures}) == 1
    assert len({json.loads(seen.body)["capture_id"] for seen in rig.state.captures}) == 1
    assert len(rig.state.rs_requests) == 1


def test_dmw_unavailable_after_retries(rig: Rig) -> None:
    rig.state.dmw_statuses = [503]
    status, _, body = rig.request()
    assert status == 503
    assert json.loads(body)["status"] == 503
    assert len(rig.state.captures) == 3


def test_dmw_connection_refused(rig: Rig) -> None:
    # Reserve a port without listening, so no unrelated process can claim it.
    with ThreadingHTTPServer(
        ("127.0.0.1", 0), BaseHTTPRequestHandler, bind_and_activate=False
    ) as down:
        down.server_bind()
        original = rig.server.config
        rig.server.config = gateway.Config(
            original.upstream,
            f"http://127.0.0.1:{down.server_port}",
            original.app_id,
            original.issuer,
            FICTIONAL_CREDENTIAL,
        )
        status, _, body = rig.request()
    assert status == 503
    assert json.loads(body)["status"] == 503
    assert not rig.state.captures


def test_startup_reads_fictional_token_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fixture = tmp_path / "fictional-credential.txt"
    fixture.write_text("  " + FICTIONAL_CREDENTIAL + "\n", encoding="utf-8")
    for name in ("UPSTREAM", "PORT"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("DMW_URL", "http://fictional.example")
    monkeypatch.setenv("APP_ID", "fictional-rs")
    monkeypatch.setenv("ISSUER", "https://fictional.example/issuer")
    monkeypatch.setenv("SERVICE_TOKEN_FILE", str(fixture))
    config = gateway.Config.from_env()
    fixture.unlink()
    assert config.service_token == FICTIONAL_CREDENTIAL
    assert config.upstream == "http://researchspace:8080"
    assert config.port == 8080
    assert FICTIONAL_CREDENTIAL not in repr(config)
    with pytest.raises(SystemExit, match="missing or invalid"):
        gateway.Config.from_env()
