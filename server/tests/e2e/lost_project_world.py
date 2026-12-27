"""A project whose people lose it while its pages are open, for `just sandbox walk` (web-app.md
WA-15).

    python -m tests.e2e.lost_project_world --sandbox-stage

Stages, against the started app: Ada Curator, the first administrator, makes the Fictional
chronicle; Rita Lesefeld, Clara Muster and Konrad Quellenfeld manage it, in its Administrators;
Theo Textkritik and Bruno Beispiel read it, in its Readers, and are in no other project. A walk
has Clara and Konrad each take a reader out, lose the project themselves and press Undo; and each
reader, with its pages open, open one more thing there. Pages: `skill` (a skill the project pins),
`workflows` and `access`. Fictional people only.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING
from urllib.parse import quote

from dmw.accounts import ProjectRole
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
from tests.support import each

if TYPE_CHECKING:
    from dmw.seeding import DmwApiClient


def _stage(api: DmwApiClient, setup_token: str) -> Seed:
    ada = first_administrator(api, ADA, setup_token)
    administrator = signed_in(api, ada)
    administrator.wait_for_dmw_library()
    chronicle = text_at(
        administrator.json("POST", "/projects", json_body={"name": "Fictional chronicle"}), "id"
    )
    skills = administrator.json(
        "GET", f"/projects/{chronicle}/content/library/search", query={"kinds": "skill"}
    )
    skill = quote(text_at(each(skills, "items")[0], "reference"), safe="@")
    manages = Membership(chronicle, ProjectRole.PROJECT_ADMINISTRATOR)
    reads = Membership(chronicle, ProjectRole.READER)
    return Seed(
        {
            "administrator": ada,
            "lead": approved_member(administrator, RITA, manages),
            "second-lead": approved_member(administrator, CLARA, manages),
            "third-lead": approved_member(administrator, KONRAD, manages),
            "reader": approved_member(administrator, THEO, reads),
            "second-reader": approved_member(administrator, BRUNO, reads),
        },
        {
            "skill": f"/p/{chronicle}/items/{skill}",
            "workflows": f"/p/{chronicle}/workflows",
            "access": f"/p/{chronicle}/settings/access",
        },
    )


if __name__ == "__main__":
    sys.exit(staged_over_api(_stage))
