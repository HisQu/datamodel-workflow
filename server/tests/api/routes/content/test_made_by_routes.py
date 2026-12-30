"""Spec: processes.md P-13, threads.md T-13: an item's "made by" names the Workflow that made the
version, to who reads the Run that made it, and nobody where that is not certain; the references
to the change set, the Run and its entries stay. Cleo's Run switches its Workflow; Bea took no
part in it. MongoDB and real permissions; fictional people and texts only."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, cast
from uuid import uuid4

import pytest

from dmw.accounts import Action, SystemGroup
from dmw.accounts.services.access_control import AccessControl
from dmw.api.resources import APPLICATION_RESOURCES_STATE_KEY
from dmw.content.public.process import ArtifactContent, PromptContent
from dmw.content.public.project import CreateItem, ReplaceItem
from dmw.content.public.versioning import ChangeSetOrigin
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, ThreadId, UserId
from dmw.kernel.refs import ThreadEntryRef, VersionRef
from dmw.threads.services.thread_log.log import ThreadLog
from dmw.threads.services.tool_turns.change_set_keys import step_change_set_key
from dmw.threads.services.turns.outlines import OutlineReader
from tests.api import project_groups as groups
from tests.api.routes.threads.test_run_visibility_routes import settings, world
from tests.api.routes.threads.test_writes_name_their_reader import _publish, _start
from tests.api.run_members import Member, switch_off
from tests.api.test_pinned_library_reads import _bindings, _merged
from tests.api.threads_setup import _ok
from tests.support import admit_any_pins, at, each

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.accounts import Principal, Resource
    from dmw.api.resources import ApplicationResources
    from tests.api.threads_setup import ApiWorld

pytestmark = pytest.mark.mongo_integration
__all__ = ["settings", "world"]

OUTPUT: Final = "tool-turn:0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9a:guide-"
"""How the key of a tool step's proposed output starts (`tool_proposals.py`)."""
CONTRIBUTORS: Final = SystemGroup.CONTRIBUTORS


def _artifact(content: JsonValue, schema: str = "markdown") -> ArtifactContent:
    media_type = "text/markdown" if schema == "markdown" else "application/json"
    fields = {"kind": "artifact", "name": "Fictional guide", "media_type": media_type}
    return ArtifactContent.model_validate(
        {**fields, "schema": schema, "derived_from": [], "content": content}
    )


def _bound(module: str, **roles: str) -> ArtifactContent:
    return _artifact({"module": module, "libraries": {}, "roles": {**roles}}, "dmw-bindings/1")


@dataclass
class Made:
    world: ApiWorld
    cleo: Member
    bea: Member
    first: str
    """The Workflow the Run followed at `start`; at `switched` it went to `second`."""
    second: str
    run: str

    def __post_init__(self) -> None:
        state = self.world.client.app_state
        self.resources = cast("ApplicationResources", state[APPLICATION_RESOURCES_STATE_KEY])
        assert self.world.client.portal is not None
        self.portal, self.start = self.world.client.portal, f"{self.run}#1"
        self.switched = f"{self.run}#{self.portal.call(self._switch)}"
        path = "/api/accounts/sessions/current"
        session = self.world.client.get(path, headers=self.world.headers)
        self.ada = str(at(_ok(session), "user", "id"))
        self.change_sets: dict[str, str] = {}

    async def _switch(self) -> int:
        threads, thread_id = self.resources.threads, ThreadId.parse(self.run)
        entry = await threads.switches.switch(
            thread_id,
            workflow=VersionRef.parse(self.second),
            carried={},
            values={},
            expected_last_entry=(await threads.runner.load(thread_id)).view.last_number,
            actor=UserId.parse(self.cleo.user_id),
        )
        return entry.number

    def merged(
        self,
        *entries: str,
        key: str | None = OUTPUT,
        content: ArtifactContent | PromptContent | None = None,
        replaces: str | None = None,
        by_hand: ArtifactContent | None = None,
    ) -> str:
        """The item version a change set of this origin and kind of key brought into `main`: new,
        or in place of `replaces`; `by_hand`: what a person made of it in the review."""
        made, actor = content or _artifact("# First"), UserId.parse(self.ada)

        async def merge() -> str:
            service = self.resources.content.project_change_sets
            item = None if replaces is None else VersionRef.parse(replaces).item_id
            view = await service.propose_change_set(
                project_id=ProjectId.parse(self.world.project_id),
                title="Fictional proposal",
                edits=[CreateItem(made) if item is None else ReplaceItem(item, made, None)],
                actor=actor,
                origin=ChangeSetOrigin(tuple(ThreadEntryRef.parse(entry) for entry in entries)),
                client_key=None if key is None else f"{key}{uuid4().hex}",
                admit_pins=admit_any_pins,
            )
            opened, head = view.record.change_set_id, view.diff.head
            if by_hand is not None:
                edits = [ReplaceItem(view.diff.items[0].item_id, by_hand, None)]
                view = await service.commit_item_edits(
                    opened, expected_head=head, edits=edits, actor=actor, admit_pins=admit_any_pins
                )
            await self.resources.content.change_sets.merge_change_set(
                opened, reviewed_head=view.diff.head, actor=actor, reason="Fictional."
            )
            self.change_sets[str(view.diff.items[0].new)] = str(opened)
            return str(view.diff.items[0].new)

        return self.portal.call(merge)

    def read(self, reader: Member, path: str) -> dict[str, JsonValue]:
        return _ok(self.world.client.get(f"/api{path}", headers=reader.headers))

    def usage(self, reader: Member, reference: str) -> list[object]:
        item = reference.partition("@")[0]
        path = f"/projects/{self.world.project_id}/content/items/by-id/{item}/usage"
        return [at(version, "made_by") for version in each(self.read(reader, path), "versions")]


