"""The sandbox's staged worlds (tests/e2e/sandbox_seed.py): the people a world makes can sign in
with what its files say, in the starter group of the project role the world gave them
(permissions revision 3, GS-5)."""

from __future__ import annotations

import json
import sys
from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from dmw.accounts import ProjectRole
from dmw.api.application import create_app
from dmw.kernel.config.loader import LOCAL_CONFIGURATION_FILE_ENVIRONMENT_VARIABLE
from dmw.seeding import DmwApiClient
from tests.api.threads_setup import build_api_world
from tests.content.mongo_support import SETUP_TOKEN, mongo_test_settings, release_test_database
from tests.e2e.sandbox_seed import (
    ACCOUNTS_FILE,
    ADA,
    KONRAD,
    PAGES_FILE,
    SEED_OUT_VARIABLE,
    STAGE_FLAG,
    Membership,
    Seed,
    administrator,
    approved_member,
    first_administrator,
    signed_in,
    staged_in_process,
    text_at,
)
from tests.seeding.in_process import TestClientTransport
from tests.support import at, clear_dmw_environment, each

if TYPE_CHECKING:
    from pathlib import Path

pytestmark = pytest.mark.mongo_integration


def test_people_made_over_the_api_sign_in_in_their_roles_groups(tmp_path: Path) -> None:
    settings = mongo_test_settings(tmp_path)
    try:
        with TestClient(create_app(settings)) as client:
            api = DmwApiClient(TestClientTransport(client))
            ada = first_administrator(api, ADA, SETUP_TOKEN)
            admin = signed_in(api, ada)
            project = text_at(admin.json("POST", "/projects", json_body={"name": "Register"}), "id")
            konrad = approved_member(admin, KONRAD, Membership(project, ProjectRole.CONTRIBUTOR))

            assert signed_in(api, konrad).signed_in_user().id == konrad.user_id
            access = admin.json("GET", f"/projects/{project}/access")
            (contributors,) = (
                group for group in each(access, "groups") if at(group, "system") == "contributors"
            )
            assert konrad.user_id in each(contributors, "member_ids")
    finally:
        release_test_database(settings)


def test_a_staged_world_leaves_files_its_walk_signs_in_with(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    clear_dmw_environment(monkeypatch)
    settings = mongo_test_settings(tmp_path)
    out = tmp_path / "seed"
    # The configuration file the settings came from, as the sandbox names its server's.
    monkeypatch.setenv(LOCAL_CONFIGURATION_FILE_ENVIRONMENT_VARIABLE, str(tmp_path / "local.toml"))
    monkeypatch.setenv(SEED_OUT_VARIABLE, str(out))
    monkeypatch.setattr(sys, "argv", ["world", STAGE_FLAG])

    def stage(client: TestClient) -> Seed:
        world = build_api_world(client)
        return Seed({"administrator": administrator(world)}, {"run": f"/threads/{world.thread_id}"})

    try:
        assert staged_in_process(stage) == 0
        person = json.loads((out / ACCOUNTS_FILE).read_text(encoding="utf-8"))["administrator"]
        run_page = json.loads((out / PAGES_FILE).read_text(encoding="utf-8"))["run"]
        with TestClient(create_app(settings)) as served:
            api = DmwApiClient(TestClientTransport(served))
            api.log_in(person["email"], person["password"])
            # The Run's page is its API path too; reading it fails unless she may see it.
            api.json("GET", run_page)
    finally:
        release_test_database(settings)
