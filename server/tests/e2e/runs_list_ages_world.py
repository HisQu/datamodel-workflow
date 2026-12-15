"""Runs of different ages, for the walk of the Runs list's order (Johannes, 15 Dec 10:07: "some
runs say 6 days ago some 20 hours ago ... how to sort them by their starting date just like in
t3 code?").

    python -m tests.e2e.runs_list_ages_world --sandbox-stage

Stages, through every real module and a fake connector, with no LLM, four saved Runs its
administrator, Ada Fictional, hosts. Their stored times are then set back in the sandbox's own
database, as if made over the past week; one also carries a recent notice nobody made, which
neither moves nor re-dates it. Started newest first: Draft, Witnesses, Regests, Charter; by last
activity: Draft, Charter, Witnesses, Regests. Fictional people and texts only.
"""

from __future__ import annotations

import os
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Final
from uuid import UUID

from pymongo import MongoClient

from dmw.kernel.config.loader import LOCAL_CONFIGURATION_FILE_ENVIRONMENT_VARIABLE, load_settings
from dmw.threads.persistence.threads import THREADS_COLLECTION_NAME
from tests.api.threads_setup import build_api_world
from tests.e2e.run_actions_world import _on_request, _started
from tests.e2e.sandbox_seed import Seed, administrator, staged_in_process

if TYPE_CHECKING:
    from fastapi.testclient import TestClient

HOUR: Final = timedelta(hours=1)
AGES: Final[dict[str, dict[str, timedelta]]] = {
    "Read the 1450 charter": {"created_at": 144 * HOUR, "latest_turn_finished_at": 2 * HOUR},
    "Check the abbey's witness list": {"created_at": 20 * HOUR, "last_entry_at": HOUR / 12},
    "Compare two regests": {"created_at": 72 * HOUR, "latest_turn_requested_at": 26 * HOUR},
    "Draft the place index": {"created_at": HOUR * 2 / 3},
}
"""Each Run's stored times, as how long ago; `last_entry_at` alone is a notice's."""


def _stage(client: TestClient) -> Seed:
    world = build_api_world(client)
    workflow, version = _on_request(client, world)
    runs = {
        title: _started(
            client, world, key=f"age-{number}", title=title, workflow=workflow, version=version
        )
        for number, title in enumerate(AGES)
    }
    settings = load_settings(
        local_configuration_file=Path(os.environ[LOCAL_CONFIGURATION_FILE_ENVIRONMENT_VARIABLE])
    )
    now = datetime.now(UTC)
    url = settings.mongo.connection_url.get_secret_value()
    with MongoClient[dict[str, object]](url, uuidRepresentation="standard") as mongo:
        threads = mongo[settings.mongo.database_name][THREADS_COLLECTION_NAME]
        for title, ages in AGES.items():
            times = {field: now - age for field, age in ages.items()}
            times.setdefault("last_entry_at", max(times.values()))
            assert (
                threads.update_one({"_id": UUID(runs[title])}, {"$set": times}).matched_count == 1
            )
    return Seed(
        {"administrator": administrator(world)},
        {"runs": f"/threads/{runs['Draft the place index']}"},
    )


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage))
