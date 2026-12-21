"""A register where one person is named in several parts of several documents, for the walk of
package picked-set (T-17: one Run over the parts a researcher ticks), staged for
`just sandbox walk`.

    python -m tests.e2e.picked_set_world --sandbox-stage

Stages, through every real module, the seeded processes (`seed/processes`) in a new project
over three fictional documents (`picked_set_documents.jsonl`, test-only, never the shipped
seed): the fictional Ortwin Fabelmann is named in two parts of the first document and one
of the second, never in a head; the third names him nowhere. Ada Fictional administers the
project. No Run is started and no LLM is called. Fictional people and texts only.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import TYPE_CHECKING, Final
from urllib.parse import urlencode

from dmw.kernel.json_forms import compact_json_text
from dmw.seeding import DmwApiClient, read_process_seed, seed_processes
from tests.api.threads_setup import _ok, build_api_world
from tests.e2e.sandbox_seed import Seed, administrator, staged_in_process
from tests.seed.seed_files import SEED_DIRECTORY
from tests.seeding.in_process import CURATOR_EMAIL, PASSWORD, TestClientTransport
from tests.support import at, each

if TYPE_CHECKING:
    from fastapi.testclient import TestClient
    from pydantic import JsonValue

DOCUMENTS: Final = Path(__file__).with_name("picked_set_documents.jsonl")
FIRST_DOCUMENT: Final = "V12/0101"


def _stage(client: TestClient) -> Seed:
    world = build_api_world(client)
    api = DmwApiClient(TestClientTransport(client))
    user = api.log_in(CURATOR_EMAIL, PASSWORD)
    seed = read_process_seed(SEED_DIRECTORY, corpus_documents=DOCUMENTS)
    report = seed_processes(api, seed, project_name="Fictional register", user=user)
    assert report.corpus is not None
    commit = report.corpus.corpus_version.split("@")[1]
    listing = _ok(
        client.get(
            f"/api/corpora/{report.corpus.corpus_id}/versions/{commit}/documents",
            headers=world.headers,
        )
    )
    (first,) = (
        str(at(document, "reference"))
        for document in each(listing, "documents")
        if at(document, "key") == FIRST_DOCUMENT
    )
    # Run preparation started from nothing, as "New run" opens it (WA-11).
    intent: dict[str, JsonValue] = {"kind": "run", "projectId": report.project_id, "returnTo": None}
    intent |= {"workflow": None, "entries": [], "corpusVersion": None}
    start = urlencode({"intent": compact_json_text(intent), "request": "picked-set-walk"})
    pages = {"document": f"/documents/{first}", "start": f"/threads/new?{start}"}
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names its pages
    return Seed({"administrator": administrator(world)}, pages)


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage))
