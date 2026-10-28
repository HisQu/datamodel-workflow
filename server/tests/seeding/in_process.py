"""The seeding client against the in-process application: a running application over a
fresh test MongoDB with one fictional curator, and the transport to it."""

from __future__ import annotations

from contextlib import contextmanager
from functools import partial
from typing import TYPE_CHECKING, Final

from fastapi.testclient import TestClient

from dmw.accounts import AccountRole, Principal
from dmw.api.application import create_app
from dmw.api.resources import ApplicationResources
from dmw.entry_point import build_application
from dmw.kernel.ids import UserId
from dmw.seeding import HttpRequest, HttpResponse
from tests.content.mongo_support import (
    SETUP_TOKEN,
    mongo_test_settings,
    release_test_database,
)

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from dmw.kernel.config import DmwSettings

CURATOR_EMAIL: Final = "ada.fictional@example.invalid"
PASSWORD: Final = "correct horse battery staple"  # noqa: S105 - fictional


class TestClientTransport:
    """The seed client's transport over the in-process application."""

    __test__ = False

    def __init__(self, client: TestClient) -> None:
        self._client = client

    def send(self, request: HttpRequest) -> HttpResponse:
        headers = {}
        if request.content_type is not None:
            headers["Content-Type"] = request.content_type
        if request.bearer_token is not None:
            headers["Authorization"] = f"Bearer {request.bearer_token}"
        response = self._client.request(
            request.method,
            request.path,
            params=dict(request.query),
            content=request.body,
            headers=headers,
        )
        return HttpResponse(status=response.status_code, body=response.content)


@contextmanager
def running_application(
    directory: Path,
    *,
    verify_administrator: bool = True,
    maximum_documents_per_import: int | None = None,
    local_mirrors: bool = False,
    restartable: DmwSettings | None = None,
    dmw_library: Path | None = None,
) -> Iterator[TestClient]:
    """A server of its own: a fresh database and repositories in `directory`. Item IDs are
    unique on a server, so a seed exported from one server loads again into another.
    `local_mirrors`: sources may follow a local upstream, as test fixtures do.
    `restartable`: the server's settings (`mongo_test_settings(directory)`), for a test that
    starts it again on them; that test gives the database back. `dmw_library`: the library
    seed the server installs into its own project at its start, as every launcher's does
    (`build_application`); none by default."""
    settings = restartable or mongo_test_settings(directory)
    if local_mirrors:
        content = settings.content
        hosting = content.hosting.model_copy(update={"allow_local_mirrors": True})
        settings = settings.model_copy(
            update={"content": content.model_copy(update={"hosting": hosting})}
        )
    if maximum_documents_per_import is not None:
        settings = settings.model_copy(
            update={
                "content": settings.content.model_copy(
                    update={"maximum_documents_per_import": maximum_documents_per_import}
                )
            }
        )
    if dmw_library is not None:
        server = settings.server.model_copy(update={"dmw_library_seed_directory": dmw_library})
        settings = settings.model_copy(update={"server": server})
    application = create_app(settings) if dmw_library is None else build_application(settings)
    try:
        with TestClient(application) as test_client:
            created = test_client.post(
                "/api/accounts/first-administrator",
                json={
                    "setup_token": SETUP_TOKEN,
                    "email": CURATOR_EMAIL,
                    "password": PASSWORD,
                    "display_name": "Ada Fictional",
                },
            )
            assert created.status_code == 201, created.text
            # These fictional export fixtures have explicit email ownership proof.
            resources = test_client.app_state["application_resources"]
            assert isinstance(resources, ApplicationResources)
            assert test_client.portal is not None
            principal = Principal(
                user_id=UserId.parse(created.json()["id"]), account_role=AccountRole.ADMINISTRATOR
            )
            users = test_client.portal.call(resources.accounts.users.list_users, principal)
            if verify_administrator:
                test_client.portal.call(
                    partial(
                        resources.accounts.registration.prove_email,
                        users[0].id,
                        generation=users[0].credential_generation,
                    )
                )
            yield test_client
    finally:
        if restartable is None:
            release_test_database(settings)
