"""Proxy ResearchSpace and capture form saves for DMW proposals."""

from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from http.client import HTTPConnection, HTTPException, HTTPSConnection
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import IO
from urllib.parse import parse_qs, quote, unquote, urlsplit
from uuid import uuid4

USER_PREFIX = "http://www.researchspace.org/resource/user/"
USER_QUERY = b"SELECT ?u WHERE { BIND(?__useruri__ AS ?u) }"
HOP_HEADERS = {
    "connection",
    "keep-alive",
    "proxy-authenticate",
    "proxy-authorization",
    "proxy-connection",
    "te",
    "trailer",
    "transfer-encoding",
    "upgrade",
}


@dataclass(frozen=True)
class Config:
    upstream: str
    dmw_url: str
    app_id: str
    issuer: str
    service_token: str = field(repr=False)
    port: int = 8080

    @classmethod
    def from_env(cls) -> Config:
        """Read configuration and the service credential once, before serving."""
        try:
            token = Path(os.environ["SERVICE_TOKEN_FILE"]).read_text(encoding="utf-8").strip()
            config = cls(
                upstream=os.environ.get("UPSTREAM", "http://researchspace:8080").rstrip("/"),
                dmw_url=os.environ["DMW_URL"].rstrip("/"),
                app_id=os.environ["APP_ID"],
                issuer=os.environ["ISSUER"],
                service_token=token,
                port=int(os.environ.get("PORT", "8080")),
            )
            for address in (config.upstream, config.dmw_url):
                parsed = urlsplit(address)
                if (
                    parsed.scheme not in {"http", "https"}
                    or not parsed.hostname
                    or parsed.username is not None
                    or parsed.password is not None
                    or parsed.query
                    or parsed.fragment
                ):
                    raise ValueError("Invalid service URL")
            if not token or not config.app_id or not config.issuer or not 0 < config.port < 65536:
                raise ValueError("Missing configuration")
        except (KeyError, OSError, UnicodeError, ValueError):
            raise SystemExit(
                "Gateway configuration or service token is missing or invalid"
            ) from None
        return config


def end_to_end(headers: Iterable[tuple[str, str]]) -> list[tuple[str, str]]:
    """Remove standard and Connection-nominated hop headers."""
    pairs = list(headers)
    blocked = HOP_HEADERS | {
        name.strip().lower()
        for key, value in pairs
        if key.lower() == "connection"
        for name in value.split(",")
    }
    return [(key, value) for key, value in pairs if key.lower() not in blocked]


def request(
    base: str, method: str, path: str, headers: list[tuple[str, str]], body: bytes | IO[bytes]
) -> tuple[int, list[tuple[str, str]], bytes]:
    """Make one HTTP request, without redirect handling or ambient credentials."""
    parsed = urlsplit(base)
    connection_type = HTTPSConnection if parsed.scheme == "https" else HTTPConnection
    connection = connection_type(parsed.hostname or "", parsed.port, timeout=30)
    try:
        has_host = any(key.lower() == "host" for key, _ in headers)
        connection.putrequest(
            method, parsed.path.rstrip("/") + path, skip_host=has_host, skip_accept_encoding=True
        )
        for key, value in headers:
            connection.putheader(key, value)
        connection.endheaders(body)
        response = connection.getresponse()
        return response.status, response.getheaders(), response.read()
    finally:
        connection.close()


class GatewayServer(ThreadingHTTPServer):
    def __init__(self, address: tuple[str, int], config: Config) -> None:
        self.config = config
        super().__init__(address, Handler)

    def handle_error(self, request: object, client_address: object) -> None:
        # The default traceback can contain request data.
        pass


def resource_target(value: str) -> bool:
    """Only local resource pages may be restored, never another origin or a header."""
    decoded = unquote(value)
    return (
        len(value) <= 2048
        and decoded.startswith("/resource/")
        and not any(ord(char) < 32 or char == "\\" or ord(char) == 127 for char in decoded)
    )


