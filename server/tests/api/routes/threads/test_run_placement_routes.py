"""Where a Run sits in one person's list, over HTTP: what brings a settled Run back (T-5),
hiding someone else's (R-9), and that the list names only Runs its person reads. Real path: the
staged Run of `build_api_world`. Fictional data only."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

import pytest

from dmw.accounts import SystemGroup
from dmw.api.resources import ApplicationResources
from dmw.kernel.ids import ThreadId, UserId
from dmw.threads.persistence.entries import ENTRIES_COLLECTION_NAME
from dmw.threads.persistence.placements import PLACEMENTS_COLLECTION_NAME
from dmw.threads.persistence.threads import THREADS_COLLECTION_NAME
from tests.api.project_groups import curate_kind
from tests.api.routes.threads.test_run_visibility_routes import _Member, _start, _switch_off
from tests.api.routes.threads.test_thread_gaps_routes import (
    _ok,
    _recipient,
    _review_in_the_run,
    _waiting,
    api_world,
)
from tests.support import at, each

if TYPE_CHECKING:
    from pydantic import JsonValue

    from tests.api.threads_setup import ApiWorld

pytestmark = pytest.mark.mongo_integration
__all__ = ["api_world"]


def _place(world: ApiWorld, headers: dict[str, str], event: str) -> object:
    """`event` on the world's Run in the list of whoever `headers` sign in; its new state."""
    path = f"/api/threads/{world.thread_id}/placement"
    return at(_ok(world, "POST", path, headers, json={"event": event}), "state")


def _placed(world: ApiWorld, headers: dict[str, str]) -> object:
    """Where the world's Run sits in the list of whoever `headers` sign in."""
    path = f"/api/projects/{world.project_id}/thread-placements"
    (listed,) = each(_ok(world, "GET", path, headers))
    return at(listed, "state")


def test_one_reopen_brings_a_settled_and_ended_run_back_to_its_hosts_list(
    api_world: ApiWorld,
) -> None:
    """T-5: a Run its host settled and ended is open and back in their list after one Reopen. A
    refused Reopen, as the Run is open already, leaves it settled."""
    world = api_world
    thread = f"/api/threads/{world.thread_id}"
    keeps: dict[str, JsonValue] = {"settle_waiting": "keep_waiting"}
    _ok(world, "PATCH", "/api/accounts/users/me/preferences", world.headers, json=keeps)
    assert _place(world, world.headers, "settle") == "settled"
    _ok(world, "POST", f"{thread}/close", world.headers)
    _ok(world, "POST", f"{thread}/reopen", world.headers)
    (line,) = each(_ok(world, "GET", f"/api/projects/{world.project_id}/threads", world.headers))
    assert at(line, "state") == "saved"
    assert _placed(world, world.headers) == "active"

    assert _place(world, world.headers, "settle") == "settled"
    refused = world.client.post(f"{thread}/reopen", headers=world.headers)
    assert (refused.status_code, refused.json()["code"]) == (409, "illegal_state_transition")
    assert _placed(world, world.headers) == "settled"


def test_a_member_hides_and_unhides_another_persons_run_in_their_own_list(
    api_world: ApiWorld,
) -> None:
    """R-9 (30 Nov 13:40): someone else's Run is hidden, not settled. It is out of that member's
    list alone, and nothing of the Run changes; its host settles it and cannot hide it."""
    world = api_world
    _, member = _recipient(world)
    runs = f"/api/projects/{world.project_id}/threads"
    before = _ok(world, "GET", runs, world.headers)
    placements = f"/api/projects/{world.project_id}/thread-placements"
    assert _place(world, member, "hide") == "settled"
    assert _ok(world, "GET", placements, world.headers) == []
    assert _ok(world, "GET", runs, world.headers) == before
    assert _place(world, member, "unsettle") == "active"
    assert _placed(world, member) == "active"

    path = f"/api/threads/{world.thread_id}/placement"
    own = world.client.post(path, headers=world.headers, json={"event": "hide"})
    assert (own.status_code, own.json()["code"]) == (422, "invalid_value")


