"""Releasing from the Ontology page and publishing to the one ResearchSpace
(knowledge-data.md K-12, K-13): the first release creates the dataset and a refused one
leaves nothing; a publication exports, regenerates the project's pages, composes every live
project and applies it, each step recorded; a failure is recorded and repeatable; switching
a project off composes the app without it. MongoDB, a Graph Store stand-in, a fake module B
and fake ResearchSpace adapters; fictional facts only."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest
import pytest_asyncio

from dmw.data import (
    Configuration,
    DatasetId,
    DatasetMetadata,
    ExportState,
    PackageFormat,
    ProjectFolder,
    PublicationState,
    ReleaseInput,
    ResultKey,
    RuntimeStatus,
    VersionRequest,
    open_data_module,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, UserId
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from dmw.kernel.refs import CollectionVersionRef, GitObjectId
from tests.content.mongo_support import (
    KNOWLEDGE_TEST_DATABASE_PREFIX,
    drop_test_database,
    mongo_test_settings,
)
from tests.data.knowledge import fictional_facts as fictional
from tests.data.knowledge.curation_support import accepted_result
from tests.data.knowledge.test_release_context_and_guard import FakeModuleB

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Sequence

    from dmw.data import KnowledgeData
    from tests.data.knowledge.graph_store_stand_in import GraphStoreStandIn

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

CURATOR: Final = UserId.generate()
PROJECT: Final = ProjectId.parse(fictional.PROJECT)
OTHER_PROJECT: Final = str(ProjectId.generate())
METADATA: Final = DatasetMetadata(
    title="Fictional register persons", description="", licence="CC-BY-4.0", keywords=("x",)
)


@dataclass
class FakeConfigurator:
    """Folders as the tool would write them, in memory."""

    root: Path
    generated: list[ReleaseInput] = field(default_factory=list)
    composed: list[tuple[str, ...]] = field(default_factory=list)
    live: set[str] = field(default_factory=set)
    discarded: list[str] = field(default_factory=list)

    async def generate(self, release: ReleaseInput) -> ProjectFolder:
        self.generated.append(release)
        return ProjectFolder(release.project_key, self.root / f"{release.project_key}.staged")

    def folder_of(self, project_key: str) -> ProjectFolder | None:
        return (
            ProjectFolder(project_key, self.root / project_key)
            if project_key in self.live
            else None
        )

    async def promote(self, staged: ProjectFolder) -> ProjectFolder:
        self.live.add(staged.project_key)
        return ProjectFolder(staged.project_key, self.root / staged.project_key)

    async def discard(self, staged: ProjectFolder) -> None:
        self.discarded.append(staged.project_key)

    async def compose(self, folders: Sequence[ProjectFolder]) -> Configuration:
        keys = tuple(sorted(folder.project_key for folder in folders))
        self.composed.append(keys)
        return Configuration(digest="sha256:" + "a" * 64, projects=keys, install=(), remove=())


@dataclass
class FakeRuntime:
    applied: list[Configuration] = field(default_factory=list)
    refuse: bool = False

    async def apply_configuration(self, configuration: Configuration) -> None:
        if self.refuse:
            raise DmwError(
                ErrorCode.RESEARCHSPACE_UNAVAILABLE,
                "ResearchSpace could not take the configuration (step 'restart').",
                details={"step": "restart"},
            )
        self.applied.append(configuration)

    async def status(self) -> RuntimeStatus:
        return RuntimeStatus.RUNNING


@dataclass
class FakeRules:
    """Module A's rule `publish_to_researchspace`, as the port reads it."""

    publishing: set[str] = field(default_factory=set)

    async def publishes(self, project_id: str) -> bool:
        return project_id in self.publishing

    async def publishing_projects(self) -> frozenset[str]:
        return frozenset(self.publishing)


@dataclass
class Fixture:
    knowledge: KnowledgeData
    configurator: FakeConfigurator
    runtime: FakeRuntime
    rules: FakeRules


