"""Spec: ADR-0026 slice 3b and Johannes, 27 Oct ("we will make release a thread step"). The
library Workflow "Release the knowledge data" runs in a Thread: three person steps fill the
release request part by part, a review confirms it, and the built-in steps release it and
publish it as the person who confirmed, after module A says they may make releases. Only people
who may release answer its steps (Johannes, 17 Nov 09:07, IM-DATA-MODEL). A step that changes
another step's part is refused. Fictional data only."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING, Final, cast

import pytest
import pytest_asyncio

from dmw.content.process.definition_files import parse_definition
from dmw.content.public.process import ValueKind
from dmw.data import DatasetId, Publication, PublicationState
from dmw.data.knowledge.domain.values import PublicationId
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ThreadId, UserId
from dmw.kernel.json_forms.rfc8785 import jcs_digest
from dmw.kernel.refs import VersionRef
from dmw.threads import build_threads_module
from dmw.threads.domain.lifecycles import StepProgressState
from dmw.threads.domain.turn_entries import ToolValueOutput
from tests.threads.hub_support import connected
from tests.threads.process_support import Proposal, use, workflow
from tests.threads.support import FakeParticipants, FakeRunPermissions

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Callable
    from datetime import datetime

    from pydantic import JsonValue

    from dmw.content.process.definition_files import ProcessContent
    from dmw.data import DatasetMetadata, DatasetVersion, VersionRequest
    from dmw.kernel.ids import ProjectId
    from dmw.kernel.refs import CollectionVersionRef
    from dmw.threads import LoadedThread, ThreadsModule
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

LIBRARY_STEPS: Final = Path(__file__).resolve().parents[4] / "seed" / "library" / "items" / "steps"
MODEL_VERSION: Final = "a" * 40
DATASET_ID: Final = str(DatasetId.generate())
MEMBERS: Final = [f"{ThreadId.generate()}#3"]
METADATA: Final[JsonValue] = {
    "title": "Fictional register, first release",
    "licence": "CC-BY-4.0",
    "description": "Invented petitions.",
    "keywords": ["fictional"],
}


@dataclass
class FakeReleases:
    """Module D's releases: records what it was asked, as whom."""

    project_id: ProjectId
    now: Callable[[], datetime]
    released: list[tuple[DatasetMetadata, VersionRequest]] = field(default_factory=list)
    exported: list[UserId] = field(default_factory=list)

    async def release_dataset(
        self, project_id: ProjectId, *, metadata: DatasetMetadata, request: VersionRequest
    ) -> DatasetVersion:
        self.released.append((metadata, request))
        return _version(project_id, number=request.expected_latest_version + 1)

    async def version(self, dataset_id: DatasetId, number: int) -> DatasetVersion:
        del dataset_id
        return _version(self.project_id, number=number)

    async def require_publishing(self, project_id: ProjectId) -> None:
        """This installation's ResearchSpace takes the project's releases."""
        del project_id

    async def export_release(self, version: DatasetVersion, actor: UserId) -> Publication:
        self.exported.append(actor)
        return Publication(
            publication_id=str(PublicationId.generate()),
            project_id=version.release.project_id,
            dataset_id=version.release.dataset_id,
            version=version.release.number,
            state=PublicationState.PUBLISHED,
            requested_by=str(actor),
            requested_at=self.now(),
            finished_at=None,
            export_id=None,
            configuration_digest=None,
            problem=None,
        )


def _version(project_id: ProjectId, *, number: int) -> DatasetVersion:
    release = SimpleNamespace(dataset_id=DATASET_ID, number=number, project_id=str(project_id))
    return cast("DatasetVersion", SimpleNamespace(release=release))


@dataclass
class ReleaseWorld:
    world: World
    threads: ThreadsModule
    releases: FakeReleases
    permission: FakeRunPermissions


