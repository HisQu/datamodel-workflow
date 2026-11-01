"""Spec: seed-format / ADR-0027: review history round-trips with stable account
attribution and exact source heads, without acquiring local approval power.
"""

from __future__ import annotations

from typing import TYPE_CHECKING
from urllib.parse import parse_qs, urlsplit

import pytest

from dmw.accounts import EmailTemplate, RecordingEmailSender, SystemGroup
from dmw.api.resources import ApplicationResources
from dmw.content.public.project import read_item_file
from dmw.seeding import DmwApiClient, read_process_seed, seed_processes
from dmw.seeding.saved_runs import recorded_change_set
from dmw.seeding.seed_export import ItemSelection, export_items
from tests.api.account_signup import verify_and_approve
from tests.api.project_groups import curate_kind, starter_group_in
from tests.seed.seed_files import SEED_DIRECTORY
from tests.seeding.in_process import (
    CURATOR_EMAIL,
    PASSWORD,
    TestClientTransport,
    running_application,
)

if TYPE_CHECKING:
    from pathlib import Path

    from fastapi.testclient import TestClient
    from pydantic import JsonValue


def _object(value: JsonValue) -> dict[str, JsonValue]:
    assert isinstance(value, dict)
    return value


def _verify_existing_account(client: TestClient, api: DmwApiClient) -> None:
    resources = client.app_state["application_resources"]
    assert isinstance(resources, ApplicationResources)
    assert client.portal is not None
    api.json("POST", "/accounts/password-resets", json_body={"email": CURATOR_EMAIL})
    client.portal.call(resources.accounts.email_outbox.wait_until_sent)
    sender = resources.accounts.email_sender
    assert isinstance(sender, RecordingEmailSender)
    mail = next(m for m in reversed(sender.recorded) if m.template is EmailTemplate.PASSWORD_RESET)
    token = parse_qs(urlsplit(mail.link).query)["token"][0]
    response = client.post(
        "/api/accounts/password-resets/confirmation",
        json={"token": token, "new_password": PASSWORD},
    )
    assert response.status_code == 204, response.text
    api.log_in(CURATOR_EMAIL, PASSWORD)


def _reviewer(client: TestClient, api: DmwApiClient, project: str) -> DmwApiClient:
    invitation = _object(
        api.json(
            "POST",
            "/accounts/invitations",
            json_body={
                "email": "bo.reviewer@example.invalid",
                "account_role": "member",
                "groups": [
                    starter_group_in(
                        api.json("GET", f"/projects/{project}/access"), SystemGroup.CONTRIBUTORS
                    )
                ],
            },
        )
    )
    accepted = client.post(
        "/api/accounts/invitations/acceptance",
        json={
            "acceptance_token": invitation["acceptance_token"],
            "password": PASSWORD,
            "display_name": "Bo Reviewer",
        },
    )
    assert accepted.status_code == 201, accepted.text
    bo_id = accepted.json()["user"]["id"]
    started = client.post(
        "/api/accounts/sessions",
        json={"email": CURATOR_EMAIL, "password": PASSWORD, "transport": "bearer"},
    )
    assert started.status_code == 201, started.text
    administrator = {"Authorization": f"Bearer {started.json()['session_token']}"}
    # An administrator's invitation needs no approval (F133, PP-D1): Bo confirms the email.
    verify_and_approve(client, "bo.reviewer@example.invalid", administrator)
    curate_kind(client, administrator, project, bo_id, "artifact")
    bo = DmwApiClient(TestClientTransport(client))
    bo.log_in("bo.reviewer@example.invalid", PASSWORD)
    return bo


