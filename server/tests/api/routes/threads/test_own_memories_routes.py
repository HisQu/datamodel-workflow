"""A person's memories of every project in one read, `GET /memories` (memory.md MEM-7): only
their own, only from projects they may read at that moment, and what the read costs. Fictional
people and texts only."""

from __future__ import annotations

from collections import Counter
from dataclasses import replace
from typing import TYPE_CHECKING, cast, override

import pytest
from fastapi.testclient import TestClient
from pymongo import monitoring

from dmw.accounts import SystemGroup
from dmw.api.application import create_app
from dmw.api.resources import APPLICATION_RESOURCES_STATE_KEY
from dmw.kernel.ids import MemoryId, UserId
from tests.api.project_groups import join_project_group, leave_project_group
from tests.api.routes.data.knowledge_world import member
from tests.api.routes.data.knowledge_world import ok as _ok
from tests.api.threads_setup import SERVER_ORIGIN, ApiWorld, build_api_world
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.support import at

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from dmw.api.resources import ApplicationResources

pytestmark = pytest.mark.mongo_integration

Place = tuple[str, str, str]
"""A project, an entry in it, and words of that entry no other project has."""
PROJECTS = 20
QUERIES_PER_PROJECT = 7
"""At most: six to decide whether the caller may read it, one for its memory's passage in a Run
that is no fork (a fork's passage also reads the Runs it came from)."""
OTHERS_RUN_PROJECTS = 5
QUERIES_PER_DECISION = 7
"""What it takes module A to decide whether the caller sees others' Runs in one project."""
READ_COLLECTIONS = ("accounts_", "threads_")
"""How the names start of every collection the read touches: who may read what, and the memories,
Runs and entries."""


class _CommandCount(monitoring.CommandListener):
    """While `counting` is set, the commands sent to the collections the read touches, by name.
    The app works beside the read, so the others are left out: the corpus search looks after its
    index by `listCollections` and `aggregate content_search_documents`, at any moment."""

    counting: Counter[str] | None = None

    @override
    def started(self, event: monitoring.CommandStartedEvent) -> None:
        if self.counting is None:
            return
        named_by = "collection" if event.command_name == "getMore" else event.command_name
        collection = str(event.command.get(named_by))
        if collection.startswith(READ_COLLECTIONS):
            self.counting[f"{event.command_name} {collection}"] += 1

    @override
    def succeeded(self, event: monitoring.CommandSucceededEvent) -> None:
        """Counted when it started."""

    @override
    def failed(self, event: monitoring.CommandFailedEvent) -> None:
        """Counted when it started."""


_SENT = _CommandCount()
monitoring.register(_SENT)


@pytest.fixture
def api_world(tmp_path: Path) -> Iterator[ApiWorld]:
    settings = mongo_test_settings(
        tmp_path,
        extra_configuration=(
            f'[threads]\n[threads.connector_hub]\npublic_origin = "{SERVER_ORIGIN}"\n'
        ),
    )
    try:
        with TestClient(create_app(settings)) as client:
            yield build_api_world(client)
    finally:
        release_test_database(settings)


def _project_with_a_passage(world: ApiWorld, name: str) -> Place:
    """A project of the administrator's with one free Run and its one message."""
    made = world.client.post("/api/projects", json={"name": name}, headers=world.headers)
    return _passage_in(world, world.headers, str(_ok(made, 201)["id"]), name)


def _passage_in(world: ApiWorld, headers: dict[str, str], project: str, name: str) -> Place:
    """A free Run in the project, started by who `headers` signs in, and its one message."""
    client = world.client
    content = _ok(client.post(f"/api/projects/{project}/content", headers=headers))
    thread = _ok(
        client.post(
            f"/api/projects/{project}/threads",
            headers=headers,
            json={
                "title": f"Calendar of {name}",
                "workflow": None,
                "bindings": {
                    "content_version": content["latest_version"],
                    "corpus_version": None,
                    "subject": None,
                },
                "settings": None,
                "client_request_id": f"calendar-{name.replace(' ', '-')}",
            },
        ),
        201,
    )
    posted = _ok(
        client.post(
            f"/api/threads/{thread['thread_id']}/messages",
            json={"text": f"Remember: {_quote(name)}.", "client_message_id": "dates"},
            headers=headers,
        ),
        201,
    )
    return project, f"{thread['thread_id']}#{posted['number']}", _quote(name)


