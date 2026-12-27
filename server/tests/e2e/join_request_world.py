"""An installation where two people in no project ask to join one, for `just sandbox walk`
(FR-ACCESS-5; accounts.md GS-8; Johannes, 15 Dec 15:57: "verification can come from people
asking access to a proejct").

    python -m tests.e2e.join_request_world --sandbox-stage

Stages, against the started app: Ada Curator, the first administrator, makes the Fictional
chronicle; Rita Lesefeld manages it, in its Administrators; Bruno Beispiel and Clara Muster have
accounts and are in no project; Theo Textkritik reads the chronicle, in its Readers. A walk has
Bruno and Clara open the chronicle's address, which someone gave them, and ask to join there; Rita
grants on the project's Access page; they open the address again in the same window. Rita then takes
Theo out of the Readers while his window shows the chronicle, and the window names it no longer.
Pages: `projects`, `chronicle` (its documents), `chronicle-access` and `accounts`, from where Ada
puts people in no project into it (F127). Fictional people only.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

from dmw.accounts import ProjectRole
from tests.e2e.sandbox_cast import ADA, BRUNO, CLARA, RITA, THEO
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


def _stage(api: DmwApiClient, setup_token: str) -> Seed:
    ada = first_administrator(api, ADA, setup_token)
    administrator = signed_in(api, ada)
    administrator.wait_for_dmw_library()
    chronicle = text_at(
        administrator.json("POST", "/projects", json_body={"name": "Fictional chronicle"}), "id"
    )
    lead = approved_member(
        administrator, RITA, Membership(chronicle, ProjectRole.PROJECT_ADMINISTRATOR)
    )
    return Seed(
        {
            "administrator": ada,
            "lead": lead,
            "newcomer": approved_member(administrator, BRUNO),
            "second-newcomer": approved_member(administrator, CLARA),
            "reader": approved_member(
                administrator, THEO, Membership(chronicle, ProjectRole.READER)
            ),
        },
        {
            "projects": "/projects",
            "chronicle": f"/p/{chronicle}/documents",
            "chronicle-access": f"/p/{chronicle}/settings/access",
            "accounts": "/administration/accounts",
        },
    )


if __name__ == "__main__":
    sys.exit(staged_over_api(_stage))