class Handler(BaseHTTPRequestHandler):
    server: GatewayServer

    def __getattr__(self, name: str) -> Callable[[], None]:
        if name.startswith("do_"):
            return self.forward
        raise AttributeError(name)

    def log_message(self, *_args: object) -> None:
        pass

    def read_body(self, output: IO[bytes]) -> int:
        """Decode request framing before forwarding end-to-end headers."""
        encodings = self.headers.get_all("Transfer-Encoding", [])
        lengths = self.headers.get_all("Content-Length", [])
        if encodings:
            if lengths or ",".join(encodings).strip().lower() != "chunked":
                raise ValueError("Invalid request framing")
            total = 0
            while True:
                line = self.rfile.readline(65537)
                if len(line) > 65536 or not line.endswith(b"\r\n"):
                    raise ValueError("Invalid chunk size")
                size = int(line.split(b";", 1)[0].strip(), 16)
                if size < 0:
                    raise ValueError("Invalid chunk size")
                if size == 0:
                    while True:
                        trailer = self.rfile.readline(65537)
                        if trailer == b"\r\n":
                            return total
                        if len(trailer) > 65536 or not trailer.endswith(b"\r\n"):
                            raise ValueError("Invalid trailer")
                self.copy_body(output, size)
                if self.rfile.read(2) != b"\r\n":
                    raise ValueError("Incomplete chunk")
                total += size
        if len(lengths) > 1:
            raise ValueError("Repeated Content-Length")
        length = int(lengths[0]) if lengths else 0
        if length < 0:
            raise ValueError("Invalid Content-Length")
        self.copy_body(output, length)
        return length

    def copy_body(self, output: IO[bytes], length: int) -> None:
        while length:
            chunk = self.rfile.read(min(length, 64 * 1024))
            if not chunk:
                raise ValueError("Incomplete body")
            output.write(chunk)
            length -= len(chunk)

    def reply(self, status: int, headers: list[tuple[str, str]], body: bytes) -> None:
        self.send_response_only(status)
        forwarded = end_to_end(headers)
        has_length = any(key.lower() == "content-length" for key, _ in forwarded)
        for key, value in forwarded:
            self.send_header(key, value)
        if not has_length and status not in {204, 304} and status >= 200:
            self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def problem(self, status: int, detail: str) -> None:
        body = json.dumps({"type": "about:blank", "status": status, "detail": detail}).encode()
        self.reply(status, [("Content-Type", "application/problem+json")], body)

    def actor(self) -> str | None:
        headers = [
            ("Content-Type", "application/sparql-query"),
            ("Accept", "application/sparql-results+json"),
            ("Content-Length", str(len(USER_QUERY))),
        ]
        headers.extend(("Cookie", cookie) for cookie in self.headers.get_all("Cookie", []))
        try:
            status, _, body = request(
                self.server.config.upstream, "POST", "/sparql", headers, USER_QUERY
            )
            if not 200 <= status < 300:
                return None
            result = json.loads(body)
            bindings = result["results"]["bindings"]
            if not isinstance(bindings, list) or len(bindings) != 1:
                return None
            binding = bindings[0]["u"]
            uri = binding["value"]
            if (
                binding["type"] != "uri"
                or not isinstance(uri, str)
                or not uri.startswith(USER_PREFIX)
            ):
                return None
            subject = uri[len(USER_PREFIX) :]
            if subject == "anonymous" or not re.fullmatch(r"[A-Za-z0-9_-]{8,200}", subject):
                return None
            return subject
        except (OSError, HTTPException, ValueError, KeyError, TypeError, RecursionError):
            return None

    def save(self, body: bytes) -> None:
        try:
            updates = json.loads(body)
            if (
                not isinstance(updates, list)
                or not 1 <= len(updates) <= 200
                or any(
                    not isinstance(update, str) or len(update.encode("utf-8")) > 1024 * 1024
                    for update in updates
                )
            ):
                raise ValueError("Invalid updates")
        except (ValueError, UnicodeError, RecursionError):
            self.problem(400, "Expected 1 to 200 SPARQL update strings, each at most 1 MiB")
            return
        subject = self.actor()
        if subject is None:
            self.problem(401, "A ResearchSpace session is required")
            return
        config = self.server.config
        query = parse_qs(urlsplit(self.path).query, keep_blank_values=True)
        capture = {
            "schema": "dmw-companion-capture/1",
            "capture_id": str(uuid4()),
            "actor": {"issuer": config.issuer, "subject": subject},
            "captured_at": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
            "marker_graph": query["graph"][0] if "graph" in query else None,
            "repository": query.get("repository", ["default"])[0],
            "updates": updates,
            "software": "dmw-rs-gateway/1",
            "page": self.headers.get("Referer"),
        }
        encoded = json.dumps(capture, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        headers = [
            ("Authorization", "Bearer " + config.service_token),
            ("Content-Type", "application/json"),
            ("Accept", "application/json"),
            ("Content-Length", str(len(encoded))),
        ]
        path = "/api/companion-apps/" + quote(config.app_id, safe="") + "/captures"
        for attempt in range(3):
            try:
                status, response_headers, response_body = request(
                    config.dmw_url, "POST", path, headers, encoded
                )
                if 200 <= status < 300 or 400 <= status < 500:
                    self.reply(200 if status < 300 else status, response_headers, response_body)
                    return
                if status < 500:
                    break
            except (OSError, HTTPException):
                pass
            if attempt < 2:
                time.sleep(0.1 * (attempt + 1))
        self.problem(503, "DMW could not record the save; try again later")

    def forward(self) -> None:
        # Spill large proxy bodies to disk to fit the container's memory limit.
        with tempfile.SpooledTemporaryFile(max_size=1024 * 1024) as body:
            self.forward_body(body)

    def login_return(self, status: int, headers: list[tuple[str, str]]) -> list[tuple[str, str]]:
        if self.command != "GET" or status not in {302, 303}:
            return headers
        location = next((value for key, value in headers if key.lower() == "location"), "")
        target = urlsplit(location)
        incoming = urlsplit(self.path)
        callback = incoming.path == "/sso/callback"
        query = parse_qs(incoming.query if callback else target.query)
        states = query.get("state", [])
        if len(states) != 1 or not states[0]:
            return headers
        name = "dmw_rs_return_" + hashlib.sha256(states[0].encode()).hexdigest()[:32]
        cookie: SimpleCookie[str] = SimpleCookie()
        if callback:
            try:
                cookie.load("; ".join(self.headers.get_all("Cookie", [])))
            except CookieError:
                return headers
            saved = cookie.get(name)
            if saved is None:
                return headers
            original = unquote(saved.value)
            # An error callback must retain the upstream result. The OIDC client
            # validates state/code and establishes the session before redirecting.
            if (
                "code" in query
                and "error" not in query
                and (target.path == "/" or target.path.startswith("/resource/"))
                and resource_target(original)
            ):
                headers = [
                    (key, original if key.lower() == "location" else value)
                    for key, value in headers
                ]
            cookie = SimpleCookie()
            cookie[name] = ""
            cookie[name]["max-age"] = 0
        elif target.path == "/oauth2/auth" and resource_target(self.path):
            cookie[name] = quote(self.path, safe="")
            cookie[name]["max-age"] = 600
        else:
            return headers
        cookie[name]["path"] = "/sso/callback"
        cookie[name]["httponly"] = True
        cookie[name]["samesite"] = "Lax"
        headers.append(("Set-Cookie", cookie[name].OutputString()))
        return headers

    def forward_body(self, body: IO[bytes]) -> None:
        try:
            length = self.read_body(body)
            body.seek(0)
        except (OSError, ValueError):
            self.problem(400, "Invalid request body framing")
            return
        if self.command == "POST" and urlsplit(self.path).path.endswith("/form-persistence/sparql"):
            self.save(body.read())
            return
        headers = end_to_end(self.headers.items())
        headers = [(key, value) for key, value in headers if key.lower() != "content-length"]
        if length or "Content-Length" in self.headers or "Transfer-Encoding" in self.headers:
            headers.append(("Content-Length", str(length)))
        try:
            status, response_headers, response_body = request(
                self.server.config.upstream, self.command, self.path, headers, body
            )
            self.reply(status, self.login_return(status, response_headers), response_body)
        except (OSError, HTTPException):
            self.problem(503, "ResearchSpace is unavailable")


def main() -> None:
    config = Config.from_env()
    with GatewayServer(("0.0.0.0", config.port), config) as server:
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
