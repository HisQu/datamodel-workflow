"""One real DMW server and extensible state for the opt-in MVP3 round trip.

The default port is companion_live.DMW_PORT (8086), required by Hydra and the
ResearchSpace gateway. DMW_TEST_ROUND_TRIP_PORT is a development-only override:
companion callbacks still require 8086. This harness never starts Docker.
"""

from __future__ import annotations

import asyncio
import os
import socket
import threading
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final
from urllib.parse import parse_qs, urlsplit

import httpx2
import pytest
import uvicorn

from dmw.accounts import EmailTemplate, RecordingEmailSender, SystemGroup
from dmw.api.application import create_app
from dmw.api.resources import ApplicationResources
from dmw.seeding import DmwApiClient, UrllibTransport
from tests.api.companion_live import DMW_PORT
from tests.api.project_groups import curate_kind, project_group_id
from tests.api.routes.data.test_instance_data_routes import _ok
from tests.content.corpus.test_corpus_lookup_routes import (
    ADMINISTRATOR_EMAIL,
    PASSWORD,
    _administrator,
)
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.mongo_databases import TEST_MONGO_CONFIGURED, disposable_mongo_url
from tests.source_control.live_git import _Server
from tests.support import at

if TYPE_CHECKING:
    from collections.abc import Callable, Coroutine, Iterator
    from pathlib import Path

    from pydantic import JsonValue

    from tests.mvp3.fake_connector import FakeConnector
    from tests.mvp3.upstream import Upstream

# Read before isolated_environment clears DMW_*.
LIVE_ENV: Final = {
    **({"DMW_TEST_MONGO_URL": disposable_mongo_url()} if TEST_MONGO_CONFIGURED else {}),
    **{
        name: os.environ[name]
        for name in (
            "DMW_TEST_QLEVER_URL",
            "DMW_TEST_RESEARCHSPACE_URL",
            "DMW_TEST_ROUND_TRIP_PORT",
        )
        if os.environ.get(name)
    },
}
REQUIRED_FLAGS: Final = (
    "DMW_TEST_MONGO_URL",
    "DMW_TEST_QLEVER_URL",
    "DMW_TEST_RESEARCHSPACE_URL",
)
MISSING_FLAGS: Final = tuple(name for name in REQUIRED_FLAGS if name not in LIVE_ENV)
SKIP_REASON: Final = (
    f"Missing {', '.join(MISSING_FLAGS)}; start the stack with `just rs-up` and set these flags."
)
HISTORIAN_EMAIL: Final = "hanna.historian@example.invalid"
CURATOR_EMAIL: Final = "cora.curator@example.invalid"


def extra_configuration(qlever_url: str, origin: str, companion_configuration: str = "") -> str:
    """Append companion tables verbatim after closing threads/data tables.

    mongo_test_settings already opens [accounts]; use only its subtables here, never
    reopen [accounts]. The knowledge iri_base deliberately keeps its shipped default.
    """
    return f"""
[content.hosting]
allow_local_mirrors = true
[threads.connector_hub]
public_origin = "{origin}"
[[data.exports.targets]]
id = "researchspace-qlever"
title = "ResearchSpace QLever"
kind = "graph_store"
endpoint = "{qlever_url}"
bearer_token = "fictional-rs-trial-token"
{companion_configuration}
"""


@dataclass(frozen=True)
class Result:
    key: str
    entity_iris: dict[str, str]


@dataclass(frozen=True)
class Release:
    iri: str
    digest: str
    package: bytes


@dataclass
class RoundTrip:
    client: httpx2.Client
    resources: ApplicationResources
    lifespan_state: dict[str, object]
    loop: asyncio.AbstractEventLoop
    directory: Path
    origin: str
    administrator_headers: dict[str, str]
    project_id: str
    seed_api: DmwApiClient
    curator_headers: dict[str, str] = field(default_factory=dict)
    historian_headers: dict[str, str] = field(default_factory=dict)
    historian_id: str = ""
    library_project_id: str = ""
    library_version: str = ""
    library_references: dict[str, str] = field(default_factory=dict)
    shapes_reference: str = ""
    ontology_reference: str = ""
    content_version: str = ""
    corpus_id: str = ""
    corpus_versions: dict[str, str] = field(default_factory=dict)
    documents: dict[str, dict[str, str]] = field(default_factory=dict)
    source_id: str = ""
    on_demand_source_id: str = ""
    workspace_id: str = ""
    upstream: Upstream | None = None
    commit_b: str = ""
    update_change_set: dict[str, JsonValue] = field(default_factory=dict)
    dataset_id: str = ""
    releases: dict[int, Release] = field(default_factory=dict)
    results: dict[str, Result] = field(default_factory=dict)
    connectors: list[FakeConnector] = field(default_factory=list)
    gaps: list[str] = field(default_factory=list)

    def run_on_server[T](self, work: Callable[[], Coroutine[object, object, T]]) -> T:
        return asyncio.run_coroutine_threadsafe(work(), self.loop).result(60)

    def replace_resources(self, resources: ApplicationResources) -> None:
        self.resources = resources
        self.lifespan_state["application_resources"] = resources

    def get(self, path: str) -> dict[str, JsonValue]:
        return _ok(self.client.get(path, headers=self.administrator_headers))

    def post(
        self,
        path: str,
        body: dict[str, JsonValue],
        *,
        status: int = 200,
        headers: dict[str, str] | None = None,
    ) -> dict[str, JsonValue]:
        return _ok(
            self.client.post(path, json=body, headers=headers or self.administrator_headers), status
        )

    def wait_until[T](
        self,
        read: Callable[[], T],
        ready: Callable[[T], bool],
        description: str,
        timeout: float = 30,
    ) -> T:
        deadline = time.monotonic() + timeout
        while True:
            value = read()
            if ready(value):
                return value
            if time.monotonic() >= deadline:
                pytest.fail(f"Timed out waiting for {description}; last response: {value}")
            time.sleep(0.05)