@pytest_asyncio.fixture
async def release_world(processes_world: World) -> AsyncIterator[ReleaseWorld]:
    world = processes_world
    releases = FakeReleases(world.project_id, world.clock.now)
    permission = FakeRunPermissions({world.host})
    threads = build_threads_module(
        world.connection,
        world.dmw_settings.threads,
        content=world.content,
        events=world.events,
        identity=world.identity,
        tokens=world.tokens,
        upload_tokens=world.upload_tokens,
        participants=FakeParticipants(),
        knowledge=world.knowledge,
        now=world.clock.now,
        server_version="0.1.0-test",
        library_pin_permission=world.pins,
        change_set_curation=world.curation,
        memory_permissions=world.memory_permissions,
        project_readers=world.project_readers,
        releases=releases,
        run_permissions=permission,
    )
    await threads.ensure_storage_ready()
    try:
        yield ReleaseWorld(world, threads, releases, permission)
    finally:
        await threads.shut_down()


def _library_step(name: str) -> ProcessContent:
    """The DMW library's own step, so the test runs the shipped definitions."""
    return parse_definition((LIBRARY_STEPS / f"{name}.json").read_bytes()).content


async def _started(setup: ReleaseWorld) -> LoadedThread:
    world = setup.world
    pipeline, version = await release_pipeline(world)
    return await setup.threads.starts.start(
        project_id=world.project_id,
        title="Release the fictional register",
        workflow=VersionRef.parse(pipeline),
        bindings=world.bindings.model_copy(update={"content_version": str(version)}),
        settings=world.settings(),
        actor=world.host,
        client_key="start",
    )


async def release_pipeline(world: World) -> tuple[str, CollectionVersionRef]:
    """The library's release Workflow, merged into the world's project: it and that version."""
    proposal = Proposal(world)
    refs = {
        key: await proposal.add(_library_step(name))
        for key, name in (
            ("what", "choose-what-to-release"),
            ("metadata", "describe-the-release"),
            ("where", "choose-where-to-publish"),
            ("review", "review-the-release"),
            ("release", "release-the-knowledge-data"),
            ("publish", "publish-to-researchspace"),
        )
    }
    pipeline = await proposal.add(
        workflow(
            [
                use("what", refs["what"]),
                use(
                    "metadata",
                    refs["metadata"],
                    {"release": {"from_step": "what", "part": "result"}},
                ),
                use(
                    "where", refs["where"], {"release": {"from_step": "metadata", "part": "result"}}
                ),
                use(
                    "review", refs["review"], {"release": {"from_step": "where", "part": "result"}}
                ),
                use(
                    "release",
                    refs["release"],
                    {"request": {"from_step": "review", "part": "result"}},
                ),
                use(
                    "publish",
                    refs["publish"],
                    {
                        "release": {"from_step": "release", "part": "release"},
                        "request": {"from_step": "review", "part": "result"},
                    },
                ),
            ]
        )
    )
    return pipeline, await proposal.merge()


def _request(value: JsonValue) -> ToolValueOutput:
    return ToolValueOutput(
        output_kind="value",
        value_kind=ValueKind.RELEASE_REQUEST,
        value=value,
        digest=jcs_digest(value),
    )


async def _answer(
    setup: ReleaseWorld, thread_id: ThreadId, value: JsonValue, *, by: UserId, key: str
) -> None:
    loaded = await setup.threads.runner.load(thread_id)
    request = loaded.view.open_human_step
    assert request is not None
    await setup.threads.conversation.record_human_input(
        thread_id,
        answers_entry=request.request_entry,
        comment=None,
        choice=None,
        result=_request(value),
        client_key=key,
        actor=by,
    )


async def _until_review(
    setup: ReleaseWorld, *, publish: bool
) -> tuple[ThreadId, dict[str, JsonValue]]:
    thread_id = (await _started(setup)).thread.thread_id
    host = setup.world.host
    what: dict[str, JsonValue] = {
        "model_version": MODEL_VERSION,
        "members": list(MEMBERS),
        "expected_latest_version": 0,
    }
    await _answer(setup, thread_id, what, by=host, key="what")
    described = {**what, "metadata": METADATA}
    await _answer(setup, thread_id, described, by=host, key="metadata")
    chosen = {**described, "publish_to_researchspace": publish}
    await _answer(setup, thread_id, chosen, by=host, key="where")
    return thread_id, chosen