def _quote(name: str) -> str:
    return f"the {name} follows the Julian calendar"


def _keep(world: ApiWorld, headers: dict[str, str], place: Place, title: str) -> str:
    project, entry, quote = place
    body = {"title": title, "note": None, "sources": [{"entry": entry, "quote": quote}]}
    kept = world.client.post(f"/api/projects/{project}/memories", headers=headers, json=body)
    return str(_ok(kept, 201)["memory_id"])


def _commands(world: ApiWorld, headers: dict[str, str]) -> Counter[str]:
    """What one read sends to its collections. Work beside it there, such as the Threads'
    sweep, only adds commands, so the lower of two reads in a row bounds the read's own."""
    reads: list[Counter[str]] = []
    for _ in range(2):
        _SENT.counting = Counter()
        response = world.client.get("/api/memories", headers=headers)
        reads.append(_SENT.counting)
        _SENT.counting = None
        assert response.status_code == 200
    return min(reads, key=Counter.total)


def _own(world: ApiWorld, headers: dict[str, str], query: str = "") -> list[tuple[object, object]]:
    """Each memory the person-wide read returns: its project and title, in its order."""
    response = world.client.get(f"/api/memories{query}", headers=headers)
    assert response.status_code == 200, response.text
    return [(at(memory, "project_id"), at(memory, "title")) for memory in response.json()]


def test_a_persons_memories_come_from_every_project_and_never_another_persons(
    api_world: ApiWorld,
) -> None:
    """Spec: A-B18 and J-01 (a): one read lists the caller's memories of every project, newest
    change first, by state; another account's never, whoever administers the project."""
    world = api_world
    chronicle = _project_with_a_passage(world, "Fictional chronicle")
    ledger = _project_with_a_passage(world, "Fictional ledger")
    bo, bo_id = member(world, "bo.reader@example.invalid", None)
    for project, *_ in (chronicle, ledger):
        join_project_group(world.client, world.headers, project, SystemGroup.READERS, bo_id)
    _keep(world, bo, chronicle, "Bo on the chronicle")
    retired = _keep(world, bo, ledger, "Bo on the ledger")
    _keep(world, world.headers, ledger, "Ada on the ledger")

    assert _own(world, bo) == [
        (ledger[0], "Bo on the ledger"),
        (chronicle[0], "Bo on the chronicle"),
    ]
    assert _own(world, world.headers) == [(ledger[0], "Ada on the ledger")]
    passages = world.client.get("/api/memories", headers=bo).json()
    assert [at(memory, "sources", 0, "text") for memory in passages] == [ledger[2], chronicle[2]]

    path = f"/api/projects/{ledger[0]}/memories/{retired}"
    _ok(world.client.post(f"{path}/retire", headers=bo))
    assert _own(world, bo) == [(chronicle[0], "Bo on the chronicle")]
    assert _own(world, bo, "?state=retired") == [(ledger[0], "Bo on the ledger")]
    assert world.client.delete(path, headers=bo).status_code == 204
    assert _own(world, bo, "?state=retired") == []
    assert world.client.get("/api/memories").status_code == 401


