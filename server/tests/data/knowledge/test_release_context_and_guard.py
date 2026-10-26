"""A release carries the model and source graphs its members rest on (knowledge-data.md
K-10), rebuilt from exact versions; and the export guard refuses to overwrite a graph the
target holds differently from what DMW last wrote (K-7). MongoDB, a Graph Store stand-in
and a fake module B; fictional facts only."""

from __future__ import annotations

import urllib.parse
import urllib.request
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest
import pytest_asyncio

from dmw.data import (
    CurationDecisionKind,
    DatasetId,
    DatasetMetadata,
    ExportState,
    ExtractionFacts,
    InstanceDataFacts,
    ModelModule,
    PackageFormat,
    RecordedEvidence,
    RecordedStatement,
    SourceDocument,
    SourceSegment,
    open_data_module,
)
from dmw.data.knowledge.graphs.provenance import provenance_quads
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId, ProjectId, UserId
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from dmw.kernel.rdf import Iri, Literal
from dmw.kernel.rdf_vocabularies import PROV
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from tests.content.mongo_support import (
    KNOWLEDGE_TEST_DATABASE_PREFIX,
    drop_test_database,
    mongo_test_settings,
)
from tests.data.knowledge import fictional_facts as fictional
from tests.data.knowledge.graph_store_stand_in import GraphStoreStandIn
from tests.data.knowledge.passing_release_checks import PassingReleaseChecks
from tests.support import unused_local_port

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Callable, Iterator, Sequence

    from dmw.data import DatasetVersion, KnowledgeData

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

CURATOR: Final = UserId.generate()
METADATA: Final = DatasetMetadata(
    title="Fictional register persons", description="", licence="CC-BY-4.0", keywords=()
)
TEXT: Final = "Ada of Elsewhy, cleric of Fictitown."
EX: Final = "http://example.invalid/fictional#"


class FakeModuleB(PassingReleaseChecks):
    """Module B's immutable versions, as the port hands them over."""

    def __init__(self) -> None:
        self.module = VersionRef.parse(fictional.CONTENT_VERSION)

    async def model_modules(
        self, content_version: CollectionVersionRef, *, blank_node: Callable[[VersionRef, str], Iri]
    ) -> Sequence[ModelModule]:
        assert str(content_version) == fictional.CONTENT_VERSION
        return [
            ModelModule(
                reference=self.module,
                triples=(
                    (Iri(f"{EX}Person"), Iri(f"{EX}note"), blank_node(self.module, "b1o1")),
                    (Iri(f"{EX}Person"), Iri(f"{EX}label"), Literal("Person", None, "en")),
                ),
            )
        ]

    async def source_document(self, reference: VersionRef) -> SourceDocument:
        return SourceDocument(
            reference=reference,
            key="1/1",
            text=TEXT,
            segments=(
                SourceSegment(path="", segment_type="entry", ordinal=None, start=0, end=len(TEXT)),
                SourceSegment(path="head", segment_type="head", ordinal=None, start=0, end=14),
            ),
        )


@pytest.fixture
def stand_in() -> Iterator[GraphStoreStandIn]:
    with GraphStoreStandIn(unused_local_port(), token=None) as running:
        yield running


@pytest_asyncio.fixture
async def knowledge(tmp_path: Path, stand_in: GraphStoreStandIn) -> AsyncIterator[KnowledgeData]:
    mapping_file = Path(__file__).parents[3] / "seed/rg/provenance-mapping.toml"
    settings = mongo_test_settings(
        tmp_path,
        database_prefix=KNOWLEDGE_TEST_DATABASE_PREFIX,
        extra_configuration=f"""
        [data.knowledge.project_provenance_mapping_files]
        "{fictional.PROJECT}" = "{mapping_file.as_posix()}"
        [data.exports]
        request_timeout_seconds = 5
        [[data.exports.targets]]
        id = "stand-in"
        title = "Local Graph Store stand-in"
        kind = "graph_store"
        endpoint = "{stand_in.endpoint}"
        bearer_token = ""
        """,
    )
    try:
        async with (
            open_mongo_database_connection(settings.mongo) as connection,
            open_data_module(
                settings.data, connection, now=lambda: datetime.now(UTC), store_directory=None
            ) as data,
        ):
            await data.knowledge.recover()
            data.knowledge.release_sources.attach(FakeModuleB())
            yield data.knowledge
    finally:
        drop_test_database(settings)


async def _version(knowledge: KnowledgeData) -> DatasetVersion:
    recorded = await knowledge.extractions.record(fictional.agent_facts())
    source = recorded.record.facts.source
    await knowledge.extractions.decide(
        source, kind=CurationDecisionKind.ACCEPT, comment="", curator=CURATOR
    )
    dataset = await knowledge.datasets.create(ProjectId.parse(fictional.PROJECT), METADATA, CURATOR)
    return await knowledge.datasets.create_version(
        DatasetId.parse(dataset.dataset_id),
        members=[source],
        expected_latest_version=0,
        actor=CURATOR,
    )