@pytest.fixture
def made(world: ApiWorld) -> Made:
    (second, _), (first, version) = _publish(world)
    cleo, bea = (Member(world, name, CONTRIBUTORS) for name in ("Cleo", "Bea"))
    return Made(world, cleo, bea, first, second, _start(world, cleo, (first, version)))


def test_each_read_names_the_workflow_followed_when_the_version_was_made(made: Made) -> None:
    """Bea is told the first Workflow while she sees others' Runs, none once she doesn't, and it
    again when she does; the Run's starter is told it always."""
    world, reference = made.world, made.merged(made.start)
    item, project = reference.partition("@")[0], f"/projects/{world.project_id}/content"
    made.merged(made.start, content=_bound("project", guideline=item))
    by_id, by_role = f"{project}/items/by-id/{item}", f"{project}/roles/guideline"

    def told(reader: Member) -> list[object]:
        paths = (f"/content/items/{reference}", by_id, by_role)
        answers = [at(made.read(reader, path), "made_by") for path in paths]
        return [*answers, *made.usage(reader, reference)]

    references: dict[str, object] = {"thread": made.run, "origin_entries": [made.start]}
    named = {**references, "change_set_id": made.change_sets[reference], "workflow": made.first}
    assert told(made.bea) == [named] * 4
    switch_off(world, CONTRIBUTORS, "view", "propose")
    assert told(made.bea) == [{**named, "workflow": None}] * 4
    assert told(made.cleo) == [named] * 4
    switch_off(world, CONTRIBUTORS, "view", "propose", "see_others_runs")
    assert told(made.bea) == [named] * 4


def test_a_pinned_librarys_item_names_no_workflow_to_who_left_the_library(made: Made) -> None:
    """The library holds the item and the Run. Cleo started that Run, left the library, and still
    reads the item through a project that pins it."""
    client, headers, library = made.world.client, made.world.headers, made.world.project_id
    path, cleo = f"/content/items/{made.merged(made.start)}", made.cleo.user_id
    made.merged(made.start, content=_bound("library"))
    pinning = str(_ok(client.post("/api/projects", json={"name": "P"}, headers=headers), 201)["id"])
    latest = _ok(client.get(f"/api/projects/{library}/content", headers=headers))["latest_version"]
    _merged(client, headers, pinning, made.ada, [_bindings("project", {library: str(latest)})])
    groups.join_project_group(client, headers, pinning, SystemGroup.READERS, cleo)

    assert at(made.read(made.cleo, path), "made_by", "workflow") == made.first
    groups.leave_project_group(client, headers, library, CONTRIBUTORS, cleo)
    left = made.read(made.cleo, path)
    assert at(left, "home", "project_id") == library
    assert (at(left, "made_by", "workflow"), at(left, "made_by", "thread")) == (None, made.run)


