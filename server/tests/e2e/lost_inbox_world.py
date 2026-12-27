"""Requests waiting in two projects, one of which their lead loses while the other's Runs are open,
for `just sandbox walk` (web-app.md WA-15).

    python -m tests.e2e.lost_inbox_world --sandbox-stage

Stages, against the started app: Ada Curator, the first administrator, makes the Fictional
chronicle and the Fictional workshop; Clara Muster manages both, in their Administrators; Bruno
Beispiel and Theo Textkritik are in no project, and ask to read the chronicle and the workshop. A
walk has Ada take Clara out of the chronicle while Clara's windows show the workshop's Runs.
Pages: `workshop-runs` and `chronicle-access`. Fictional people only.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

from dmw.accounts import ProjectRole
from dmw.accounts.domain.permission_sets import STARTER_GROUP_OF_ROLE
from tests.api.project_groups import starter_group_in
from tests.e2e.sandbox_cast import ADA, BRUNO, CLARA, THEO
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
    chronicle, workshop = (
        text_at(administrator.json("POST", "/projects", json_body={"name": name}), "id")
        for name in ("Fictional chronicle", "Fictional workshop")
    )
    manages = ProjectRole.PROJECT_ADMINISTRATOR
    clara = approved_member(administrator, CLARA, Membership(chronicle, manages))
    managers = starter_group_in(
        administrator.json("GET", f"/projects/{workshop}/access"), STARTER_GROUP_OF_ROLE[manages]
    )
    administrator.json(
        "POST", f"/accounts/groups/{managers}/members", json_body={"user_id": clara.user_id}
    )
    for person, project in ((BRUNO, chronicle), (THEO, workshop)):
        signed_in(api, approved_member(administrator, person)).json(
            "POST", "/accounts/access-requests", json_body={"project_id": project, "needs": "view"}
        )
    return Seed(
        {"administrator": ada, "lead": clara},
        {
            "workshop-runs": f"/p/{workshop}/threads",
            "chronicle-access": f"/p/{chronicle}/settings/access",
        },
    )


if __name__ == "__main__":
    sys.exit(staged_over_api(_stage))
