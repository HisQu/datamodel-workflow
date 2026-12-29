"""An action that needs another Run asks first whether its actor reads that Run
(`RunVisibility`): a fork and its preview answer as for a Run that never was, and importing a
recording again answers only that the recording is there. Spec: threads.md T-1, T-10. Fictional
people and texts only."""

from __future__ import annotations

from dataclasses import replace
from functools import partial
from typing import TYPE_CHECKING, Final, cast
from uuid import uuid4

import pytest

from dmw.accounts import SystemGroup
from dmw.api.resources import APPLICATION_RESOURCES_STATE_KEY
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, ThreadId, UserId
from dmw.threads.persistence.imports import ImportRepository
from dmw.threads.persistence.threads import ThreadRepository
from dmw.threads.run_removal.persistence.records import RunRecords
from dmw.threads.services.thread_actions.fork_planning import ForkRequest
from dmw.threads.services.thread_actions.imports import ThreadImports
from dmw.threads.services.thread_log.log import ThreadLog
from tests.api.routes.threads import test_run_visibility_routes as visibility
from tests.api.run_members import Member, start_run, switch_off
from tests.api.threads_setup import ApiWorld, _ok
from tests.support import each, facts_of

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.api.resources import ApplicationResources
    from dmw.threads import ThreadImportRequest

pytestmark = pytest.mark.mongo_integration
settings, world = visibility.settings, visibility.world  # fixtures, for this file alone

NEVER: Final = "0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9a"  # no Run ever had this ID
GROUP: Final = SystemGroup.CONTRIBUTORS
WITHOUT: Final = ("view", "propose", "manage_people")
"""What both members hold: they may import into the project, and neither administers it."""


def _resources(world: ApiWorld) -> ApplicationResources:
    state = world.client.app_state[APPLICATION_RESOURCES_STATE_KEY]
    return cast("ApplicationResources", state)


def _fork_answers(
    world: ApiWorld, member: Member, run: str, at_entry: int = 1, project: str | None = None
) -> list[object]:
    """What module C itself answers the member's fork preview, then their fork."""
    starts, parent = _resources(world).threads.starts, ThreadId.parse(run)
    project_id, reader = ProjectId.parse(project or world.project_id), UserId.parse(member.user_id)
    request = ForkRequest(at_entry=at_entry, bindings=None, workflow=None, continue_with_step=None)
    fork = partial(
        starts.fork,
        parent,
        project_id=project_id,
        at_entry=at_entry,
        title="A fictional fork",
        bindings=None,
        workflow=None,
        continue_with_step=None,
        actor=reader,
        client_key=uuid4().hex,
    )
    answers: list[object] = []
    portal = world.client.portal
    assert portal is not None
    for action in (partial(starts.preview_fork, project_id, parent, request, reader), fork):
        try:
            portal.call(action)
            answers.append("made")
        except DmwError as refused:
            answers.append((refused.code, refused.message, dict(refused.details)))
    return answers


def _as_never_there(run: str) -> list[object]:
    details = {"resource_kind": "thread", "thread_id": run}
    return [(ErrorCode.RESOURCE_NOT_FOUND, "No Thread has this ID.", details)] * 2


def test_a_fork_and_its_preview_need_the_run(world: ApiWorld) -> None:
    """Asked in module C itself, before the entry named is looked at; it follows See others'
    Runs both ways, and the Run is asked for in its own project."""
    dora, ben = Member(world, "Dora", GROUP), Member(world, "Ben", GROUP)
    run = start_run(world, dora.headers, "A fictional Run", None)
    switch_off(world, GROUP, *WITHOUT)
    for entry in (1, 999):
        assert _fork_answers(world, ben, run, entry) == _as_never_there(run)
    assert _fork_answers(world, ben, NEVER) == _as_never_there(NEVER)
    assert _fork_answers(world, dora, run, project=NEVER) == _as_never_there(run)
    forks = f"/api/threads/{run}/forks"
    assert world.client.get(forks, headers=world.headers).json() == []

    assert _fork_answers(world, dora, run) == ["made", "made"]
    switch_off(world, GROUP, *WITHOUT, "see_others_runs")
    assert _fork_answers(world, ben, run) == ["made", "made"]


def _recorded(world: ApiWorld, member: Member, title: str) -> dict[str, JsonValue]:
    """The import request for a recording of two entries: a free Run's start and a message."""
    facts = facts_of(world.thread_body)
    bindings = facts["bindings"]
    assert isinstance(bindings, dict)
    free = {**facts, "bindings": {**bindings, "corpus_version": None, "subject": None}}
    run = start_run(replace(world, thread_body={"facts": free}), member.headers, title, None)
    log = _ok(world.client.get(f"/api/threads/{run}/entries?after=0", headers=member.headers))
    (first,) = each(log, "entries")
    assert isinstance(first, dict)
    start = {key: first[key] for key in ("number", "at", "author", "payload")}
    message: JsonValue = {"kind": "message", "text": "A fictional question.", "mentions": []}
    version = str(bindings["content_version"])
    return {
        "recording": {
            "format": "dmw-thread-recording/1",
            "title": title,
            "recorded": {
                "project_id": world.project_id,
                "thread_id": run,
                "user_ids": [member.user_id],
                "content_collection_id": version.partition("@")[0],
                "corpus_collection_id": None,
            },
            "documents": [],
            "change_set_ids": [],
            "entries": [start, {**start, "number": 2, "payload": message}],
        },
        "provenance": {
            "recorded_at": "2026-10-20T09:00:00Z",
            "model": "fictional-agent 1.0",
            "connector_version": "0.1.0",
        },
        "content_version": version,
        "corpus_version": None,
        "documents": {},
        "change_sets": {},
    }


