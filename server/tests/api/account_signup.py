"""Complete fictional invitees' verification and approval in HTTP integration fixtures."""

from __future__ import annotations

from typing import TYPE_CHECKING
from urllib.parse import parse_qs, urlsplit

from dmw.accounts import EmailTemplate, RecordingEmailSender
from dmw.api.resources import ApplicationResources

if TYPE_CHECKING:
    from fastapi.testclient import TestClient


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
