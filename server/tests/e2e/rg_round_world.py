"""A reading round over a fictional RG entry, for the walk of a reader's view with entity groups.

    python -m tests.e2e.rg_round_world --sandbox-stage

`rg_entity_words_world`'s entry, its result recorded and not decided, read in a blind round by
Rita, a Reader of the project. RG's view item gives the round its entity groups (benefices,
places, institutions, persons, others), which `reading_round_world`'s fictional view has none of,
so this world is the one that shows where a reader's view puts the entities: after the text,
before the statements (the owner, 16 Dec 18:19). The round's label lists are
`reading_round_world`'s. Fictional people, places and texts only.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

from dmw.accounts import ProjectRole
from dmw.data import KNOWLEDGE_DATA_CURATION_KIND
from dmw.kernel.json_forms import compact_json_text
from tests.api.project_groups import curate_kind
from tests.api.test_pinned_library_reads import _merged
from tests.api.threads_setup import _ok
from tests.e2e.reading_round_labels import ERROR_TYPES, SLOT_TYPES
from tests.e2e.reading_round_world import _label_list
from tests.e2e.rg_document_reading_world import _signed_in
from tests.e2e.rg_entity_words_world import recorded
from tests.e2e.sandbox_cast import RITA
from tests.e2e.sandbox_seed import Membership, Seed, approved_member, staged_in_process, text_at
from tests.support import each

if TYPE_CHECKING:
    from fastapi.testclient import TestClient


def stage(client: TestClient) -> Seed:
    entry = recorded(client)
    ada = entry.administrator
    headers = _signed_in(client, ada)
    error_types, slot_types = (
        text_at(
            each(_merged(client, headers, entry.project_id, ada.user_id, [edit]), "items")[0], "new"
        )
        for edit in (_label_list("Error types", ERROR_TYPES), _label_list("Slot types", SLOT_TYPES))
    )
    curate_kind(client, headers, entry.project_id, ada.user_id, KNOWLEDGE_DATA_CURATION_KIND)
    rita = approved_member(entry.api, RITA, Membership(entry.project_id, ProjectRole.READER))
    opened = _ok(
        client.post(
            f"/api/projects/{entry.project_id}/knowledge-data/reading-rounds",
            json={
                "title": "Pilot round: an RG entry",
                "annotators": [rita.user_id],
                "documents": [{"sources": [entry.result]}],
                "error_types": error_types,
                "comment_required_for": ["x0"],
                "slot_types": slot_types,
            },
            headers=headers,
        ),
        201,
    )
    round_page = f"/documents/reading-rounds/{text_at(opened, 'round_id')}"
    pages = {"round": round_page, "document-1": f"{round_page}/1"}
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names the round
    return Seed({"administrator": ada, "rita": rita}, pages)


if __name__ == "__main__":
    sys.exit(staged_in_process(stage))
