"""A project ready for its first reading round, for opening one in the browser (knowledge-data.md,
"As built: reading rounds"), staged for `just sandbox walk` (`walks/reading-round-opening.json`).

    python -m tests.e2e.reading_round_opening_world --sandbox-stage

`reading_round_world`'s project before its round: Ortwin's vita (two regests) and Berta's
entry, their results recorded in the world's Run, both label lists, and Rita, Clara and Theo
as Readers. A second Run, "Regests, second pass", records a newer result for Ortwin's first
regest and for Berta's, so the lead chooses between two results there. No round is open.
Fictional people and texts only.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

from dmw.kernel.json_forms import compact_json_text
from tests.api.threads_setup import _ok
from tests.e2e.reading_round_world import BERTA_FIRST, ORTWIN_FIRST, _record, prepared
from tests.e2e.sandbox_seed import Seed, staged_in_process
from tests.support import at, facts_of

if TYPE_CHECKING:
    from fastapi.testclient import TestClient


def stage(client: TestClient) -> Seed:
    ready = prepared(client, in_its_run=True)
    world = ready.world
    facts = facts_of(world.thread_body)
    bindings, settings = facts["bindings"], facts["settings"]
    assert isinstance(bindings, dict)
    assert isinstance(settings, dict)
    second_pass = _ok(
        client.post(
            f"/api/projects/{world.project_id}/threads",
            json={
                "title": "Regests, second pass",
                "workflow": at(facts, "projection", "workflow", "reference"),
                "bindings": bindings,
                "settings": settings,
                "client_request_id": "start-second-pass",
            },
            headers=world.headers,
        ),
        201,
    )
    for document, said in (("ortwin", ORTWIN_FIRST), ("berta", BERTA_FIRST)):
        _record(
            client,
            world,
            corpus_version=ready.corpus_version,
            document=ready.documents[document],
            said=said,
            entry=7 if document == "ortwin" else 9,
            run=second_pass,
            days_later=1,
        )
    pages = {"documents": "/documents", "open": "/documents/reading-rounds/new"}
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names its pages
    return Seed({"administrator": ready.administrator, **ready.readers}, pages)


if __name__ == "__main__":
    sys.exit(staged_in_process(stage))