async def test_a_release_carries_the_model_and_source_graphs_and_rebuilds_them_byte_for_byte(
    knowledge: KnowledgeData,
) -> None:
    version = await _version(knowledge)
    release = version.release
    document = VersionRef.parse(fictional.DOCUMENT)
    names = {
        knowledge.iris.item_version(VersionRef.parse(fictional.CONTENT_VERSION)).value,
        knowledge.iris.item_version(document).value,
    }

    assert set(release.context.graphs) == names
    package = await knowledge.datasets.export_package(version)
    assert names <= {graph.value for graph in package.graphs}
    nquads = package.n_quads.decode()
    assert f'"{TEXT}"' in nquads  # the full text sits in the source graph (Q-126)
    assert "/blank-nodes/b1o1>" in nquads
    assert await knowledge.datasets.package(version, PackageFormat.N_QUADS) == package.n_quads


def _put(endpoint: str, graph: str, body: bytes) -> None:
    request = urllib.request.Request(  # noqa: S310 - a local stand-in
        f"{endpoint}?graph={urllib.parse.quote(graph, safe='')}", data=body, method="PUT"
    )
    urllib.request.urlopen(request, timeout=5).close()  # noqa: S310 - a local stand-in


async def test_the_export_guard_blocks_a_changed_target_graph_and_passes_an_unchanged_one(
    knowledge: KnowledgeData, stand_in: GraphStoreStandIn
) -> None:
    version = await _version(knowledge)
    first = await knowledge.exports.push(version, target_id="stand-in", actor=CURATOR)
    unchanged = await knowledge.exports.push(version, target_id="stand-in", actor=CURATOR)
    assert (first.state, unchanged.state) == (ExportState.SUCCEEDED, ExportState.SUCCEEDED)
    assert all(receipt.read_back is not None for receipt in first.graphs)

    changed = first.graphs[0].graph
    _put(stand_in.endpoint, changed, b"<http://x/s> <http://x/p> <http://x/o> .\n")
    with pytest.raises(DmwError) as refused:
        await knowledge.exports.push(version, target_id="stand-in", actor=CURATOR)
    assert refused.value.code is ErrorCode.EXPORT_TARGET_CHANGED
    assert refused.value.details["graphs"] == [changed]

    captured = await knowledge.exports.push(
        version,
        target_id="stand-in",
        actor=CURATOR,
        captured=frozenset({changed}),
    )
    assert captured.state is ExportState.SUCCEEDED


async def test_a_multi_document_instance_result_derives_from_and_releases_every_source(
    knowledge: KnowledgeData,
) -> None:
    first = fictional.DOCUMENT
    second = str(VersionRef(ItemId.generate(), VersionRef.parse(first).version))
    documents = tuple(sorted((first, second)))
    base = fictional.agent_facts()
    facts = ExtractionFacts.model_validate(
        {
            **base.model_dump(),
            "documents": documents,
            "label_list": None,
            "annotations": (),
            "labels": (),
            "instance_data": InstanceDataFacts(
                model=fictional.CONTENT_VERSION,
                statements=(
                    RecordedStatement(
                        triples=(f'<urn:dmw:entity:ada> <{EX}label> "Ada" .',),
                        evidence=tuple(
                            RecordedEvidence(
                                segment=f"{document}#head",
                                start=0,
                                end=14,
                                quote="Ada of Elsewhy",
                            )
                            for document in documents
                        ),
                        note="",
                    ),
                ),
            ),
        }
    )
    provenance = provenance_quads(facts, knowledge.iris)
    expected = {knowledge.iris.item_version(VersionRef.parse(document)) for document in documents}
    derived = {quad.object for quad in provenance if quad.predicate == PROV["wasDerivedFrom"]}
    assert expected <= derived
    await knowledge.extractions.record(facts)
    await knowledge.extractions.decide(
        facts.source,
        kind=CurationDecisionKind.ACCEPT,
        comment="",
        curator=CURATOR,
    )
    dataset = await knowledge.datasets.create(ProjectId.parse(fictional.PROJECT), METADATA, CURATOR)
    version = await knowledge.datasets.create_version(
        DatasetId.parse(dataset.dataset_id),
        members=[facts.source],
        expected_latest_version=0,
        actor=CURATOR,
    )
    assert version.release.context.documents == documents
    package = await knowledge.datasets.export_package(version)
    assert {iri.value for iri in expected} <= set(version.release.context.graphs)
    assert expected <= set(package.graphs)
