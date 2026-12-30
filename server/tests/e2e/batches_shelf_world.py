"""One project's batches as three people meet them, for the walk of their one list in the Runs
sidebar and on the Documents page, staged for `just sandbox walk` (walks/batches-shelf.json).

    python -m tests.e2e.batches_shelf_world --sandbox-stage

Stages, through every real module and fake connectors, with no LLM, in one project:
- Ada Fictional, its administrator, has a batch over four fictional entries: three results are
  accepted, the last one waits for her;
- Bea Fictional commented in one Run of that batch and planned a batch of her own. Then
  contributors lost "See others' Runs", so she finds her own batch only, and still that one Run;
- Dan Fictional curates, sees every Run and started none.
Pages: `runs`, `documents`, `batch` (Ada's), `helped-run` (Bea's comment), `both-panes` (the batch
beside the Documents page); and the call `answer-last`, by which Ada accepts the last result in
another window (a walk's `drop` with `first`). Fictional people and texts only.
"""

from __future__ import annotations

import json
import sys
from dataclasses import replace
from typing import TYPE_CHECKING, Final

from dmw.accounts import SystemGroup
from dmw.kernel.json_forms import compact_json_text
from tests.api.routes.threads.test_run_visibility_routes import _planned_batch, _say
from tests.api.run_members import Member, switch_off
from tests.api.threads_setup import (
    PASSWORD,
    _ok,
    build_api_world,
    connected_connector,
    pair_connector,
)
from tests.e2e.bulk_decision_world import (
    ENTRIES,
    _all_waiting,
    _batch,
    _decided_alone,
    _imported,
)
from tests.e2e.sandbox_cast import Person
from tests.e2e.sandbox_seed import Account, Seed, administrator, staged_in_process
from tests.e2e.skip_states_world import ACCEPT_STEP, _ChangeSet, _workflow
from tests.support import at, each
from tests.threads.batch_support import REVIEW_OUTPUT_STEP

if TYPE_CHECKING:
    from fastapi.testclient import TestClient
    from pydantic import JsonValue

    from tests.api.threads_setup import ApiWorld

COMMENT: Final = "A fictional remark on this charter."


def _member(world: ApiWorld, name: str, *groups: SystemGroup) -> tuple[Member, Account]:
    """A fictional member of `groups`, and the account a walk signs in as."""
    member = Member(world, name, *groups)
    person = Person(f"{name.lower()}.fictional@example.invalid", f"{name} Fictional")
    return member, Account(person, PASSWORD, member.user_id)


def _marking_workflow(world: ApiWorld) -> tuple[str, str]:
    """Annotate, review and accept, with its content version."""
    change_set = _ChangeSet(world.client, world)
    (annotate,) = change_set.refs("step")
    review = change_set.create("step", REVIEW_OUTPUT_STEP.model_dump(mode="json"))
    accept = change_set.create("step", ACCEPT_STEP.model_dump(mode="json"))
    steps: list[tuple[str, str, JsonValue]] = [
        ("annotate", annotate, {}),
        ("review", review, {"annotations": {"from_step": "annotate", "part": "result"}}),
        ("accept", accept, {"result": {"from_step": "review", "part": "result"}}),
    ]
    workflow = change_set.create("workflow", _workflow("Annotate, review and accept", steps))
    return workflow, change_set.version()


def _answered_but_one(world: ApiWorld, batch_id: str) -> tuple[str, str]:
    """Every result of the batch accepted but one: the call that accepts it, and its Run."""
    last = _decided_alone(world, batch_id)
    waiting = f"/api/batches/{batch_id}/acceptances"
    for result in each(_ok(world.client.get(waiting, headers=world.headers)), "results"):
        path = f"/api/threads/{at(result, 'thread_id')}/human-inputs"
        if path == at(json.loads(last), "path"):
            continue
        entry = at(result, "request_entry")
        key = f"result-{entry}-accept"
        body = {"answers_entry": entry, "choice": "accept", "client_request_id": key}
        answered = world.client.post(path, json=body, headers=world.headers)
        assert answered.is_success, answered.text
    _all_waiting(world, batch_id, 1)
    (left,) = each(_ok(world.client.get(waiting, headers=world.headers)), "results")
    return last, str(at(left, "thread_id"))


def _stage(client: TestClient) -> Seed:
    world = build_api_world(client)
    ada = administrator(world)
    client.cookies.clear()
    bea, beas_account = _member(world, "Bea", SystemGroup.CONTRIBUTORS)
    _, dans_account = _member(world, "Dan", SystemGroup.READERS, SystemGroup.CURATORS)
    workflow, content_version = _marking_workflow(world)
    corpus_version = _imported(world)
    with connected_connector(world) as connector:
        adas = _batch(
            world,
            connector,
            language="en",
            workflow=workflow,
            content_version=content_version,
            corpus_version=corpus_version,
            keys=["1/1", *(key for key, _ in ENTRIES["en"])],
        )
        last, run = _answered_but_one(world, adas)
        _say(world, bea, run, COMMENT)
    connector_id, private_key = pair_connector(client, bea.headers)
    hers = replace(world, headers=bea.headers, connector_id=connector_id, private_key=private_key)
    with connected_connector(hers):
        _planned_batch(hers, corpus_version)
    switch_off(world, SystemGroup.CONTRIBUTORS, "view", "propose")
    switch_off(world, SystemGroup.READERS, "view")
    client.cookies.clear()
    project = f"/p/{world.project_id}"
    pages = {
        "runs": f"{project}/threads",
        "documents": f"{project}/documents",
        "batch": f"{project}/batches/{adas}",
        "helped-run": f"{project}/threads/{run}",
        "both-panes": f"{project}/batches/{adas}?split=/documents",
        "answer-last": last,
    }
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names the places
    return Seed({"administrator": ada, "helper": beas_account, "colleague": dans_account}, pages)


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage))
