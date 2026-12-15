"""A reading round over a Run that is still waiting at its review, so the round's lead can fork
that Run and talk with its agent about what a reader found missing (the owner, 15 Dec: "the
admins will rerun the one that the reader sends"; the spec is
tests/api/routes/data/test_instance_data_fork_talks.py).

    python -m tests.e2e.rerun_round_world --sandbox-stage

The demo's cast: Ada Curator, the first administrator, curates the project's knowledge data,
runs the instance-data extraction and leads the round; Rita Lesefeld, Clara Muster and Theo
Textfeld read in it as the project's Readers. The Run really runs its agent step on the
staging's fake connector, which submits a result naming Ortwin and nothing else, so his office
is missing; then its review, which offers a talk with the agent (F105), waits. The result is
recorded as proposed knowledge data, and the round reads it. `add_rerun_round` adds the Run and
the round to another world's project. Fictional people and texts only.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from functools import partial
from typing import TYPE_CHECKING, Final

from dmw.accounts import ProjectRole
from dmw.data import KNOWLEDGE_DATA_CURATION_KIND
from dmw.kernel.json_forms import compact_json_text
from dmw.seeding import DmwApiClient
from tests.api.draft_support import draft_text, draft_tool
from tests.api.project_groups import curate_kind
from tests.api.routes.data.test_instance_data_drafts import _statement, written_entry
from tests.api.routes.data.test_instance_data_routes import PREFIX_LINES
from tests.api.routes.data.test_instance_data_talks import DRAFT_TOOLS, _finish
from tests.api.routes.threads.test_threads_routes import _started_turn
from tests.api.test_pinned_library_reads import _merged
from tests.api.threads_setup import _ok, accept_turn, build_api_world, connected_connector
from tests.content.mongo_support import SETUP_TOKEN
from tests.e2e.reading_round_labels import ERROR_TYPES, SLOT_TYPES
from tests.e2e.reading_round_world import MODEL, ORTWIN, _attached, _label_list, _statement_class
from tests.e2e.sandbox_seed import (
    ADA,
    CLARA,
    RITA,
    Account,
    Membership,
    Person,
    Seed,
    approved_member,
    first_administrator,
    signed_in,
    staged_in_process,
    text_at,
)
from tests.seeding.in_process import TestClientTransport
from tests.support import at, each

if TYPE_CHECKING:
    from collections.abc import Mapping

    from fastapi.testclient import TestClient

    from tests.api.threads_setup import ApiWorld

THEO_TEXTFELD: Final = Person("theo.textfeld@example.invalid", "Theo Textfeld")
"""The demo cast's third reader."""
READERS: Final = (("rita", RITA), ("clara", CLARA), ("theo", THEO_TEXTFELD))


@dataclass(frozen=True, slots=True)
class RerunRound:
    """What `add_rerun_round` made: the Run, the entry its review waits at, and the round."""

    run_id: str
    review_entry: int
    result: str
    round_id: str
    pages: dict[str, str]


def invited_readers(client: TestClient, lead: Account, project_id: str) -> dict[str, Account]:
    """Rita, Clara and Theo, invited by `lead` and approved as the project's Readers."""
    api = signed_in(DmwApiClient(TestClientTransport(client)), lead)
    membership = Membership(project_id, ProjectRole.READER)
    return {name: approved_member(api, person, membership) for name, person in READERS}


def add_rerun_round(
    client: TestClient, lead: Account, project_id: str, readers: Mapping[str, Account]
) -> RerunRound:
    """In `project_id`, which `lead` administers: an extraction Run waiting at its review, and
    a reading round `lead` opens over its result for `readers`."""
    world = build_api_world(
        client,
        model=(MODEL,),
        entry=ORTWIN,
        talk=True,
        reply_dmw_tools=("read_source_text", *DRAFT_TOOLS),
        administrator=(lead.person.email, lead.password),
        project_id=project_id,
    )
    review = _run_to_review(world)
    result = _result_of(world)
    round_id = _opened_round(world, lead, result, readers)
    round_page = f"/documents/reading-rounds/{round_id}"
    pages = {
        "documents": "/documents",
        "round": round_page,
        "document-1": f"{round_page}/1",
        "run": f"/threads/{world.thread_id}",
    }
    return RerunRound(world.thread_id, review, result, round_id, pages)


def _run_to_review(world: ApiWorld) -> int:
    """The Run's agent step run on the fake connector, its result naming Ortwin alone: the
    entry its review then waits at."""
    with connected_connector(world) as connector:
        start = _started_turn(world, connector)
        accept_turn(connector, start)
        submitted = draft_tool(
            world,
            connector,
            str(at(start, "mcp", "token")),
            "submit_instance_data",
            draft_text([_statement("ortwin")], PREFIX_LINES),
        )
        assert submitted["isError"] is False, submitted
        _finish(connector, start)
        return int(str(written_entry(world, "human_step_requested")["number"]))


def _result_of(world: ApiWorld) -> str:
    """The key of the one result the Run recorded."""
    listing = _ok(
        world.client.get(
            f"/api/projects/{world.project_id}/knowledge-data/extractions", headers=world.headers
        )
    )
    (result,) = (
        text_at(item, "source")
        for item in each(listing, "items")
        if text_at(item, "source").startswith(f"{world.thread_id}#")
    )
    return result


def _opened_round(
    world: ApiWorld, lead: Account, result: str, readers: Mapping[str, Account]
) -> str:
    client, headers, project_id = world.client, world.headers, world.project_id
    errors, slots = (
        text_at(each(_merged(client, headers, project_id, lead.user_id, [edit]), "items")[0], "new")
        for edit in (
            _label_list(
                "Error types", ERROR_TYPES, partial(_attached, _statement_class(client, world))
            ),
            _label_list("Slot types", SLOT_TYPES),
        )
    )
    curate_kind(client, headers, project_id, lead.user_id, KNOWLEDGE_DATA_CURATION_KIND)
    opened = _ok(
        client.post(
            f"/api/projects/{project_id}/knowledge-data/reading-rounds",
            json={
                "title": "Rerun round: Ortwin's regest",
                "annotators": [account.user_id for account in readers.values()],
                "documents": [{"sources": [result]}],
                "error_types": errors,
                "comment_required_for": ["x0"],
                "slot_types": slots,
            },
            headers=headers,
        ),
        201,
    )
    return text_at(opened, "round_id")


def stage(client: TestClient) -> Seed:
    api = DmwApiClient(TestClientTransport(client))
    ada = first_administrator(api, ADA, SETUP_TOKEN)
    project = signed_in(api, ada).json("POST", "/projects", json_body={"name": "Rerun round"})
    project_id = text_at(project, "id")
    readers = invited_readers(client, ada, project_id)
    added = add_rerun_round(client, ada, project_id, readers)
    print(compact_json_text(added.pages))  # noqa: T201 - the stage's log names the round
    return Seed({"administrator": ada, **readers}, added.pages)


if __name__ == "__main__":
    sys.exit(staged_in_process(stage))
