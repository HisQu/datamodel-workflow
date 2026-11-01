"""Complete fictional invitees' verification and approval in HTTP integration fixtures."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final
from urllib.parse import parse_qs, urlsplit

from dmw.accounts import EmailTemplate, RecordingEmailSender
from dmw.api.resources import ApplicationResources

if TYPE_CHECKING:
    from collections.abc import Sequence

    from fastapi.testclient import TestClient

INVITEE_PASSWORD: Final = "correct horse battery staple"  # noqa: S105 - fictional
"""The password every invitee `signed_in_invitee` makes chooses."""


def verify_and_approve(client: TestClient, email: str, administrator: dict[str, str]) -> None:
    resources = client.app_state["application_resources"]
    assert isinstance(resources, ApplicationResources)
    assert client.portal is not None
    client.portal.call(resources.accounts.email_outbox.wait_until_sent)
    sender = resources.accounts.email_sender
    assert isinstance(sender, RecordingEmailSender)
    mail = next(
        mail
        for mail in reversed(sender.recorded)
        if mail.to == email and mail.template is EmailTemplate.EMAIL_VERIFICATION
    )
    token = parse_qs(urlsplit(mail.link).query)["token"][0]
    verified = client.post("/api/accounts/email-verifications/confirmation", json={"token": token})
    assert verified.status_code == 200, verified.text
    if verified.json()["account_state"] == "active":
        return  # An administrator's invitation needs no approval (F133, PP-D1).
    pending = client.get("/api/accounts/users/pending", headers=administrator)
    assert pending.status_code == 200, pending.text
    user = next(user for user in pending.json() if user["email"] == email)
    approved = client.post(f"/api/accounts/users/{user['id']}/approve", headers=administrator)
    assert approved.status_code == 200, approved.text


def signed_in_invitee(
    client: TestClient,
    inviter: dict[str, str],
    email: str,
    display_name: str,
    groups: Sequence[str] = (),
) -> tuple[dict[str, str], str]:
    """Someone `inviter` invites carrying `groups` (GS-7), accepted, active and signed in with a
    bearer session: their headers and account ID."""
    invited = client.post(
        "/api/accounts/invitations",
        headers=inviter,
        json={"email": email, "account_role": "member", "groups": list(groups)},
    )
    assert invited.status_code == 201, invited.text
    accepted = client.post(
        "/api/accounts/invitations/acceptance",
        json={
            "acceptance_token": invited.json()["acceptance_token"],
            "password": INVITEE_PASSWORD,
            "display_name": display_name,
        },
    )
    assert accepted.status_code == 201, accepted.text
    verify_and_approve(client, email, inviter)
    session = client.post(
        "/api/accounts/sessions",
        json={"email": email, "password": INVITEE_PASSWORD, "transport": "bearer"},
    )
    assert session.status_code == 201, session.text
    body = session.json()
    return {"Authorization": f"Bearer {body['session_token']}"}, str(body["session"]["user"]["id"])