def _invite(state: RoundTrip, email: str) -> tuple[dict[str, str], str]:
    invitation = state.post(
        "/api/accounts/invitations",
        {
            "email": email,
            "account_role": "member",
            "groups": [
                project_group_id(
                    state.client,
                    state.administrator_headers,
                    state.project_id,
                    SystemGroup.CONTRIBUTORS,
                )
            ],
        },
        status=201,
    )
    state.post(
        "/api/accounts/invitations/acceptance",
        {
            "acceptance_token": invitation["acceptance_token"],
            "password": PASSWORD,
            "display_name": "Hanna Historian" if email == HISTORIAN_EMAIL else "Cora Curator",
        },
        status=201,
    )
    # No HTTP route exposes verification mail; read only this test's recording sender.
    state.run_on_server(state.resources.accounts.email_outbox.wait_until_sent)
    sender = state.resources.accounts.email_sender
    assert isinstance(sender, RecordingEmailSender)
    mail = next(
        m
        for m in reversed(sender.recorded)
        if m.to == email and m.template is EmailTemplate.EMAIL_VERIFICATION
    )
    token = parse_qs(urlsplit(mail.link).query)["token"][0]
    confirmed = state.post("/api/accounts/email-verifications/confirmation", {"token": token})
    # An administrator's invitation needs no approval (F133, PP-D1): only others wait here.
    if confirmed["account_state"] != "active":
        pending = state.client.get(
            "/api/accounts/users/pending", headers=state.administrator_headers
        )
        assert pending.status_code == 200, pending.text
        user_id = next(str(u["id"]) for u in pending.json() if u["email"] == email)
        state.post(f"/api/accounts/users/{user_id}/approve", {})
    session = state.post(
        "/api/accounts/sessions",
        {
            "email": email,
            "password": PASSWORD,
            "transport": "bearer",
        },
        status=201,
    )
    return {"Authorization": f"Bearer {session['session_token']}"}, user_id


@contextmanager
def live_stack(directory: Path, companion_configuration: str = "") -> Iterator[RoundTrip]:
    if MISSING_FLAGS:
        pytest.skip(SKIP_REASON)
    directory.mkdir(parents=True, exist_ok=True)
    port = int(LIVE_ENV.get("DMW_TEST_ROUND_TRIP_PORT", str(DMW_PORT)))
    origin = f"http://127.0.0.1:{port}"
    # Reserve the configured socket before starting uvicorn: no fallback or duplicate server.
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        listener.bind(("127.0.0.1", port))
    except OSError as error:
        listener.close()
        pytest.fail(f"Round-trip DMW port {port} is taken: {error}")
    settings = mongo_test_settings(
        directory,
        extra_configuration=extra_configuration(
            LIVE_ENV["DMW_TEST_QLEVER_URL"], origin, companion_configuration
        ),
    )
    server = _Server(
        uvicorn.Config(create_app(settings), host="127.0.0.1", port=port, log_level="warning")
    )
    runner = threading.Thread(target=lambda: server.run(sockets=[listener]), daemon=True)
    try:
        runner.start()
        deadline = time.monotonic() + 30
        while not server.started and runner.is_alive() and time.monotonic() < deadline:
            time.sleep(0.05)
        assert server.started, "The single round-trip DMW server failed to start."
        assert server.loop is not None
        resources = server.lifespan.state["application_resources"]
        assert isinstance(resources, ApplicationResources)
        with httpx2.Client(base_url=origin, timeout=120) as client:
            administrator = _administrator(client)  # type: ignore[arg-type] # HTTP client protocol
            project = _ok(
                client.post(
                    "/api/projects", headers=administrator, json={"name": "Fabelbach round trip"}
                ),
                201,
            )
            seed_api = DmwApiClient(UrllibTransport(origin))
            seed_api.log_in(ADMINISTRATOR_EMAIL, PASSWORD)
            state = RoundTrip(
                client,
                resources,
                server.lifespan.state,
                server.loop,
                directory,
                origin,
                administrator,
                str(at(project, "id")),
                seed_api,
            )
            try:
                state.curator_headers, curator_id = _invite(state, CURATOR_EMAIL)
                state.historian_headers, state.historian_id = _invite(state, HISTORIAN_EMAIL)
                for kind in ("corpus", "knowledge_data"):
                    curate_kind(
                        state.client,
                        state.administrator_headers,
                        state.project_id,
                        curator_id,
                        kind,
                    )
                yield state
            finally:
                for connector in reversed(state.connectors):
                    connector.close()
    finally:
        server.should_exit = True
        runner.join(30)
        listener.close()
        assert not runner.is_alive(), "Round-trip uvicorn did not stop."
        release_test_database(settings)