def test_a_project_the_caller_may_not_read_contributes_nothing(api_world: ApiWorld) -> None:
    """Spec: the threat model's harm 2: neither someone who lost the project before the read
    nor someone never given it gets its passages; the per-project list refuses both too."""
    world = api_world
    chronicle = _project_with_a_passage(world, "Fictional chronicle")
    ledger = _project_with_a_passage(world, "Fictional ledger")
    bo, bo_id = member(world, "bo.reader@example.invalid", None)
    cy, cy_id = member(world, "cy.outsider@example.invalid", None)
    for project, *_ in (chronicle, ledger):
        join_project_group(world.client, world.headers, project, SystemGroup.READERS, bo_id)
    _keep(world, bo, chronicle, "Bo on the chronicle")
    kept = _keep(world, bo, ledger, "Bo on the ledger")

    # Never given the ledger, yet a record of it names them: only the read's own check is left.
    resources = cast(
        "ApplicationResources", world.client.app_state[APPLICATION_RESOURCES_STATE_KEY]
    )
    stored = resources.threads.memories.storage.memories
    assert world.client.portal is not None
    memory = world.client.portal.call(stored.find, MemoryId.parse(kept))
    assert memory is not None
    planted = replace(
        memory, memory_id=MemoryId.generate(), owner_user_id=UserId.parse(cy_id), kept_in=None
    )
    world.client.portal.call(stored.insert, planted)
    assert _own(world, cy) == []

    leave_project_group(world.client, world.headers, ledger[0], SystemGroup.READERS, bo_id)
    assert _own(world, bo) == [(chronicle[0], "Bo on the chronicle")]
    for person in (bo, cy):
        listed = world.client.get(f"/api/projects/{ledger[0]}/memories", headers=person)
        assert listed.status_code == 403

    # Lost, not deleted: given the project again, they find it again.
    join_project_group(world.client, world.headers, ledger[0], SystemGroup.READERS, bo_id)
    assert len(_own(world, bo)) == 2


def test_the_read_costs_a_few_queries_for_each_project(api_world: ApiWorld) -> None:
    """Spec: the package's cost bound: with a memory in each of 20 projects, each project adds
    at most `QUERIES_PER_PROJECT` commands, and a second memory there only its passage's."""
    world = api_world
    without = _commands(world, world.headers)
    places = [
        _project_with_a_passage(world, f"Fictional project {number}") for number in range(PROJECTS)
    ]
    for place in places:
        _keep(world, world.headers, place, "First")
    one_each = _commands(world, world.headers)
    for place in places:
        _keep(world, world.headers, place, "Second")
    two_each = _commands(world, world.headers)

    assert len(_own(world, world.headers)) == 2 * PROJECTS
    assert without.total() > 0, "the listener counts the app's commands"
    # Besides the projects' own: the Runs' titles, read together.
    added = one_each.total() - without.total()
    assert added <= PROJECTS * QUERIES_PER_PROJECT + 1, one_each - without
    assert two_each.total() - one_each.total() == PROJECTS, two_each - one_each


def test_a_passage_of_anothers_run_costs_one_decision_for_its_project(api_world: ApiWorld) -> None:
    """Spec: the cost bound of a mixed list. Beside a passage from the reader's own Run in each
    project, one from another's Run adds its own read, one look for all together at where the
    reader wrote, and module A's decision once a project; a second Run there adds only its read."""
    world = api_world
    bo, bo_id = member(world, "bo.reader@example.invalid", None)
    mine: list[Place] = []
    others: list[Place] = []
    more_others: list[Place] = []
    for number in range(OTHERS_RUN_PROJECTS):
        place = _project_with_a_passage(world, f"Fictional project {number}")
        others.append(place)
        more_others.append(_passage_in(world, world.headers, place[0], f"Fictional more {number}"))
        contributors = SystemGroup.CONTRIBUTORS
        join_project_group(world.client, world.headers, place[0], contributors, bo_id)
        mine.append(_passage_in(world, bo, place[0], f"Fictional own {number}"))

    totals: list[int] = []
    for places in (mine, others, more_others):
        for place in places:
            _keep(world, bo, place, f"Memory {len(totals)}")
        totals.append(_commands(world, bo).total())

    assert len(_own(world, bo)) == 3 * OTHERS_RUN_PROJECTS
    own, mixed, more = totals
    assert mixed - own == OTHERS_RUN_PROJECTS * (1 + QUERIES_PER_DECISION) + 1, totals
    assert more - mixed == OTHERS_RUN_PROJECTS, totals