def test_no_workflow_is_named_where_the_maker_is_not_certain(made: Made) -> None:
    """Cleo reads every Run cited here that exists; the references stay as stored."""
    start, switched, never = made.start, made.switched, f"{ThreadId.generate()}#1"
    free = f"{_start(made.world, made.cleo)}#1"
    prompt = PromptContent(kind="prompt", name="Fictional prompt", text="Name the letters.")
    read = step_change_set_key(ThreadId.parse(made.run), "write", "guide")
    cases = (
        ("no Run", list[str](), made.merged()),
        ("a free Run", [free], made.merged(free)),
        ("no such Run", [never], made.merged(never)),
        ("two outputs", [start, switched], made.merged(start, switched)),
        ("what a tool read", [start], made.merged(start, key=read)),
        ("what an import read", [start], made.merged(start, key="upstream-follow:")),
        ("a save's pick", [start], made.merged(start, key=None, content=prompt)),
        ("a person's edit", [start], made.merged(start, by_hand=_artifact("# By hand"))),
    )
    for case, entries, reference in cases:
        (told,) = made.usage(made.cleo, reference)
        assert at(told, "workflow") is None, case
        assert at(told, "thread") == (entries[0].partition("#")[0] if entries else None), case
        assert at(told, "origin_entries") == entries, case
    (told,) = made.usage(made.cleo, made.merged(start, key=None))
    assert at(told, "workflow") == made.first, "an agent's artifact, proposed without a key"


def test_an_unmerged_artifact_has_no_made_by_at_all(made: Made) -> None:
    draft = _artifact("# Draft").model_dump(mode="json", by_alias=True)
    body = {"title": "Fictional draft", "edits": [{"operation": "create", "content": draft}]}
    path = f"/api/projects/{made.world.project_id}/content/change-sets"
    view = _ok(made.world.client.post(path, json=body, headers=made.cleo.headers), 201)
    assert made.read(made.cleo, f"/content/items/{at(view, 'items', 0, 'new')}")["made_by"] is None


def test_a_usage_of_three_versions_asks_module_a_once(
    made: Made, monkeypatch: pytest.MonkeyPatch
) -> None:
    """One decision on the project and one on others' Runs, though each version has its maker."""
    reference = made.merged(made.start)
    made.merged(made.switched, content=_artifact("# Second"), replaces=reference)
    made.merged(f"{_start(made.world, made.cleo)}#1", content=_artifact("# 3"), replaces=reference)
    asked: list[Action] = []
    can = AccessControl.can

    async def counted(
        self: AccessControl, principal: Principal, action: Action, resource: Resource
    ) -> bool:
        asked.append(action)
        return await can(self, principal, action, resource)

    monkeypatch.setattr(AccessControl, "can", counted)
    told = made.usage(made.bea, reference)
    assert [at(maker, "workflow") for maker in told] == [None, made.second, made.first]
    assert asked == [Action.READ_PROJECT, Action.READ_OTHERS_RUNS]


def test_a_storage_failure_keeps_its_code(made: Made, monkeypatch: pytest.MonkeyPatch) -> None:
    path = f"/api/content/items/{made.merged(made.start)}"

    async def failing(*_: object, **__: object) -> None:
        raise DmwError(ErrorCode.THREAD_LOG_INVALID, "The fictional log cannot be read.")

    monkeypatch.setattr(ThreadLog, "read_path", failing)
    answer = made.world.client.get(path, headers=made.cleo.headers)
    assert (answer.status_code, answer.json()["code"]) == (500, "thread_log_invalid")


def test_an_item_opens_though_its_makers_workflow_no_longer_resolves(
    made: Made, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The Run's log names the Workflow; its definition is not needed to say who made the item."""
    path = f"/content/items/{made.merged(made.start)}"

    async def unresolved(*_: object, **__: object) -> None:
        raise DmwError(ErrorCode.DEFINITION_INVALID, "The fictional Workflow does not resolve.")

    monkeypatch.setattr(OutlineReader, "planned", unresolved)
    assert at(made.read(made.cleo, path), "made_by", "workflow") == made.first