@pytest_asyncio.fixture
async def published(tmp_path: Path, stand_in: GraphStoreStandIn) -> AsyncIterator[Fixture]:
    mapping_file = Path(__file__).parents[3] / "seed/rg/provenance-mapping.toml"
    shapes = tmp_path / "shapes.ttl"
    settings = mongo_test_settings(
        tmp_path,
        database_prefix=KNOWLEDGE_TEST_DATABASE_PREFIX,
        extra_configuration=f"""
        [data.knowledge.project_provenance_mapping_files]
        "{fictional.PROJECT}" = "{mapping_file.as_posix()}"
        [data.exports]
        request_timeout_seconds = 5
        [[data.exports.targets]]
        id = "researchspace-store"
        title = "The store ResearchSpace reads"
        kind = "graph_store"
        endpoint = "{stand_in.endpoint}"
        bearer_token = ""
        [data.researchspace]
        export_target = "researchspace-store"
        tool_command = ["python", "-m"]
        [[data.researchspace.separately_supplied_shapes]]
        project_id = "{fictional.PROJECT}"
        graph = "urn:dmw:FIXTURE:shapes"
        file = "{shapes.as_posix()}"
        """,
    )
    configurator, runtime = FakeConfigurator(tmp_path), FakeRuntime()
    try:
        async with (
            open_mongo_database_connection(settings.mongo) as connection,
            open_data_module(
                settings.data,
                connection,
                now=lambda: datetime.now(UTC),
                store_directory=None,
                researchspace_adapters=(configurator, runtime),
            ) as data,
        ):
            await data.knowledge.recover()
            data.knowledge.release_sources.attach(FakeModuleB())
            rules = FakeRules()
            data.knowledge.researchspace.attach_rules(rules)
            yield Fixture(data.knowledge, configurator, runtime, rules)
    finally:
        drop_test_database(settings)


def _request(
    members: list[str], expected: int, model_version: GitObjectId | None = None
) -> VersionRequest:
    return VersionRequest(
        members=[ResultKey.parse(member) for member in members],
        expected_latest_version=expected,
        actor=CURATOR,
        model_version=model_version,
    )


async def test_two_first_releases_at_once_make_one_release_series(published: Fixture) -> None:
    """Sol round 1, S3: both requests read an empty series before either wrote it."""
    knowledge = published.knowledge
    member = await accepted_result(knowledge, curator=CURATOR)
    first, second = await asyncio.gather(
        knowledge.releases.release_dataset(
            PROJECT, metadata=METADATA, request=_request([member], 0)
        ),
        knowledge.releases.release_dataset(
            PROJECT, metadata=METADATA, request=_request([member], 0)
        ),
    )
    assert first == second
    assert len(await knowledge.datasets.list_of_project(PROJECT)) == 1


async def test_the_first_release_creates_the_dataset_and_later_ones_continue_it(
    published: Fixture,
) -> None:
    knowledge = published.knowledge
    member = await accepted_result(knowledge, curator=CURATOR)
    with pytest.raises(DmwError) as refused:
        await knowledge.releases.release_dataset(
            PROJECT, metadata=METADATA, request=_request([member], 1)
        )
    assert refused.value.code is ErrorCode.DATASET_VERSION_CONFLICT
    with pytest.raises(DmwError) as unknown_model:
        await knowledge.releases.release_dataset(
            PROJECT, metadata=METADATA, request=_request([member], 0, GitObjectId.parse("1" * 40))
        )
    assert unknown_model.value.code is ErrorCode.RESOURCE_NOT_FOUND
    assert await knowledge.datasets.list_of_project(PROJECT) == []  # refused: nothing left

    chosen = CollectionVersionRef.parse(fictional.CONTENT_VERSION).commit
    first = await knowledge.releases.release_dataset(
        PROJECT, metadata=METADATA, request=_request([member], 0, chosen)
    )
    assert first.release.number == 1
    assert first.checks_passed
    assert first.checks is not None
    assert first.checks.content_version == fictional.CONTENT_VERSION
    renamed = METADATA.model_copy(update={"title": "Fictional register, second release"})
    second = await knowledge.releases.release_dataset(
        PROJECT, metadata=renamed, request=_request([member], 1)
    )
    assert second.release.dataset_id == first.release.dataset_id
    assert second.release.number == 2
    assert second.release.metadata.title == renamed.title
    repeated = await knowledge.releases.release_dataset(
        PROJECT, metadata=renamed, request=_request([member], 1)
    )
    assert repeated == second  # ADR-0026's key: the same request is the same release
    series = await knowledge.datasets.list_of_project(PROJECT)
    assert len(series) == 1
    assert series[0].metadata.title == renamed.title
    assert series[0].metadata.keywords == ("x",)  # carried over