@pytest.mark.mongo_integration
def test_reviews_round_trip_match_verified_accounts_and_invite_reviewers(
    client: TestClient,
    tmp_path: Path,
) -> None:
    api = DmwApiClient(TestClientTransport(client))
    api.log_in(CURATOR_EMAIL, PASSWORD)
    project = api.create_project("Fictional reviewed project").id
    bo = _reviewer(client, api, project)
    item_file = read_item_file(
        (SEED_DIRECTORY / "items/artifacts/register-abbreviations.json").read_bytes()
    )
    proposed = api.propose_change_set(
        project,
        "A reviewed fixture",
        [
            {
                "operation": "create",
                "item_id": str(item_file.item_id),
                "content": item_file.content.model_dump(mode="json"),
            }
        ],
    )
    source_id = proposed.change_set.change_set_id
    bo.json(
        "POST",
        f"/content/change-sets/{source_id}/decisions",
        json_body={
            "kind": "approve",
            "reviewed_head": proposed.head,
            "comment": "Checked the fictional entries.",
        },
    )
    api.merge(source_id, proposed.head, "Reviewed fixture accepted.")
    original = recorded_change_set(api, source_id)
    assert original.review_history is not None
    assert original.review_history.author.email == CURATOR_EMAIL
    assert any(
        d.reviewer.display_name == "Bo Reviewer" and d.kind == "approve"
        for d in original.review_history.decisions
    )
    exported = tmp_path / "exported"
    export_items(
        api,
        project_name="Fictional reviewed project",
        selection=ItemSelection.parse("all"),
        seed_directory=exported,
        with_history=True,
    )
    raw = "".join(p.read_text(encoding="utf-8") for p in (exported / "history").glob("*.json"))
    assert "password" not in raw
    assert "acceptance_token" not in raw
    target_path = tmp_path / "target"
    target_path.mkdir()
    with running_application(target_path, verify_administrator=False) as target:
        other = DmwApiClient(TestClientTransport(target))
        own = other.log_in(CURATOR_EMAIL, PASSWORD)
        seed = read_process_seed(exported)
        report = seed_processes(other, seed, project_name="Restored project", user=own)
        replay = next(
            c
            for c in other.change_sets(report.project_id, state="merged")
            if c.title == original.replay_title
        )
        restored = _object(
            other.json(
                "POST",
                f"/content/change-sets/{replay.change_set_id}/review-history",
                json_body=original.review_history.model_dump(mode="json"),
            )
        )
        history = _object(restored["history"])
        assert _object(history["author"])["account_id"] is None
        assert _object(history["author"])["mapping"] == "unmatched"
        accounts = other.json("GET", "/accounts/users")
        assert isinstance(accounts, list)
        assert len(accounts) == 2
        invited = next(
            _object(a) for a in accounts if _object(a)["email"] == "bo.reviewer@example.invalid"
        )
        assert invited["state"] == "pending_verification"
        assert invited["account_role"] == "member"
        assert invited["invited"] is True
        assert [_object(a)["invited"] for a in accounts].count(True) == 1
        local = _object(other.json("GET", f"/content/change-sets/{replay.change_set_id}/review"))
        decisions = local["decisions"]
        assert isinstance(decisions, list)
        assert all(_object(d)["reviewer"] != invited["id"] for d in decisions)
        assert other.log_in(CURATOR_EMAIL, PASSWORD).id == own.id
        _verify_existing_account(target, other)
        displayed = _object(
            other.json("GET", f"/content/change-sets/{replay.change_set_id}/review")
        )
        matched = _object(_object(displayed["historical_review"])["author"])
        assert matched["account_id"] == own.id
        assert matched["mapping"] == "matched"
        assert (
            recorded_change_set(other, replay.change_set_id).review_history
            == original.review_history
        )
        assert (
            seed_processes(other, seed, project_name="Restored project", user=own).items_added == 0
        )


@pytest.mark.mongo_integration
@pytest.mark.parametrize("proof_conflict", [False, True])
def test_repeated_normalized_email_cannot_bypass_a_missing_source_proof(
    client: TestClient,
    *,
    proof_conflict: bool,
) -> None:
    """Spec: portable actor matching uses normalized email and checks every occurrence."""
    api = DmwApiClient(TestClientTransport(client))
    user = api.log_in(CURATOR_EMAIL, PASSWORD)
    project = api.create_project("Fictional actor mapping").id
    item = read_item_file(
        (SEED_DIRECTORY / "items/artifacts/register-abbreviations.json").read_bytes()
    )
    proposed = api.propose_change_set(
        project,
        "Actor mapping fixture",
        [
            {
                "operation": "create",
                "item_id": str(item.item_id),
                "content": item.content.model_dump(mode="json"),
            }
        ],
    )
    own_id = proposed.change_set.change_set_id
    api.merge(own_id, proposed.head, "Recorded fixture decision.")
    recorded = recorded_change_set(api, own_id)
    assert recorded.review_history is not None
    body = recorded.review_history.model_dump(mode="json")
    body["author"]["email"] = CURATOR_EMAIL.upper()
    if proof_conflict:
        body["decisions"][0]["reviewer"]["email_verified"] = False
    restored = _object(
        api.json("POST", f"/content/change-sets/{own_id}/review-history", json_body=body)
    )
    author = _object(_object(restored["history"])["author"])
    assert author["account_id"] == (None if proof_conflict else user.id)
    assert author["mapping"] == ("unmatched" if proof_conflict else "matched")
    accounts = api.json("GET", "/accounts/users")
    assert isinstance(accounts, list)
    assert len(accounts) == 1


@pytest.mark.mongo_integration
def test_project_readers_see_historical_names_and_non_admin_owners_still_record(
    client: TestClient,
) -> None:
    """Spec: review of d1727b82: only administrators see historical actors' emails and how
    they map to accounts here; a non-admin owner's recording leaves history unknown."""
    api = DmwApiClient(TestClientTransport(client))
    api.log_in(CURATOR_EMAIL, PASSWORD)
    project = api.create_project("Fictional imported history").id
    bo = _reviewer(client, api, project)
    item = read_item_file(
        (SEED_DIRECTORY / "items/artifacts/register-abbreviations.json").read_bytes()
    )
    proposed = bo.propose_change_set(
        project,
        "A contributor's fixture",
        [
            {
                "operation": "create",
                "item_id": str(item.item_id),
                "content": item.content.model_dump(mode="json"),
            }
        ],
    )
    change_set_id = proposed.change_set.change_set_id
    assert recorded_change_set(bo, change_set_id).review_history is None
    history = recorded_change_set(api, change_set_id).review_history
    assert history is not None
    api.json(
        "POST",
        f"/content/change-sets/{change_set_id}/review-history",
        json_body=history.model_dump(mode="json"),
    )

    def author_as(reader: DmwApiClient) -> dict[str, JsonValue]:
        review = _object(reader.json("GET", f"/content/change-sets/{change_set_id}/review"))
        return _object(_object(review["historical_review"])["author"])

    assert author_as(bo) == {
        "display_name": "Bo Reviewer",
        "email": None,
        "account_id": None,
        "mapping": None,
    }
    shown_to_admin = author_as(api)
    assert shown_to_admin["email"] == "bo.reviewer@example.invalid"
    assert shown_to_admin["mapping"] is not None
