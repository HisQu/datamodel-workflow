"""The rerun-round world (tests/e2e/rerun_round_world.py) as the demo finds it: Ada's Run waits
at its review, which offers a talk with the agent, and the round Ada leads reads that Run's
result with the demo cast as its readers. MongoDB; fictional people and texts only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from dmw.api.application import create_app
from tests.api.routes.data.test_instance_data_routes import IRI_BASE
from tests.api.threads_setup import SERVER_ORIGIN, _ok
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.e2e.rerun_round_world import stage
from tests.support import at, each

if TYPE_CHECKING:
    from pathlib import Path

pytestmark = pytest.mark.mongo_integration


def test_the_round_reads_the_result_of_a_run_waiting_at_its_review(tmp_path: Path) -> None:
    settings = mongo_test_settings(
        tmp_path,
        extra_configuration=(
            f'[threads.connector_hub]\npublic_origin = "{SERVER_ORIGIN}"\n'
            f'[data.identifiers]\niri_base = "{IRI_BASE}"\n'
        ),
    )
    try:
        with TestClient(create_app(settings)) as client:
            seed = stage(client)
            ada = seed.accounts["administrator"]
            session = {"email": ada.person.email, "password": ada.password, "transport": "bearer"}
            token = at(
                _ok(client.post("/api/accounts/sessions", json=session), 201), "session_token"
            )
            headers = {"Authorization": f"Bearer {token}"}
            run_id = seed.pages["run"].rsplit("/", 1)[1]
            run = _ok(client.get(f"/api/threads/{run_id}", headers=headers))
            round_id = seed.pages["round"].rsplit("/", 1)[1]
            opened = _ok(
                client.get(f"/api/knowledge-data/reading-rounds/{round_id}", headers=headers)
            )
    finally:
        release_test_database(settings)

    assert (ada.person.email, ada.person.name) == ("ada.curator@example.invalid", "Ada Curator")
    assert {name: account.person.name for name, account in seed.accounts.items()} == {
        "administrator": "Ada Curator",
        "rita": "Rita Lesefeld",
        "clara": "Clara Muster",
        "theo": "Theo Textkritik",
    }
    waiting = at(run, "facts", "projection", "open_human_step")
    assert at(waiting, "step_key") == "review", "the Run waits at its review"
    assert each(opened, "leads") == [ada.user_id], "Ada leads the round"
    readers = {seed.accounts[name].user_id for name in ("rita", "clara", "theo")}
    assert set(each(opened, "annotators")) == readers
    (document,) = each(opened, "documents")
    (source,) = each(document, "sources")
    assert str(source).startswith(f"{run_id}#"), "the round reads the waiting Run's result"