async def test_a_publication_exports_configures_and_applies_and_records_each_step(
    published: Fixture,
) -> None:
    knowledge, configurator, runtime = (
        published.knowledge,
        published.configurator,
        published.runtime,
    )
    member = await accepted_result(knowledge, curator=CURATOR)
    version = await knowledge.releases.release_dataset(
        PROJECT, metadata=METADATA, request=_request([member], 0)
    )
    researchspace = knowledge.researchspace
    with pytest.raises(DmwError) as off:
        await researchspace.export_release(version, CURATOR)
    assert off.value.code is ErrorCode.RESEARCHSPACE_NOT_ENABLED

    published.rules.publishing.add(fictional.PROJECT)
    await researchspace.rule_changed(PROJECT)
    view = await researchspace.view(PROJECT)
    assert view.available
    assert view.publishes
    assert view.live is None
    assert runtime.applied == []  # nothing of the project is in ResearchSpace yet

    publication = await researchspace.export_release(version, CURATOR)
    assert publication.state is PublicationState.PUBLISHED
    assert publication.configuration_digest == "sha256:" + "a" * 64
    assert publication.export_id is not None
    exports = await knowledge.exports.list_of(version)
    assert [record.state for record in exports] == [ExportState.SUCCEEDED]
    generated = configurator.generated[-1]
    assert generated.project_key == fictional.PROJECT
    assert (
        generated.publication
        == knowledge.iris.dataset_version(DatasetId.parse(version.release.dataset_id), 1).value
    )
    assert generated.model_graphs == (
        knowledge.iris.item_version(FakeModuleB().module).value,
    )  # the source graphs are not model graphs
    assert [graph for graph, _ in generated.shapes] == ["urn:dmw:FIXTURE:shapes"]
    assert generated.package == await knowledge.datasets.package(version, PackageFormat.N_QUADS)
    assert configurator.composed == [(fictional.PROJECT,)]
    assert len(runtime.applied) == 1
    assert (await researchspace.view(PROJECT)).live == publication


async def test_a_failed_step_is_recorded_and_publishing_again_repeats_it(
    published: Fixture,
) -> None:
    knowledge, configurator, runtime = (
        published.knowledge,
        published.configurator,
        published.runtime,
    )
    member = await accepted_result(knowledge, curator=CURATOR)
    version = await knowledge.releases.release_dataset(
        PROJECT, metadata=METADATA, request=_request([member], 0)
    )
    researchspace = knowledge.researchspace
    published.rules.publishing.add(fictional.PROJECT)
    runtime.refuse = True
    failed = await researchspace.export_release(version, CURATOR)
    assert failed.state is PublicationState.FAILED
    assert failed.problem is not None
    assert failed.problem.code == "researchspace_unavailable"
    assert configurator.discarded == [fictional.PROJECT]
    assert configurator.live == set()
    assert (await researchspace.view(PROJECT)).live is None
    runtime.refuse = False
    again = await researchspace.export_release(version, CURATOR)
    assert again.state is PublicationState.PUBLISHED
    # ADR-0026's key (release and target): a release ResearchSpace shows is not exported again.
    assert await researchspace.export_release(version, CURATOR) == again
    assert [p.state for p in await researchspace.list_of(version)] == [
        PublicationState.PUBLISHED,
        PublicationState.FAILED,
    ]


async def test_switching_off_composes_the_app_without_the_project(published: Fixture) -> None:
    knowledge, configurator, runtime = (
        published.knowledge,
        published.configurator,
        published.runtime,
    )
    member = await accepted_result(knowledge, curator=CURATOR)
    version = await knowledge.releases.release_dataset(
        PROJECT, metadata=METADATA, request=_request([member], 0)
    )
    researchspace = knowledge.researchspace
    published.rules.publishing.update({fictional.PROJECT, OTHER_PROJECT})
    configurator.live.add(OTHER_PROJECT)  # the other project published before
    await researchspace.export_release(version, CURATOR)
    assert configurator.composed[-1] == tuple(sorted((fictional.PROJECT, OTHER_PROJECT)))

    published.rules.publishing.discard(fictional.PROJECT)
    await researchspace.rule_changed(PROJECT)
    view = await researchspace.view(PROJECT)
    assert not view.publishes
    assert view.live is None
    assert configurator.composed[-1] == (OTHER_PROJECT,)
    assert runtime.applied[-1].projects == (OTHER_PROJECT,)
    with pytest.raises(DmwError) as off:
        await researchspace.export_release(version, CURATOR)
    assert off.value.code is ErrorCode.RESEARCHSPACE_NOT_ENABLED