def _import(world: ApiWorld, member: Member, body: dict[str, JsonValue]) -> object:
    """The imported Run's ID, or the refusal's status, code and details."""
    path = f"/api/projects/{world.project_id}/threads/imports"
    answer = world.client.post(path, json=body, headers=member.headers)
    told = answer.json()
    if answer.status_code == 201:
        return str(told["thread_id"])
    return answer.status_code, told["code"], told["details"]


def _imported(world: ApiWorld) -> dict[str, int | None]:
    """Every Run an import marked in the project, with its last entry's number."""

    async def read() -> dict[str, int | None]:
        storage = _resources(world).threads.storage
        marked = await storage.imports.imported_thread_ids(ProjectId.parse(world.project_id))
        return {str(run): await storage.entries.last_number(ThreadId(run)) for run in marked}

    assert world.client.portal is not None
    return world.client.portal.call(read)


def _unavailable(*_args: object, **_kwargs: object) -> None:
    raise DmwError(ErrorCode.DEPENDENCY_UNAVAILABLE, "The fictional storage is down.")


DOWN: Final[object] = (503, "dependency_unavailable", {})
IMPORTED: Final = (409, "resource_already_exists", {"reason": "recording_imported"})


def test_a_repeated_import_returns_only_a_readable_run(
    world: ApiWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    """In part and whole: refused, nothing is added to it; its importer completes it and gets it
    again, and so does a member who may see others' Runs."""
    dora, ben = Member(world, "Dora", GROUP), Member(world, "Ben", GROUP)
    switch_off(world, GROUP, *WITHOUT)
    body, append = _recorded(world, dora, "A fictional recording"), ThreadLog.append

    async def stops_after_one(log: ThreadLog, *args: object, expected_last: int | None) -> object:
        if expected_last == 1:
            _unavailable()
        return await append(log, *args, expected_last=expected_last)  # type: ignore[arg-type]

    with monkeypatch.context() as patch:
        patch.setattr(ThreadLog, "append", stops_after_one)
        assert _import(world, dora, body) == DOWN
    ((run, last),) = _imported(world).items()
    assert last == 1

    assert _import(world, ben, body) == IMPORTED
    assert _imported(world) == {run: 1}

    removed: list[str] = []

    async def replaced(imports: ThreadImports, request: ThreadImportRequest, _: object) -> None:
        if not removed:  # a retirement removes the Run, and the recording is imported anew
            await RunRecords(_resources(world).database_connection).remove(ThreadId.parse(run))
            removed.append(run)
            with pytest.raises(DmwError):
                await imports.import_recording(request)

    with monkeypatch.context() as patch:
        patch.setattr(ThreadImports, "_require_importable", replaced)
        patch.setattr(ThreadLog, "append", stops_after_one)
        assert _import(world, dora, body) == IMPORTED
    ((run, last),) = _imported(world).items()
    assert (last, run in removed) == (1, False), "nothing is written into the new Run"
    assert _import(world, dora, body) == run, "completed by its importer"
    assert _import(world, ben, body) == IMPORTED
    assert _imported(world) == {run: 2}
    assert _import(world, dora, body) == run
    switch_off(world, GROUP, *WITHOUT, "see_others_runs")
    assert _import(world, ben, body) == run
    assert _imported(world) == {run: 2}


def test_an_import_under_way_answers_the_same_and_a_storage_failure_its_own(
    world: ApiWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    dora, ben = Member(world, "Dora", GROUP), Member(world, "Ben", GROUP)
    switch_off(world, GROUP, *WITHOUT)
    whole, begun = (_recorded(world, dora, title) for title in ("Whole", "Begun"))
    run = _import(world, dora, whole)
    with monkeypatch.context() as patch:  # stopped between the import's mark and its Run
        patch.setattr(ThreadRepository, "insert", _unavailable)
        assert _import(world, dora, begun) == DOWN
    marked = _imported(world)
    assert sorted(marked.values(), key=str) == [2, None]
    assert _import(world, ben, begun) == _import(world, dora, begun) == IMPORTED

    async def not_yet(*_args: object) -> None:
        return None

    with monkeypatch.context() as patch:  # the other import marks it after this one looked
        patch.setattr(ImportRepository, "thread_of", not_yet)
        assert _import(world, ben, whole) == _import(world, dora, whole) == IMPORTED
    with monkeypatch.context() as patch:
        patch.setattr(ThreadRepository, "find", _unavailable)
        assert _import(world, ben, whole) == DOWN
    assert _imported(world) == marked
    assert _import(world, dora, whole) == run
