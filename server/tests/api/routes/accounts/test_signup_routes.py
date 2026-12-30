"""Sign-up over HTTP (Q-36) and the permission history behind reviews (Q-67), against
MongoDB. The `none` mail adapter keeps what it would have sent; the tests follow its links
as a person would. Fictional people only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi.testclient import TestClient

from dmw.accounts import (
    AccountsModule,
    EmailTemplate,
    RecordingEmailSender,
    build_accounts_module,
)
from dmw.api import application
from tests.accounts.support import (
    CREATOR_CURATES_NOTHING,
    PASSWORD,
    SETUP_TOKEN,
    accounts_test_settings,
)
from tests.api.project_groups import curate_kind, let_sole_curators_merge
from tests.content.mongo_support import (
    mongo_test_settings,
    release_test_database,
)
from tests.content.versioning.test_change_set_routes import (
    _assert_problem,
    _project_with_reader,
)
from tests.fictional_ontologies import CORE_TURTLE
from tests.mongo_databases import leased_database
from tests.support import FREE_DISK_FLOOR_VARIABLE

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from dmw.accounts import RenderedEmail

pytestmark = pytest.mark.mongo_integration

ADMINISTRATOR_EMAIL: Final = "ada.signup@example.org"
NEW_PASSWORD: Final = "another fictional passphrase"  # noqa: S105 - fictional


class _App:
    """A running app and its accounts module, caught as the lifespan builds it."""

    def __init__(self, client: TestClient, captured: list[AccountsModule]) -> None:
        self.client = client
        self._captured = captured

    @property
    def accounts(self) -> AccountsModule:
        return self._captured[-1]

    def mails(self, template: EmailTemplate) -> list[RenderedEmail]:
        self.client.portal.call(self.accounts.email_outbox.wait_until_sent)  # type: ignore[union-attr]
        sender = self.accounts.email_sender
        assert isinstance(sender, RecordingEmailSender)
        return [mail for mail in sender.recorded if mail.template is template]

    def token_of_last(self, template: EmailTemplate) -> str:
        return parse_qs(urlsplit(self.mails(template)[-1].link).query)["token"][0]


def _capture_accounts(monkeypatch: pytest.MonkeyPatch) -> list[AccountsModule]:
    captured: list[AccountsModule] = []

    def capture(*args: object, **kwargs: object) -> AccountsModule:
        module = build_accounts_module(*args, **kwargs)  # type: ignore[arg-type]
        captured.append(module)
        return module

    monkeypatch.setattr("dmw.api.application.build_accounts_module", capture)
    return captured


@pytest.fixture
def app(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[_App]:
    captured = _capture_accounts(monkeypatch)
    with leased_database() as database_name:
        settings = accounts_test_settings(tmp_path, database_name=database_name)
        with TestClient(application.create_app(settings)) as client:
            yield _App(client, captured)


def _bearer(client: TestClient, email: str, password: str = PASSWORD.plaintext) -> dict[str, str]:
    session = client.post(
        "/api/accounts/sessions", json={"email": email, "password": password, "transport": "bearer"}
    )
    assert session.status_code == 201, session.text
    return {"Authorization": f"Bearer {session.json()['session_token']}"}


def _administrator(client: TestClient) -> dict[str, str]:
    created = client.post(
        "/api/accounts/first-administrator",
        json={
            "setup_token": SETUP_TOKEN,
            "email": ADMINISTRATOR_EMAIL,
            "password": PASSWORD.plaintext,
            "display_name": "Ada Signup",
        },
    )
    assert created.status_code == 201, created.text
    return _bearer(client, ADMINISTRATOR_EMAIL)


def test_a_registration_is_verified_by_link_and_approved_by_an_administrator(app: _App) -> None:
    client = app.client
    administrator = _administrator(client)
    status = client.get("/api/accounts/registration").json()
    assert status == {
        "self_registration": "with_approval",
        "email_delivery": False,
        "closed_because": None,
    }

    registered = client.post(
        "/api/accounts/registrations",
        json={
            "email": "bo.signup@example.org",
            "password": PASSWORD.plaintext,
            "display_name": "Bo Signup",
            "locale": "de",
        },
    )
    assert registered.status_code == 202, registered.text
    assert app.mails(EmailTemplate.EMAIL_VERIFICATION)[-1].subject.startswith("Bestätigen")
    _assert_problem(
        client.post(
            "/api/accounts/sessions",
            json={
                "email": "bo.signup@example.org",
                "password": PASSWORD.plaintext,
                "transport": "bearer",
            },
        ),
        403,
        "account_pending",
    )

    token = app.token_of_last(EmailTemplate.EMAIL_VERIFICATION)
    confirmed = client.post("/api/accounts/email-verifications/confirmation", json={"token": token})
    assert confirmed.json() == {"account_state": "pending_approval"}
    _assert_problem(
        client.post("/api/accounts/email-verifications/confirmation", json={"token": token}),
        400,
        "email_link_invalid",
    )

    pending = client.get("/api/accounts/users/pending", headers=administrator).json()
    assert [user["email"] for user in pending] == ["bo.signup@example.org"]
    approved = client.post(f"/api/accounts/users/{pending[0]['id']}/approve", headers=administrator)
    assert approved.json()["state"] == "active"
    _bearer(client, "bo.signup@example.org")


def test_request_routes_answer_alike_and_a_reset_ends_every_session(app: _App) -> None:
    client = app.client
    administrator = _administrator(client)
    assert client.portal is not None
    installation = client.portal.call(app.accounts.installation.account).email.normalised
    for email in (ADMINISTRATOR_EMAIL, "nobody.signup@example.org", installation):
        answer = client.post("/api/accounts/password-resets", json={"email": email})
        assert (answer.status_code, answer.json()) == (202, {"status": "accepted"})
    assert len(app.mails(EmailTemplate.PASSWORD_RESET)) == 1

    reset = client.post(
        "/api/accounts/password-resets/confirmation",
        json={
            "token": app.token_of_last(EmailTemplate.PASSWORD_RESET),
            "new_password": NEW_PASSWORD,
        },
    )
    assert reset.status_code == 204, reset.text
    _assert_problem(
        client.get("/api/accounts/sessions/current", headers=administrator),
        401,
        "authentication_required",
    )
    _bearer(client, ADMINISTRATOR_EMAIL, NEW_PASSWORD)


@pytest.mark.parametrize(
    "fail_safe",
    [(0, 1, 409, "account_limit_reached"), (1 << 62, None, 507, "storage_low")],
    ids=["account limit", "low disk"],
)
def test_closed_by_a_fail_safe_a_known_and_an_unknown_email_get_the_same_answer(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    fail_safe: tuple[int, int | None, int, str],
) -> None:
    # Spec: accounts.md SU-1: the account limit refuses a sign-up with 409
    # `account_limit_reached`, low disk with 507 `storage_low`; neither tells whether the
    # email has an account, and neither carries a number.
    floor, account_limit, status, code = fail_safe
    monkeypatch.setenv(FREE_DISK_FLOOR_VARIABLE, str(floor))
    with (
        leased_database() as database_name,
        TestClient(
            application.create_app(accounts_test_settings(tmp_path, database_name=database_name))
        ) as client,
    ):
        administrator = _administrator(client)
        if account_limit is not None:
            [current] = client.get(
                "/api/accounts/installation-settings", params={"limit": 1}, headers=administrator
            ).json()
            changed = client.put(
                "/api/accounts/installation-settings",
                json={
                    "settings": {**current["settings"], "account_limit": account_limit},
                    "reason": "Fictional: a small server.",
                },
                headers=administrator,
            )
            assert changed.status_code == 200, changed.text
        answers = [
            client.post(
                "/api/accounts/registrations",
                json={
                    "email": email,
                    "password": PASSWORD.plaintext,
                    "display_name": "Bo Signup",
                    "locale": "en",
                },
            )
            for email in (ADMINISTRATOR_EMAIL, "nobody.signup@example.org")
        ]

    for answer in answers:
        _assert_problem(answer, status, code)
    known, unknown = ({**answer.json(), "request_id": None} for answer in answers)
    assert known == unknown
    assert set(known["details"]) == {"setting"}


def test_a_past_approval_counts_after_its_curator_leaves_the_group(tmp_path: Path) -> None:
    # Curators are chosen explicitly here: the review rules are the subject.
    settings = mongo_test_settings(
        tmp_path,
        extra_configuration=CREATOR_CURATES_NOTHING,
    )
    try:
        with TestClient(application.create_app(settings)) as client:
            _past_approval_counts(client)
    finally:
        release_test_database(settings)


def _past_approval_counts(client: TestClient) -> None:
    project_id, administrator, administrator_id, reader = _project_with_reader(client)
    let_sole_curators_merge(client, administrator, project_id, "data_model", "governance")
    reader_id = _user_id(client, reader)
    curate_kind(client, administrator, project_id, administrator_id, "ontology_module")
    questions = curate_kind(client, administrator, project_id, reader_id, "competency_question")
    proposed = client.post(
        f"/api/projects/{project_id}/content/change-sets",
        headers=administrator,
        json={
            "title": "Core and a question",
            "edits": [
                {
                    "operation": "create",
                    "content": {
                        "kind": "ontology_module",
                        "name": "Fictional core",
                        "turtle": CORE_TURTLE,
                    },
                },
                {
                    "operation": "create",
                    "content": {
                        "kind": "competency_question",
                        "question": "Which fictional persons are there?",
                        "sparql": "SELECT ?person WHERE { ?person a ?type }",
                        "example_answer": None,
                        "expected_result": {"kind": "at_least_one_solution"},
                        "tags": [],
                    },
                },
            ],
        },
    ).json()
    change_set = f"/api/content/change-sets/{proposed['change_set']['change_set_id']}"
    head = proposed["head"]
    approved = client.post(
        f"{change_set}/decisions", headers=reader, json={"kind": "approve", "reviewed_head": head}
    )
    assert approved.status_code == 200, approved.text
    decision = approved.json()["decisions"][0]
    assert decision["reviewer_grants"] == [f"group:{questions}:competency_question"]

    removed = client.delete(
        f"/api/accounts/groups/{questions}/members/{reader_id}", headers=administrator
    )
    assert removed.status_code == 204, removed.text

    # What's done is done: the question stays approved by its curator of that day.
    merged = client.post(
        f"{change_set}/merge",
        headers=administrator,
        json={"reviewed_head": head, "reason": "Approved while curated."},
    )
    assert merged.status_code == 200, merged.text
    assert merged.json()["review"]["change_set"]["state"] == "merged"

    history = client.get(f"/api/projects/{project_id}/permission-history", headers=administrator)
    changes = [
        (event["change"], event["user"]["user_id"])
        for event in history.json()
        if event["user"] is not None  # rule records concern no one person
    ]
    assert ("group_member_added", reader_id) in changes
    assert changes[-1] == ("group_member_removed", reader_id)
    then = client.get(
        f"/api/projects/{project_id}/permissions",
        headers=administrator,
        params={
            "at": decision["at"],
            "item_kind": "competency_question",
            "item_id": _question_item(proposed),
        },
    ).json()
    assert [person["user_id"] for person in then["item_curators"]] == [reader_id]
    _assert_problem(
        client.get(f"/api/projects/{project_id}/permission-history", headers=reader),
        403,
        "permission_denied",
    )


def _user_id(client: TestClient, headers: dict[str, str]) -> str:
    current = client.get("/api/accounts/sessions/current", headers=headers)
    assert current.status_code == 200, current.text
    user_id: str = current.json()["user"]["id"]
    return user_id


def _question_item(proposed: dict[str, object]) -> str:
    items = proposed["items"]
    assert isinstance(items, list)
    return next(str(item["item_id"]) for item in items if item["kind"] == "competency_question")
