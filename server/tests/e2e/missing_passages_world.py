"""A world for `just sandbox walk`: a contributor's own memories and the host offers made to her,
while See others' Runs changes for her project (accounts.md), with no LLM.

    python -m tests.e2e.missing_passages_world --sandbox-stage

Rita Fictional ("reader") contributes to the Fictional project. She keeps a memory of a passage of
Ada's Run and one of her own; two more, proposed by an agent, each wait for her in a Run of their
own: `review-en` and `review-de`. Ada ("administrator") offers her two Runs, `offer-de` first and
then `offer-en`, which read the same without a title. `own-runs-only` is the call by which Ada
ends See others' Runs for Contributors (a walk's `drop` with `first`). Fictional people only.
"""

from __future__ import annotations

import sys
from functools import partial
from typing import TYPE_CHECKING

from dmw.accounts import SystemGroup
from dmw.api.resources import ApplicationResources
from dmw.content.public.process import WorkflowPurpose
from dmw.kernel.ids import ProjectId, ThreadId, TurnId, UserId
from dmw.kernel.json_forms import compact_json_text
from dmw.kernel.refs import ThreadEntryRef
from dmw.threads import MemoryDraft, SourceDraft
from tests.api.project_groups import project_group_id
from tests.api.routes.threads.test_writes_name_their_reader import QUOTE, _post, _say, _start
from tests.api.run_members import Member, start_run
from tests.api.threads_setup import PASSWORD, _commit, _new, _ok, build_api_world
from tests.e2e.sandbox_cast import Person
from tests.e2e.sandbox_seed import Account, Seed, administrator, staged_in_process
from tests.support import at, facts_of
from tests.threads.memories.test_memory_threads import _MEMORY_INPUT, _human
from tests.threads.process_support import use, workflow

if TYPE_CHECKING:
    from fastapi.testclient import TestClient

    from tests.api.threads_setup import ApiWorld


def _review(world: ApiWorld) -> tuple[str, str]:
    """A fictional "Review memories" whose decision takes a comment, and its content version."""
    shown: dict[str, object] = {"memory": {"accepts": ["text"], "required": True}}
    asks: dict[str, object] = {"kind": "review_memory", "input": "memory", "comment": "required"}
    step = _human("Review the memory", shown, asks).model_dump(mode="json")
    body = {"title": "Fictional review", "edits": [{"operation": "create", "content": step}]}
    path = f"/api/projects/{world.project_id}/content/change-sets"
    view = _ok(world.client.post(path, json=body, headers=world.headers), 201)
    reviewing = workflow([use("review", _new(view, "step"), start="on_request")]).model_copy(
        update={"purpose": WorkflowPurpose.REVIEW_MEMORIES, "declared_inputs": (_MEMORY_INPUT,)}
    )
    change_set = str(at(view, "change_set", "change_set_id"))
    view, reference = _commit(world.client, world.headers, change_set, view, reviewing)
    published = str(at(facts_of(world.thread_body), "bindings", "content_version"))
    return reference, f"{published.partition('@')[0]}@{view['head']}"


def _proposed(
    world: ApiWorld, rita: Member, review: tuple[str, str], title: str, entries: tuple[str, ...]
) -> str:
    """The address of the Run in which an agent's proposal of `title` waits for Rita."""
    resources, portal = world.client.app_state["application_resources"], world.client.portal
    assert isinstance(resources, ApplicationResources)
    assert portal is not None
    memories = resources.threads.memories.memories
    sources = tuple(SourceDraft(ThreadEntryRef.parse(entry), QUOTE) for entry in entries)
    save = partial(
        memories.save_from_turn,
        project_id=ProjectId.parse(world.project_id),
        turn_id=TurnId.generate(),
        host=UserId.parse(rita.user_id),
        draft=MemoryDraft(title=title, note="Convert them on export.", sources=sources),
        reason="Later turns convert dates.",
        replaces=None,
    )
    memory_id = portal.call(save).memory_id
    run = _start(world, rita, review)
    step = {"kind": "step", "step_key": "review", "input_values": {"memory": str(memory_id)}}
    _ok(_post(world, rita, f"/threads/{run}/turns", **step, client_request_id="ask"), 201)
    portal.call(memories.name_keep_thread, memory_id, ThreadId.parse(run))
    return f"/threads/{run}"


def _stage(client: TestClient) -> Seed:
    world = build_api_world(client)
    ada = administrator(world)
    rita = Member(world, "Rita", SystemGroup.CONTRIBUTORS)
    account = Account(
        Person("rita.fictional@example.invalid", "Rita Fictional"), PASSWORD, rita.user_id
    )
    offered = [start_run(world, world.headers, name, None) for name in ("Seals", "Charters")]
    said = {"text": f"Dates before 1582 {QUOTE}.", "client_message_id": "dates"}
    adas = client.post(f"/api/threads/{offered[0]}/messages", json=said, headers=world.headers)
    own = start_run(world, rita.headers, "Rita reads the register", None)
    entries = (
        f"{offered[0]}#{_ok(adas, 201)['number']}",
        f"{own}#{_ok(_say(world, rita, own), 201)['number']}",
    )
    given = [{"entry": entry, "quote": QUOTE} for entry in entries]
    kept = {"title": "Calendar of the register", "note": "Check the year.", "sources": given}
    _ok(_post(world, rita, f"/projects/{world.project_id}/memories", **kept), 201)
    asks = {"personal_memory_policy": "confirm"}
    _ok(client.patch("/api/accounts/users/me/preferences", json=asks, headers=rita.headers))
    review = _review(world)
    pages = {
        "review-en": _proposed(world, rita, review, "Julian dates", entries),
        "review-de": _proposed(world, rita, review, "Alte Datierung", entries),
        "my-memories": "/profile/memories",
        "runs": f"/p/{world.project_id}/threads",
    }
    for name, run in zip(("offer-de", "offer-en"), offered, strict=True):
        path = f"/api/threads/{run}/host-offers"
        made = client.post(path, json={"to_user": rita.user_id}, headers=world.headers)
        address = f"/threads/{run}/host-offers/{_ok(made, 201)['offer_id']}"
        pages[name] = f"/p/{world.project_id}{address}"
    group = project_group_id(client, world.headers, world.project_id, SystemGroup.CONTRIBUTORS)
    grants = [{"permission": permission} for permission in ("view", "propose")]
    call = {"method": "PUT", "path": f"/api/accounts/groups/{group}/grants"}
    pages["own-runs-only"] = compact_json_text({**call, "body": {"grants": grants}})
    return Seed({"administrator": ada, "reader": account}, pages)


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage))
