"""A world for `just sandbox walk` of the installation's fail-safes (accounts.md SU-1;
scripts/sandbox_runner/walks/installation-guards.json).

    python -m tests.e2e.installation_guards_world --sandbox-stage

Stages, against the started app: Ada Curator as the first administrator and Konrad
Quellenfeld as a member who may create projects, so the installation holds two accounts, and
Ada's project with one empty corpus, whose Documents page is `documents`. The walk sets the
account limit to two itself. Fictional people only.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING
from urllib.parse import quote

from tests.api.threads_setup import SEGMENTATION
from tests.e2e.sandbox_cast import ADA, KONRAD
from tests.e2e.sandbox_seed import (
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
    konrad = approved_member(administrator, KONRAD)
    project = text_at(
        administrator.json("POST", "/projects", json_body={"name": "Letters of Sonstwo"}), "id"
    )
    administrator.json(
        "POST",
        f"/projects/{project}/corpora",
        json_body={"name": "Letters", "segmentation": SEGMENTATION},
    )
    pages = {"documents": f"/p/{quote(project, safe='@')}/documents"}
    return Seed({"administrator": ada, "member": konrad}, pages)


if __name__ == "__main__":
    sys.exit(staged_over_api(_stage))
