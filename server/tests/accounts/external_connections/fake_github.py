"""A fake GitHub on a local port, for external connection tests (ADR-0035). No real GitHub
call is ever made. Everything here is fictional: accounts, repositories, keys and tokens.

It speaks what DMW's GitHub App adapter uses, and checks it the way GitHub does:

- the authorization code flow with PKCE (S256), codes used once, user tokens that expire
  and refresh tokens that rotate (the old one is refused afterwards);
- the App's RS256 JWT, verified with the App's public key, for installation lookups and
  installation tokens minted for exactly the requested repository IDs, each by the
  installation (one per account or organisation) that covers them;
- the REST reads (`/user`, `/repos/...`) as an anonymous caller or a user sees them;
- Git smart HTTP through `git http-backend`, which needs Basic auth with
  `x-access-token` and an installation token minted for that very repository.

Every request is recorded with its path and `Authorization` header, so tests can prove
where a token went and where it did not.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import secrets
import shutil
import subprocess
import threading
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import TYPE_CHECKING, Final, override
from urllib.parse import parse_qs, urlsplit

from joserfc import jwt
from joserfc.errors import JoseError
from joserfc.jwk import RSAKey

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

GIT: Final = shutil.which("git") or "git"
INSTALLATION_ID: Final = 7001
SECOND_INSTALLATION_ID: Final = 7002
"""The App installed by another account or organisation (#227)."""
USER_ID: Final = 4711
USER_LOGIN: Final = "fictional-octo"
APP_SLUG: Final = "dmw-fictional"


def _now() -> datetime:
    return datetime.now(UTC)


@dataclass
class FakeRepository:
    repository_id: int
    full_name: str
    private: bool
    installed: bool
    path: Path
    installation_id: int


@dataclass
class RecordedRequest:
    method: str
    path: str
    authorization: str | None


@dataclass
class _UserGrant:
    access_token: str
    access_expires_at: datetime
    refresh_token: str


@dataclass
class _InstallationToken:
    repository_ids: frozenset[int]
    permissions: dict[str, str]
    expires_at: datetime


@dataclass
class FakeGitHub:
    root: Path
    app_id: str
    client_id: str
    client_secret: str
    app_key: RSAKey
    user_token_lifetime_seconds: int = 8 * 3600
    repositories: dict[str, FakeRepository] = field(default_factory=dict)
    requests: list[RecordedRequest] = field(default_factory=list)
    revoked_grants: int = 0
    refreshes: int = 0
    revoked_installation_tokens: list[str] = field(default_factory=list)
    refused_refresh_tokens: list[str] = field(default_factory=list)
    _codes: dict[str, tuple[str, str]] = field(default_factory=dict)
    _grant: _UserGrant | None = None
    _old_refresh_tokens: set[str] = field(default_factory=set)
    _installation_tokens: dict[str, _InstallationToken] = field(default_factory=dict)
    _lock: threading.Lock = field(default_factory=threading.Lock)
    port: int = 0
    redirect_git_to: str | None = None
    """An address an authorized Git request is sent on to (`301`), as a moved repository is."""
    renamed: dict[str, str] = field(default_factory=dict)
    """Old `owner/name` to new: the REST read of the old one answers `301`, as GitHub's does."""

    # ------------------------------------------------------------ set-up

    @property
    def web_url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    @property
    def api_url(self) -> str:
        return f"{self.web_url}/api"

    def remote(self, full_name: str) -> str:
        return f"{self.web_url}/{full_name}.git"

    def add_repository(
        self,
        full_name: str,
        *,
        private: bool,
        installed: bool,
        installation_id: int = INSTALLATION_ID,
    ) -> Path:
        """Serve the bare repository `<root>/<full_name>.git`, which must exist; an installed
        one is covered by `installation_id`."""
        path = self.root / f"{full_name}.git"
        assert path.is_dir(), path
        self.repositories[full_name.lower()] = FakeRepository(
            9000 + len(self.repositories), full_name, private, installed, path, installation_id
        )
        return path

    def authorize(self, authorization_url: str) -> tuple[str, str]:
        """What the person's browser does at GitHub: approve, and get `code` and `state`."""
        query = {
            key: values[0] for key, values in parse_qs(urlsplit(authorization_url).query).items()
        }
        assert query["client_id"] == self.client_id
        assert query["response_type"] == "code"
        assert query["code_challenge_method"] == "S256"
        code = secrets.token_urlsafe(16)
        self._codes[code] = (query["code_challenge"], query["redirect_uri"])
        return code, query["state"]

    def revoke_on_github(self) -> None:
        """The person withdraws the App on github.com: every user token stops."""
        with self._lock:
            self._grant = None

    def requests_with(self, secret: str) -> list[RecordedRequest]:
        """Requests that carried `secret` in their URL or `Authorization` (Basic decoded)."""
        return [
            request
            for request in self.requests
            if secret in request.path or secret in _credentials_of(request.authorization)
        ]

    def installation_tokens(self) -> list[str]:
        return list(self._installation_tokens)

    @property
    def user_tokens(self) -> tuple[str, str] | None:
        grant = self._grant
        return None if grant is None else (grant.access_token, grant.refresh_token)

    # ------------------------------------------------------------ handlers

    def handle(self, handler: _Handler) -> tuple[int, dict[str, str], bytes]:
        split = urlsplit(handler.path)
        path = split.path
        self.requests.append(
            RecordedRequest(handler.command, handler.path, handler.headers.get("Authorization"))
        )
        body = handler.body()
        if ".git/" in path:
            return self._git(handler, split.query, body)
        routes = {
            ("POST", "/login/oauth/access_token"): lambda: self._token(body),
            ("GET", "/api/user"): lambda: self._user(handler),
            ("GET", "/api/app"): lambda: self._app(handler),
            ("DELETE", "/api/installation/token"): lambda: self._revoke_installation(handler),
        }
        route = routes.get((handler.command, path))
        if route is not None:
            return route()
        if handler.command == "DELETE" and path == f"/api/applications/{self.client_id}/grant":
            return self._revoke_grant(handler, body)
        installation = path.removeprefix("/api/app/installations/").removesuffix("/access_tokens")
        if handler.command == "POST" and path.endswith("/access_tokens") and installation.isdigit():
            return self._mint(handler, body, int(installation))
        if handler.command == "GET" and path.startswith("/api/repos/"):
            return self._repository(handler, path.removeprefix("/api/repos/"))
        return _json(HTTPStatus.NOT_FOUND, {"message": "Not Found"})

    def _token(self, body: bytes) -> tuple[int, dict[str, str], bytes]:
        form = {key: values[0] for key, values in parse_qs(body.decode()).items()}
        if (
            form.get("client_id") != self.client_id
            or form.get("client_secret") != self.client_secret
        ):
            return _json(HTTPStatus.OK, {"error": "incorrect_client_credentials"})
        with self._lock:
            if form.get("grant_type") == "authorization_code":
                pending = self._codes.pop(form.get("code", ""), None)
                verifier = form.get("code_verifier", "")
                challenge = (
                    base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
                    .rstrip(b"=")
                    .decode()
                )
                if pending is None or pending != (challenge, form.get("redirect_uri")):
                    return _json(HTTPStatus.OK, {"error": "bad_verification_code"})
                return self._issue_grant()
            if form.get("grant_type") == "refresh_token":
                presented = form.get("refresh_token", "")
                if self._grant is None or presented != self._grant.refresh_token:
                    self.refused_refresh_tokens.append(presented)
                    return _json(HTTPStatus.OK, {"error": "bad_refresh_token"})
                self._old_refresh_tokens.add(presented)
                self.refreshes += 1
                return self._issue_grant()
        return _json(HTTPStatus.OK, {"error": "unsupported_grant_type"})

    def _issue_grant(self) -> tuple[int, dict[str, str], bytes]:
        self._grant = _UserGrant(
            access_token=f"ghu_{secrets.token_hex(18)}",
            access_expires_at=_now() + timedelta(seconds=self.user_token_lifetime_seconds),
            refresh_token=f"ghr_{secrets.token_hex(30)}",
        )
        return _json(
            HTTPStatus.OK,
            {
                "access_token": self._grant.access_token,
                "expires_in": self.user_token_lifetime_seconds,
                "refresh_token": self._grant.refresh_token,
                "refresh_token_expires_in": 15_897_600,
                "token_type": "bearer",
                "scope": "",
            },
        )

    def _user_token_valid(self, handler: _Handler) -> bool | None:
        """True for a valid user token, False for an invalid one, None for none."""
        presented = _bearer(handler)
        if presented is None:
            return None
        grant = self._grant
        return (
            grant is not None
            and presented == grant.access_token
            and grant.access_expires_at > _now()
        )

    def _user(self, handler: _Handler) -> tuple[int, dict[str, str], bytes]:
        if self._user_token_valid(handler) is not True:
            return _json(HTTPStatus.UNAUTHORIZED, {"message": "Bad credentials"})
        return _json(HTTPStatus.OK, {"id": USER_ID, "login": USER_LOGIN})

    def _repository(self, handler: _Handler, rest: str) -> tuple[int, dict[str, str], bytes]:
        repository = self.repositories.get(rest.removesuffix("/installation").lower())
        if rest.endswith("/installation"):
            return self._installation(handler, repository)
        if rest.lower() in self.renamed:
            new = self.renamed[rest.lower()]
            return HTTPStatus.MOVED_PERMANENTLY, {"Location": f"{self.api_url}/repos/{new}"}, b""
        user = self._user_token_valid(handler)
        if user is False:
            return _json(HTTPStatus.UNAUTHORIZED, {"message": "Bad credentials"})
        # A GitHub App's user token sees only repositories the App is installed on.
        visible = repository is not None and (
            (user is True and repository.installed) or not repository.private
        )
        if not visible or repository is None:
            return _json(HTTPStatus.NOT_FOUND, {"message": "Not Found"})
        return _json(
            HTTPStatus.OK,
            {
                "id": repository.repository_id,
                "full_name": repository.full_name,
                "private": repository.private,
            },
        )

    def _installation(
        self, handler: _Handler, repository: FakeRepository | None
    ) -> tuple[int, dict[str, str], bytes]:
        if not self._app_jwt_valid(handler):
            return _json(HTTPStatus.UNAUTHORIZED, {"message": "A JSON web token is required"})
        if repository is None or not repository.installed:
            return _json(HTTPStatus.NOT_FOUND, {"message": "Not Found"})
        return _json(HTTPStatus.OK, {"id": repository.installation_id})

    def _app_jwt_valid(self, handler: _Handler) -> bool:
        presented = _bearer(handler)
        if presented is None:
            return False
        try:
            token = jwt.decode(presented, self.app_key, algorithms=["RS256"])
        except (JoseError, ValueError):
            return False
        claims = token.claims
        now = int(time.time())
        return (
            claims.get("iss") == self.app_id
            and int(claims["iat"]) <= now < int(claims["exp"]) <= now + 600
        )

    def _app(self, handler: _Handler) -> tuple[int, dict[str, str], bytes]:
        if not self._app_jwt_valid(handler):
            return _json(HTTPStatus.UNAUTHORIZED, {"message": "A JSON web token is required"})
        return _json(HTTPStatus.OK, {"slug": APP_SLUG})

    def _mint(
        self, handler: _Handler, body: bytes, installation: int
    ) -> tuple[int, dict[str, str], bytes]:
        if not self._app_jwt_valid(handler):
            return _json(HTTPStatus.UNAUTHORIZED, {"message": "A JSON web token is required"})
        request = json.loads(body)
        ids = frozenset(int(item) for item in request.get("repository_ids", []))
        installed = {
            repo.repository_id
            for repo in self.repositories.values()
            if repo.installed and repo.installation_id == installation
        }
        if not ids or not ids <= installed:
            return _json(HTTPStatus.UNPROCESSABLE_ENTITY, {"message": "Repository not installed"})
        token = f"ghs_{secrets.token_hex(18)}"
        expires_at = _now() + timedelta(hours=1)
        self._installation_tokens[token] = _InstallationToken(
            ids, dict(request.get("permissions", {})), expires_at
        )
        return _json(
            HTTPStatus.CREATED,
            {"token": token, "expires_at": expires_at.strftime("%Y-%m-%dT%H:%M:%SZ")},
        )

    def _revoke_installation(self, handler: _Handler) -> tuple[int, dict[str, str], bytes]:
        presented = _bearer(handler)
        if presented is None or self._installation_tokens.pop(presented, None) is None:
            return _json(HTTPStatus.UNAUTHORIZED, {"message": "Bad credentials"})
        self.revoked_installation_tokens.append(presented)
        return HTTPStatus.NO_CONTENT, {}, b""

    def _revoke_grant(self, handler: _Handler, body: bytes) -> tuple[int, dict[str, str], bytes]:
        expected = base64.b64encode(f"{self.client_id}:{self.client_secret}".encode()).decode()
        if handler.headers.get("Authorization") != f"Basic {expected}":
            return _json(HTTPStatus.UNAUTHORIZED, {"message": "Bad credentials"})
        presented = json.loads(body).get("access_token")
        with self._lock:
            if self._grant is None or presented != self._grant.access_token:
                return _json(HTTPStatus.NOT_FOUND, {"message": "Not Found"})
            self._grant = None
            self.revoked_grants += 1
        return HTTPStatus.NO_CONTENT, {}, b""

    def _git(self, handler: _Handler, query: str, body: bytes) -> tuple[int, dict[str, str], bytes]:
        path = urlsplit(handler.path).path
        full_name = path.lstrip("/").split(".git/", 1)[0]
        repository = self.repositories.get(full_name.lower())
        if repository is None:
            return HTTPStatus.NOT_FOUND, {}, b""
        if repository.private and not self._git_authorized(handler, repository):
            return HTTPStatus.UNAUTHORIZED, {"WWW-Authenticate": 'Basic realm="GitHub"'}, b""
        if self.redirect_git_to is not None:
            location = f"{self.redirect_git_to}{path}" + (f"?{query}" if query else "")
            return HTTPStatus.MOVED_PERMANENTLY, {"Location": location}, b""
        return _http_backend(self.root, handler, path, query, body)

    def _git_authorized(self, handler: _Handler, repository: FakeRepository) -> bool:
        header = handler.headers.get("Authorization") or ""
        if not header.startswith("Basic "):
            return False
        user, _, password = base64.b64decode(header.removeprefix("Basic ")).decode().partition(":")
        token = self._installation_tokens.get(password)
        return (
            user == "x-access-token"
            and token is not None
            and repository.repository_id in token.repository_ids
            and token.permissions == {"contents": "read"}
            and token.expires_at > _now()
        )


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server: _Server

    def body(self) -> bytes:
        if self.headers.get("Transfer-Encoding", "").lower() == "chunked":
            chunks = bytearray()
            while True:
                size = int(self.rfile.readline().strip(), 16)
                if size == 0:
                    self.rfile.readline()
                    return bytes(chunks)
                chunks += self.rfile.read(size)
                self.rfile.readline()
        length = int(self.headers.get("Content-Length") or 0)
        return self.rfile.read(length) if length else b""

    def _answer(self) -> None:
        status, headers, payload = self.server.fake.handle(self)
        self.send_response(status)
        for name, value in headers.items():
            self.send_header(name, value)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    do_GET = do_POST = do_DELETE = _answer  # noqa: N815 - BaseHTTPRequestHandler's names

    @override
    def log_message(self, format: str, *args: object) -> None:
        return


class _Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, fake: FakeGitHub) -> None:
        super().__init__(("127.0.0.1", 0), _Handler)
        self.fake = fake


