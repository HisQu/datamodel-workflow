"""Reading rounds as their leads, a curator who leads none and a reader see them
(knowledge-data.md, "Who reads and manages what"), staged for `just sandbox walk`
(`walks/reading-round-leads.json`).

    python -m tests.e2e.reading_round_leads_world --sandbox-stage

`reading_round_world`'s project, and in it three rounds Ada Fictional opened: "Spring round",
open and blind, which Ada and Rita lead and Clara and Theo read, where Clara has judged one
statement; "Second round", open, which Clara reads; and "Pilot round", closed. Konrad
Quellenfeld curates the project's knowledge data, so may run reading rounds, and is named in no
round. Fictional people and texts only.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

from dmw.accounts import ProjectRole
from dmw.data import KNOWLEDGE_DATA_CURATION_KIND
from dmw.kernel.json_forms import compact_json_text
from dmw.seeding import DmwApiClient
from tests.api.project_groups import curate_kind
from tests.api.threads_setup import _ok
from tests.e2e.reading_round_world import Prepared, prepared
from tests.e2e.sandbox_cast import KONRAD
from tests.e2e.sandbox_seed import Membership, Seed, approved_member, staged_in_process, text_at
from tests.seeding.in_process import TestClientTransport

if TYPE_CHECKING:
    from fastapi.testclient import TestClient
    from pydantic import JsonValue


def _opened(client: TestClient, ready: Prepared, title: str, *readers: str) -> str:
    world = ready.world
    body: JsonValue = {
        "title": title,
        "annotators": [ready.readers[name].user_id for name in readers],
        "documents": [{"sources": [ready.first]}, {"sources": [ready.bertas]}],
        "error_types": ready.error_types,
        "slot_types": ready.slot_types,
    }
    rounds = f"/api/projects/{world.project_id}/knowledge-data/reading-rounds"
    return text_at(_ok(client.post(rounds, json=body, headers=world.headers), 201), "round_id")


def stage(client: TestClient) -> Seed:
    ready = prepared(client)
    world, readers = ready.world, ready.readers
    api = DmwApiClient(TestClientTransport(client))
    api.log_in(ready.administrator.person.email, ready.administrator.password)
    konrad = approved_member(api, KONRAD, Membership(world.project_id, ProjectRole.READER))
    curate_kind(
        client, world.headers, world.project_id, konrad.user_id, KNOWLEDGE_DATA_CURATION_KIND
    )
    paths = "/api/knowledge-data/reading-rounds/"
    pilot = _opened(client, ready, "Pilot round", "clara")
    _ok(client.post(f"{paths}{pilot}/close", headers=world.headers))
    second = _opened(client, ready, "Second round", "clara")
    spring = _opened(client, ready, "Spring round", "clara", "theo")
    both: list[JsonValue] = [readers["clara"].user_id, readers["theo"].user_id]
    people: JsonValue = {
        "leads": [ready.administrator.user_id, readers["rita"].user_id],
        "readers": [both, both],
    }
    assert client.put(f"{paths}{spring}/people", json=people, headers=world.headers).is_success
    clara = DmwApiClient(TestClientTransport(client))
    clara.log_in(readers["clara"].person.email, readers["clara"].password)
    verdict: JsonValue = {"number": 1, "verdict": "accept"}
    clara.json(
        "PUT", f"/knowledge-data/reading-rounds/{spring}/documents/1/verdicts", json_body=verdict
    )
    rounds = "/documents/reading-rounds/"
    pages = {
        "documents": "/documents",
        "spring": f"{rounds}{spring}",
        "second": f"{rounds}{second}",
    }
    pages |= {"spring-1": f"{rounds}{spring}/1", "pilot": f"{rounds}{pilot}"}
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names the rounds
    return Seed({"administrator": ready.administrator, "konrad": konrad, **readers}, pages)


if __name__ == "__main__":
    sys.exit(staged_in_process(stage))