async def test_a_confirmed_release_is_made_and_published_as_the_person_who_confirmed(
    release_world: ReleaseWorld,
) -> None:
    setup = release_world
    reviewer = UserId.generate()
    setup.permission.holders.add(reviewer)
    thread_id, chosen = await _until_review(setup, publish=True)
    loaded = await setup.threads.runner.load(thread_id)
    assert loaded.view.step_progress["release"].state is StepProgressState.NOT_DUE, (
        "nothing is released before the review"
    )

    # Live while its host is connected, so another writer of the project may review it.
    async with connected(replace(setup.world, threads=setup.threads)):
        await setup.threads.hosting.attach(thread_id, setup.world.connector_id, setup.world.host)
        await _answer(setup, thread_id, chosen, by=reviewer, key="review")

    ((metadata, request),) = setup.releases.released
    assert metadata.title == "Fictional register, first release"
    assert request.actor == reviewer, "the person who confirmed, not the Thread's host"
    assert [str(member) for member in request.members] == MEMBERS
    assert str(request.model_version) == MODEL_VERSION
    assert setup.releases.exported == [reviewer]
    after = await setup.threads.runner.load(thread_id)
    assert after.view.step_progress["publish"].state is StepProgressState.DONE
    assert after.view.workflow_completed


async def test_a_release_not_asked_for_researchspace_stays_in_dmw(
    release_world: ReleaseWorld,
) -> None:
    setup = release_world
    thread_id, chosen = await _until_review(setup, publish=False)
    await _answer(setup, thread_id, chosen, by=setup.world.host, key="review")

    assert len(setup.releases.released) == 1
    assert setup.releases.exported == []
    after = await setup.threads.runner.load(thread_id)
    assert after.view.workflow_completed


async def test_a_step_that_changes_an_earlier_part_is_refused(release_world: ReleaseWorld) -> None:
    setup = release_world
    thread_id = (await _started(setup)).thread.thread_id
    host = setup.world.host
    what: dict[str, JsonValue] = {
        "model_version": MODEL_VERSION,
        "members": list(MEMBERS),
        "expected_latest_version": 0,
    }
    await _answer(setup, thread_id, what, by=host, key="what")

    other_members: dict[str, JsonValue] = {
        **what,
        "members": [f"{ThreadId.generate()}#9"],
        "metadata": METADATA,
    }
    with pytest.raises(DmwError) as refused:
        await _answer(setup, thread_id, other_members, by=host, key="metadata")
    assert refused.value.code is ErrorCode.OUTPUT_INVALID
    early: dict[str, JsonValue] = {**what, "metadata": METADATA, "publish_to_researchspace": True}
    with pytest.raises(DmwError):
        await _answer(setup, thread_id, early, by=host, key="metadata-early")


async def test_a_reviewer_who_may_not_release_cannot_confirm_it_and_nothing_is_released(
    release_world: ReleaseWorld,
) -> None:
    # Spec: Johannes, 17 Nov 09:07 (IM-DATA-MODEL): only people who may release answer a release
    # Run's steps; nobody finds out at its end. The review is refused, so it still waits.
    setup = release_world
    thread_id, chosen = await _until_review(setup, publish=True)
    setup.permission.holders.clear()
    with pytest.raises(DmwError) as refused:
        await _answer(setup, thread_id, chosen, by=setup.world.host, key="review")

    assert refused.value.code is ErrorCode.PERMISSION_DENIED
    assert refused.value.details["action"] == "make_release"
    assert setup.releases.released == []
    after = await setup.threads.runner.load(thread_id)
    assert after.view.open_human_step is not None
    assert after.view.step_progress["release"].state is StepProgressState.NOT_DUE


async def test_a_review_that_alters_the_request_under_its_digest_is_refused(
    release_world: ReleaseWorld,
) -> None:
    setup = release_world
    thread_id, chosen = await _until_review(setup, publish=False)
    loaded = await setup.threads.runner.load(thread_id)
    request = loaded.view.open_human_step
    assert request is not None
    altered = ToolValueOutput(
        output_kind="value",
        value_kind=ValueKind.RELEASE_REQUEST,
        value={**chosen, "publish_to_researchspace": True},
        digest=jcs_digest(chosen),
    )

    with pytest.raises(DmwError) as refused:
        await setup.threads.conversation.record_human_input(
            thread_id,
            answers_entry=request.request_entry,
            comment=None,
            choice=None,
            result=altered,
            client_key="review",
            actor=setup.world.host,
        )
    assert refused.value.code is ErrorCode.OUTPUT_INVALID
    assert setup.releases.released == []