def _credentials_of(authorization: str | None) -> str:
    if authorization is None:
        return ""
    if authorization.startswith("Basic "):
        return base64.b64decode(authorization.removeprefix("Basic ")).decode()
    return authorization


def _bearer(handler: _Handler) -> str | None:
    header = handler.headers.get("Authorization") or ""
    return header.removeprefix("Bearer ") if header.startswith("Bearer ") else None


def _json(status: int, document: dict[str, object]) -> tuple[int, dict[str, str], bytes]:
    return status, {"Content-Type": "application/json"}, json.dumps(document).encode()  # noqa: TID251 - a fake provider's wire format


def _http_backend(
    root: Path, handler: _Handler, path: str, query: str, body: bytes
) -> tuple[int, dict[str, str], bytes]:
    environment = {
        **{name: value for name, value in os.environ.items() if name in {"PATH", "SYSTEMROOT"}},
        "GIT_PROJECT_ROOT": str(root),
        "GIT_HTTP_EXPORT_ALL": "1",
        "PATH_INFO": path,
        "REQUEST_METHOD": handler.command,
        "QUERY_STRING": query,
        "CONTENT_TYPE": handler.headers.get("Content-Type") or "",
        "CONTENT_LENGTH": str(len(body)),
        "REMOTE_USER": "fake",
    }
    completed = subprocess.run(  # noqa: S603 - fixed program, fictional repositories
        [GIT, "http-backend"], input=body, env=environment, capture_output=True, check=False
    )
    head, _, payload = completed.stdout.partition(b"\r\n\r\n")
    status = HTTPStatus.OK
    headers: dict[str, str] = {}
    for line in head.decode("latin-1").split("\r\n"):
        name, _, value = line.partition(":")
        if name.lower() == "status":
            status = HTTPStatus(int(value.strip().split()[0]))
        elif name:
            headers[name] = value.strip()
    return status, headers, payload


def new_app_key() -> RSAKey:
    """A fictional App key pair for one test session."""
    return RSAKey.generate_key(2048, private=True)


def running(fake: FakeGitHub) -> Iterator[FakeGitHub]:
    """Serve `fake` on a free loopback port until the generator is closed."""
    server = _Server(fake)
    fake.port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield fake
    finally:
        server.shutdown()
        server.server_close()
        thread.join(10)
