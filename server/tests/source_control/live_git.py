"""A real DMW server on a local port, and the real `git` as its client (fictional data).

One uvicorn serves the application; the API calls and Git use the same port.
"""

from __future__ import annotations

import asyncio
import os
import shutil
import socket
import subprocess
import threading
import time
from contextlib import contextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, override
from urllib.parse import parse_qs, urlsplit

import httpx2
import pytest
import uvicorn

from dmw.accounts import EmailTemplate
from dmw.api.application import create_app
from tests.content.corpus.test_corpus_lookup_routes import (
    OUTSIDER_EMAIL,
    PASSWORD,
    _administrator,
    _log_in,
)
from tests.content.mongo_support import mongo_test_settings, release_test_database

if TYPE_CHECKING:
    from collections.abc import Callable, Coroutine, Iterator
    from datetime import datetime
    from pathlib import Path

    from dmw.api.resources import ApplicationResources

GIT_HANG_SECONDS: Final = 60
"""Stops a hung `git` call. It was 120 s while fetches could hang on the server's own race
(cgi_backend.py feeds the whole request before answering since 7 Dec 2026); a fictional
repository's fetch or push takes seconds, so 60 s leaves room for a loaded host."""


@dataclass(frozen=True, slots=True)
class GitResult:
    returncode: int
    output: str


class _Server(uvicorn.Server):
    """A uvicorn server that remembers its event loop, so tests can run code on it."""

    loop: asyncio.AbstractEventLoop | None = None

    @override
    async def startup(self, sockets: list[socket.socket] | None = None) -> None:
        self.loop = asyncio.get_running_loop()
        await super().startup(sockets=sockets)


@dataclass(frozen=True, slots=True)
class LiveServer:
    api: httpx2.Client
    resources: ApplicationResources
    port: int
    administrator: dict[str, str]
    project_id: str
    loop: asyncio.AbstractEventLoop

    def run_on_server[ResultT](
        self, work: Callable[[], Coroutine[object, object, ResultT]]
    ) -> ResultT:
        """Run a coroutine on the server's own event loop (its database objects live there)."""
        return asyncio.run_coroutine_threadsafe(work(), self.loop).result(60)

    def remote(self, repository_id: str, token: str, user: str = "dmw") -> str:
        return f"http://{user}:{token}@127.0.0.1:{self.port}/git/{repository_id}.git"

    def create_source(self, name: str = "Fictional register") -> str:
        created = self.api.post(
            f"/api/projects/{self.project_id}/sources",
            json={"name": name},
            headers=self.administrator,
        )
        assert created.status_code == 201, created.text
        repository_id: str = created.json()["repository_id"]
        return repository_id

    def fetch_upstream(self, source_id: str) -> dict[str, object]:
        """`fetch_upstream` as the administrator of this server's project."""
        return fetch_upstream(self.api, self.administrator, self.project_id, source_id)

    def issue_token(self, headers: dict[str, str] | None = None) -> str:
        issued = self.api.post(
            f"/api/projects/{self.project_id}/git-tokens",
            json={"label": "test"},
            headers=headers or self.administrator,
        )
        assert issued.status_code == 201, issued.text
        token: str = issued.json()["token"]
        return token


GIT: Final = shutil.which("git") or "git"


def fetch_upstream(
    api: httpx2.Client, headers: dict[str, str], project_id: str, source_id: str
) -> dict[str, object]:
    """Ask for a fetch of the source's upstream (the webhook path, answered at once) and wait
    until the server's mirror loop has run it: the source's `fetch` as the listing serves it."""
    asked = api.post(f"/api/sources/{source_id}/mirror/fetch", headers=headers)
    assert asked.status_code == 200, asked.text
    assert asked.json()["fetching"] is True
    deadline = time.monotonic() + 60
    while True:
        listed = api.get(f"/api/projects/{project_id}/sources", headers=headers).json()
        fetch: dict[str, object] = next(
            item["fetch"] for item in listed if item["repository_id"] == source_id
        )
        if not fetch["fetching"]:
            return fetch
        assert time.monotonic() < deadline, "The mirror loop fetched nothing within 60 s."
        time.sleep(0.05)


def git(*arguments: str, cwd: Path, committed_at: datetime | None = None) -> GitResult:
    """Run the user's `git` with no prompts, no credential helper and a fictional identity."""
    environment = {
        **{name: value for name, value in os.environ.items() if name in {"PATH", "SYSTEMROOT"}},
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_CONFIG_NOSYSTEM": "1",
        "HOME": str(cwd),
        "USERPROFILE": str(cwd),
    }
    if committed_at is not None:
        environment.update(
            GIT_AUTHOR_DATE=committed_at.isoformat(), GIT_COMMITTER_DATE=committed_at.isoformat()
        )
    completed = subprocess.run(  # noqa: S603 - fixed arguments, fictional data
        [
            GIT,
            "-c",
            "user.name=Fictional",
            "-c",
            "user.email=fictional@example.invalid",
            "-c",
            "credential.helper=",
            "-c",
            "init.defaultBranch=main",
            *arguments,
        ],
        cwd=cwd,
        env=environment,
        capture_output=True,
        text=True,
        timeout=GIT_HANG_SECONDS,
        check=False,
    )
    return GitResult(completed.returncode, completed.stdout + completed.stderr)


