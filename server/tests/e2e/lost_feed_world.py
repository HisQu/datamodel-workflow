"""Two projects whose Runs one person follows live, one of which they lose, for `just sandbox walk`
(web-app.md WA-15; threads.md T-15).

    python -m tests.e2e.lost_feed_world --sandbox-stage

Stages, against the started app: Ada Curator, the first administrator, makes the Fictional
chronicle and the Fictional workshop; Clara Muster contributes to both and starts a Run in each. A
walk has Ada take Clara out of the chronicle while Clara's windows follow both.
Pages: `chronicle-runs`, `workshop-runs` and `chronicle-access`; and two calls Clara makes from
another window (a walk's `drop` with `first`), `start-first` and `start-second`, each of which
starts one more Run in the workshop. No Run has a Workflow, so no agent works. Fictional people
only.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

from dmw.accounts import ProjectRole
from dmw.accounts.domain.permission_sets import STARTER_GROUP_OF_ROLE
from dmw.kernel.json_forms import compact_json_text
from tests.api.project_groups import starter_group_in
from tests.e2e.sandbox_cast import ADA, CLARA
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
    from pydantic import JsonValue

    from dmw.seeding import DmwApiClient


def _start(content_version: str, title: str) -> JsonValue:
    """The body that starts a Run `title` without a Workflow."""
    return {
        "title": title,
        "workflow": None,
        "bindings": {"content_version": content_version, "corpus_version": None, "subject": None},
        "settings": None,
        "client_request_id": title.replace(" ", "-"),
    }


def _stage(api: DmwApiClient, setup_token: str) -> Seed:
    ada = first_administrator(api, ADA, setup_token)
    administrator = signed_in(api, ada)
    administrator.wait_for_dmw_library()
    projects = {
        name: text_at(administrator.json("POST", "/projects", json_body={"name": name}), "id")
        for name in ("Fictional chronicle", "Fictional workshop")
    }
    versions = {
        name: text_at(administrator.json("POST", f"/projects/{project}/content"), "latest_version")
        for name, project in projects.items()
    }
    chronicle, workshop = projects.values()
    contributes = ProjectRole.CONTRIBUTOR
    clara = approved_member(administrator, CLARA, Membership(chronicle, contributes))
    contributors = starter_group_in(
        administrator.json("GET", f"/projects/{workshop}/access"),
        STARTER_GROUP_OF_ROLE[contributes],
    )
    administrator.json(
        "POST", f"/accounts/groups/{contributors}/members", json_body={"user_id": clara.user_id}
    )
    lead = signed_in(api, clara)
    for name, title in (
        ("Fictional chronicle", "Date the charters"),
        ("Fictional workshop", "Sort the seals"),
    ):
        lead.json(
            "POST", f"/projects/{projects[name]}/threads", json_body=_start(versions[name], title)
        )
    later = {
        page: compact_json_text(
            {
                "method": "POST",
                "path": f"/api/projects/{workshop}/threads",
                "body": _start(versions["Fictional workshop"], title),
            }
        )
        for page, title in (("start-first", "Weigh the seals"), ("start-second", "Draw the seals"))
    }
    return Seed(
        {"administrator": ada, "member": clara},
        {
            "chronicle-runs": f"/p/{chronicle}/threads",
            "workshop-runs": f"/p/{workshop}/threads",
            "chronicle-access": f"/p/{chronicle}/settings/access",
            **later,
        },
    )


if __name__ == "__main__":
    sys.exit(staged_over_api(_stage))
