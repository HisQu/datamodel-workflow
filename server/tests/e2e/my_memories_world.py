"""A person with memories in two projects, for the walk of My memories (memory.md MEM-7).

    python -m tests.e2e.my_memories_world --sandbox-stage

Stages, against the started app: Ada Curator, the first administrator, makes the Fictional
chronicle and the Fictional ledger, each with one Run in which she wrote a message, and keeps
memories of both. The walk deletes some of each and leaves some, so both projects still show in
its second language. Rita Lesefeld, in the chronicle's Administrators, keeps one of her own there,
which Ada never sees. Pages: `my-memories`, outside every project, and `english-run` and
`german-run`, the small Runs that keep one of Ada's memories each. Fictional people only.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

from dmw.accounts import ProjectRole
from tests.e2e.sandbox_cast import ADA, RITA
from tests.e2e.sandbox_seed import (
    Membership,
    Seed,
    approved_member,
    first_administrator,
    signed_in,
    staged_over_api,
    text_at,
)
from tests.support import at

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.seeding import DmwApiClient

PASSAGES = {
    "Fictional chronicle": "Dates before 1582 follow the Julian calendar in this chronicle.",
    "Fictional ledger": "The ledger counts twelve pence to the shilling, except at the fair.",
}


def _project(api: DmwApiClient, name: str) -> tuple[str, str]:
    """The project `name` with one Run, and the entry of the message Ada wrote there."""
    project = text_at(api.json("POST", "/projects", json_body={"name": name}), "id")
    content = api.json("POST", f"/projects/{project}/content")
    start: JsonValue = {
        "title": f"Notes on the {name.lower()}",
        "workflow": None,
        "bindings": {
            "content_version": text_at(content, "latest_version"),
            "corpus_version": None,
            "subject": None,
        },
        "settings": None,
        "client_request_id": f"notes-{project}",
    }
    thread = text_at(api.json("POST", f"/projects/{project}/threads", json_body=start), "thread_id")
    message: JsonValue = {"text": PASSAGES[name], "client_message_id": "notes"}
    posted = api.json("POST", f"/threads/{thread}/messages", json_body=message)
    return project, f"{thread}#{at(posted, 'number')}"


def _keep(api: DmwApiClient, project: str, entry: str, title: str, quote: str) -> str:
    """The address of the small Run that keeps the new memory."""
    body: JsonValue = {
        "title": title,
        "note": None,
        "sources": [{"entry": entry, "quote": quote}],
    }
    kept = api.json("POST", f"/projects/{project}/memories", json_body=body)
    return f"/p/{project}/threads/{text_at(kept, 'kept_in')}"


def _stage(api: DmwApiClient, setup_token: str) -> Seed:
    ada = first_administrator(api, ADA, setup_token)
    curator = signed_in(api, ada)
    curator.wait_for_dmw_library()
    chronicle, dates = _project(curator, "Fictional chronicle")
    ledger, coins = _project(curator, "Fictional ledger")
    rita = approved_member(curator, RITA, Membership(chronicle, ProjectRole.PROJECT_ADMINISTRATOR))
    calendar = "follow the Julian calendar"
    pence = "twelve pence to the shilling"
    _keep(curator, chronicle, dates, "Dates before the reform", "Dates before 1582")
    _keep(curator, chronicle, dates, "Julian dates", calendar)
    english = _keep(curator, chronicle, dates, "Old calendar in English", calendar)
    _keep(curator, ledger, coins, "Pence and shillings", pence)
    german = _keep(curator, ledger, coins, "Pfennige und Schillinge", pence)
    _keep(signed_in(api, rita), chronicle, dates, "Rita's own reminder", calendar)
    return Seed(
        {"administrator": ada, "lead": rita},
        {"my-memories": "/profile/memories", "english-run": english, "german-run": german},
    )


if __name__ == "__main__":
    sys.exit(staged_over_api(_stage))