def commit_file(
    repository: Path, name: str, content: bytes, *, committed_at: datetime | None = None
) -> str:
    """Add or change a file in a local repository and commit; the new commit's ID."""
    (repository / name).write_bytes(content)
    assert git("add", name, cwd=repository).returncode == 0
    committed = git("commit", "-m", f"Change {name}", cwd=repository, committed_at=committed_at)
    assert committed.returncode == 0
    return git("rev-parse", "HEAD", cwd=repository).output.strip()


def new_local_repository(directory: Path) -> Path:
    directory.mkdir(parents=True)
    assert git("init", cwd=directory).returncode == 0
    return directory


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("127.0.0.1", 0))
        port: int = probe.getsockname()[1]
    return port


@contextmanager
def live_server(tmp_path: Path, extra_configuration: str = "") -> Iterator[LiveServer]:
    if shutil.which("git") is None:
        pytest.skip("git is not on PATH")
    tmp_path.mkdir(parents=True, exist_ok=True)
    settings = mongo_test_settings(tmp_path, extra_configuration=extra_configuration)
    application = create_app(settings)
    port = _free_port()
    server = _Server(uvicorn.Config(application, host="127.0.0.1", port=port, log_level="warning"))
    runner = threading.Thread(target=server.run, daemon=True)
    try:
        runner.start()
        deadline = time.monotonic() + 30
        while not server.started and time.monotonic() < deadline:
            time.sleep(0.05)
        assert server.started
        resources = server.lifespan.state["application_resources"]
        with httpx2.Client(base_url=f"http://127.0.0.1:{port}", timeout=60) as api:
            administrator = _administrator(api)  # type: ignore[arg-type] # duck-typed client
            project = api.post(
                "/api/projects", json={"name": "Fictional project"}, headers=administrator
            )
            assert project.status_code == 201, project.text
            assert server.loop is not None
            yield LiveServer(api, resources, port, administrator, project.json()["id"], server.loop)
    finally:
        server.should_exit = True
        runner.join(30)
        release_test_database(settings)


def own_user_id(live: LiveServer, headers: dict[str, str]) -> str:
    """The account ID of the session `headers` sign in with."""
    current = live.api.get("/api/accounts/sessions/current", headers=headers)
    assert current.status_code == 200, current.text
    user_id: str = current.json()["user"]["id"]
    return user_id


def second_user(live: LiveServer) -> dict[str, str]:
    """A signed-in member of no project (as `_outsider`, without a test client)."""
    api, administrator = live.api, live.administrator
    invitation = api.post(
        "/api/accounts/invitations",
        headers=administrator,
        json={"email": OUTSIDER_EMAIL, "account_role": "member"},
    )
    assert invitation.status_code == 201, invitation.text
    accepted = api.post(
        "/api/accounts/invitations/acceptance",
        json={
            "acceptance_token": invitation.json()["acceptance_token"],
            "password": PASSWORD,
            "display_name": "Cai Fictional",
        },
    )
    assert accepted.status_code == 201, accepted.text
    sender = live.resources.accounts.email_sender
    deadline = time.monotonic() + 10
    mail = None
    while mail is None and time.monotonic() < deadline:
        mail = next(
            (
                m
                for m in reversed(sender.recorded)  # type: ignore[attr-defined]
                if m.to == OUTSIDER_EMAIL and m.template is EmailTemplate.EMAIL_VERIFICATION
            ),
            None,
        )
        time.sleep(0.05)
    assert mail is not None
    token = parse_qs(urlsplit(mail.link).query)["token"][0]
    verified = api.post("/api/accounts/email-verifications/confirmation", json={"token": token})
    assert verified.status_code == 200, verified.text
    # An administrator's invitation needs no approval (F133, PP-D1): only others wait here.
    if verified.json()["account_state"] != "active":
        pending = api.get("/api/accounts/users/pending", headers=administrator).json()
        user = next(user for user in pending if user["email"] == OUTSIDER_EMAIL)
        approved = api.post(f"/api/accounts/users/{user['id']}/approve", headers=administrator)
        assert approved.status_code == 200, approved.text
    return _log_in(api, OUTSIDER_EMAIL)  # type: ignore[arg-type] # duck-typed client
