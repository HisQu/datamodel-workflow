"""A project whose lead, no installation administrator, looks after its open invitations and the
curators of single items, for `just sandbox walk` (accounts.md, "List / revoke invitations" and
"Assign, list, remove item curators").

    python -m tests.e2e.access_page_world --sandbox-stage

Stages, against the started app: Ada Curator, the first administrator, makes the Fictional chronicle
and the Fictional ledger; Rita Lesefeld manages the chronicle and only that; Theo Textkritik
contributes to it, and his prompt "Read a fictional charter" is merged there. Open are invitations
of Bruno Beispiel and Clara Muster into the chronicle, of Konrad Quellenfeld into the ledger, and
of someone else into no project: Rita may see the first two only. Pages: `access` (the chronicle's
Access page) and `theo` (his access there). Fictional people only.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

from dmw.accounts import ProjectRole, SystemGroup
from tests.api.project_groups import starter_group_in
from tests.e2e.sandbox_cast import ADA, BRUNO, CLARA, KONRAD, RITA, THEO
from tests.e2e.sandbox_seed import (
    Membership,
    Seed,
    approved_member,
    first_administrator,
    signed_in,
    staged_over_api,
    text_at,
)

if TYPE_CHECKING:
    from dmw.seeding import DmwApiClient


def _project(administrator: DmwApiClient, name: str) -> str:
    return text_at(administrator.json("POST", "/projects", json_body={"name": name}), "id")


def _invite(administrator: DmwApiClient, email: str, project_id: str | None) -> None:
    """An invitation nobody accepts, into the project's Readers or into no project."""
    readers = (
        []
        if project_id is None
        else [
            starter_group_in(
                administrator.json("GET", f"/projects/{project_id}/access"), SystemGroup.READERS
            )
        ]
    )
    administrator.json(
        "POST",
        "/accounts/invitations",
        json_body={"email": email, "account_role": "member", "groups": [*readers]},
    )


def _merge_prompt(administrator: DmwApiClient, author: DmwApiClient, project_id: str) -> None:
    prompt = {
        "kind": "prompt",
        "name": "Read a fictional charter",
        "description": "Names each person a fictional charter mentions.",
        "text": "Name each person the charter mentions.",
    }
    proposed = author.json(
        "POST",
        f"/projects/{project_id}/content/change-sets",
        json_body={
            "title": "Add the charter prompt",
            "edits": [{"operation": "create", "content": {**prompt}}],
        },
    )
    head = text_at(proposed, "head")
    reviewed = f"/content/change-sets/{text_at(proposed, 'change_set', 'change_set_id')}"
    administrator.json(
        "POST", f"{reviewed}/decisions", json_body={"kind": "approve", "reviewed_head": head}
    )
    administrator.json(
        "POST",
        f"{reviewed}/merge",
        json_body={"reviewed_head": head, "reason": "A fictional prompt."},
    )


def _stage(api: DmwApiClient, setup_token: str) -> Seed:
    ada = first_administrator(api, ADA, setup_token)
    administrator = signed_in(api, ada)
    administrator.wait_for_dmw_library()
    chronicle = _project(administrator, "Fictional chronicle")
    ledger = _project(administrator, "Fictional ledger")
    lead = approved_member(
        administrator, RITA, Membership(chronicle, ProjectRole.PROJECT_ADMINISTRATOR)
    )
    theo = approved_member(administrator, THEO, Membership(chronicle, ProjectRole.CONTRIBUTOR))
    _merge_prompt(administrator, signed_in(api, theo), chronicle)
    for email, project_id in (
        (BRUNO.email, chronicle),
        (CLARA.email, chronicle),
        (KONRAD.email, ledger),
        ("no.project@example.invalid", None),
    ):
        _invite(administrator, email, project_id)
    access = f"/p/{chronicle}/settings/access"
    return Seed(
        {"administrator": ada, "lead": lead, "theo": theo},
        {"access": access, "theo": f"{access}?person={theo.user_id}"},
    )


if __name__ == "__main__":
    sys.exit(staged_over_api(_stage))