def _auto_settle_round(world: ApiWorld, member: _Member, *quiet: str) -> set[str]:
    """One auto-settle round, a month after the `quiet` Runs' last entries; the Runs the store
    then holds a place of the member's for."""
    resources = world.client.app_state["application_resources"]
    assert isinstance(resources, ApplicationResources)
    collection = resources.database_connection.document_collection
    runs = {"$in": [ThreadId.parse(run).value for run in quiet]}
    then = datetime.now(UTC) - timedelta(days=30)

    async def settled() -> set[str]:
        await collection(ENTRIES_COLLECTION_NAME).update_many(
            {"thread_id": runs}, {"$set": {"at": then}}
        )
        await collection(THREADS_COLLECTION_NAME).update_many(
            {"_id": runs}, {"$set": {"last_entry_at": then}}
        )
        await resources.threads.auto_settle.settle_inactive()
        stored = await collection(PLACEMENTS_COLLECTION_NAME).find_many(
            {"user_id": UserId.parse(member.user_id).value}, sort=(), limit=None
        )
        return {str(place["thread_id"]) for place in stored}

    assert world.client.portal is not None
    return world.client.portal.call(settled)


@pytest.mark.parametrize("sees_others_runs", [True, False])
def test_auto_settle_places_only_the_runs_its_person_reads(
    api_world: ApiWorld, *, sees_others_runs: bool
) -> None:
    """threads.md, Auto-settle: it places the quiet Runs a person reads. Without See others'
    Runs that is their own; with it, as every starter group has it, everyone's."""
    world = api_world
    bea = _Member(world, "Bea", SystemGroup.CONTRIBUTORS)
    others = _start(world, world.headers, "Fictional heron talk", None)
    own = _start(world, bea.headers, "Fictional pond talk", None)
    if not sees_others_runs:
        _switch_off(world, SystemGroup.CONTRIBUTORS, "view", "propose")
    after: dict[str, JsonValue] = {"auto_settle_after": "one_day"}
    _ok(world, "PATCH", "/api/accounts/users/me/preferences", bea.headers, json=after)

    reads = {others, own} if sees_others_runs else {own}
    assert _auto_settle_round(world, bea, others, own) == reads
    placements = f"/api/projects/{world.project_id}/thread-placements"
    listed = each(_ok(world, "GET", placements, bea.headers))
    assert {(at(place, "thread_id"), at(place, "state")) for place in listed} == {
        (run, "settled") for run in reads
    }


def test_a_place_in_a_run_its_person_stopped_reading_is_unlisted_until_they_read_it_again(
    api_world: ApiWorld,
) -> None:
    """threads.md, Routes: the list names the Runs its person reads now, pins and their ranks
    among them; the places themselves stay as they made them."""
    world = api_world
    bea = _Member(world, "Bea", SystemGroup.CONTRIBUTORS)
    hidden, pinned = (
        _start(world, world.headers, title, None)
        for title in ("Fictional heron talk", "Fictional egret talk")
    )
    own = _start(world, bea.headers, "Fictional pond talk", None)
    for run, event in ((hidden, "hide"), (pinned, "pin"), (own, "pin")):
        _ok(world, "POST", f"/api/threads/{run}/placement", bea.headers, json={"event": event})
    placements = f"/api/projects/{world.project_id}/thread-placements"
    order: dict[str, JsonValue] = {"thread_ids": [pinned, own]}
    _ok(world, "PUT", f"{placements}/pin-order", bea.headers, json=order)
    every = each(_ok(world, "GET", placements, bea.headers))
    assert {at(place, "thread_id"): at(place, "pin_rank") for place in every} == {
        hidden: None,
        pinned: 0,
        own: 1,
    }

    _switch_off(world, SystemGroup.CONTRIBUTORS, "view", "propose")
    (listed,) = each(_ok(world, "GET", placements, bea.headers))
    assert at(listed, "thread_id") == own
    _switch_off(world, SystemGroup.CONTRIBUTORS, "view", "propose", "see_others_runs")
    assert each(_ok(world, "GET", placements, bea.headers)) == every


def test_a_review_in_a_hidden_run_stays_set_aside_when_its_curator_stops_reading_the_run(
    api_world: ApiWorld,
) -> None:
    """threads.md, What waits for the person: a review whose Run they settled or hid is set
    aside until that Run asks them again, and losing sight of the Run is no such request."""
    world = api_world
    bea = _Member(world, "Bea", SystemGroup.CONTRIBUTORS)
    curate_kind(world.client, world.headers, world.project_id, bea.user_id, "ontology_module")
    _review_in_the_run(world, world.headers)
    assert _waiting(world, bea.headers)[2] is False
    assert _place(world, bea.headers, "hide") == "settled"
    assert _waiting(world, bea.headers)[2] is True

    _switch_off(world, SystemGroup.CONTRIBUTORS, "view", "propose")
    placements = f"/api/projects/{world.project_id}/thread-placements"
    assert _ok(world, "GET", placements, bea.headers) == []
    assert _waiting(world, bea.headers)[2] is True
