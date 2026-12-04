"""Knowledge data over MongoDB and the Oxigraph store (knowledge-data.md K-1, K-5 to K-7):
recording is idempotent; only accepted results enter a dataset version; a version never
changes and its package is the same bytes every time; an export pushes every graph to a
Graph Store, and a failure is recorded, not lost. Fictional facts only."""

from __future__ import annotations

import json
import urllib.request
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pyoxigraph
import pytest
import pytest_asyncio

from dmw.data import (
    AgentGeneration,
    CurationDecisionKind,
    CurationState,
    DatasetId,
    DatasetMetadata,
    DatasetVersion,
    ExportId,
    ExportRecord,
    ExportState,
    ExtractionFacts,
    PackageFormat,
    open_data_module,
)
from dmw.kernel.digests import sha256_digest
from dmw.kernel.dmw_terms import ProvenanceRole
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ProjectId, TurnId, UserId
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from dmw.kernel.refs import ThreadEntryRef
from tests.content.mongo_support import (
    mongo_test_settings,
    release_test_database,
)
from tests.data.knowledge import fictional_facts as fictional
from tests.data.knowledge.curation_support import accepted_result, new_dataset, next_version
from tests.data.knowledge.graph_store_stand_in import GraphStoreStandIn
from tests.data.knowledge.passing_release_checks import with_passing_checks
from tests.support import unused_local_port

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Iterator

    from dmw.data import KnowledgeData

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

TOKEN: Final = "fictional-graph-store-token"  # noqa: S105 - fictional
CURATOR: Final = UserId.generate()
METADATA: Final = DatasetMetadata(
    title="Fictional register persons",
    description="Persons and places in an invented register.",
    licence="CC-BY-4.0",
    keywords=("fictional", "register"),
)


@pytest.fixture
def stand_in() -> Iterator[GraphStoreStandIn]:
    with GraphStoreStandIn(0, token=TOKEN) as running:
        yield running


@pytest_asyncio.fixture
async def knowledge(tmp_path: Path, stand_in: GraphStoreStandIn) -> AsyncIterator[KnowledgeData]:
    mapping_file = Path(__file__).parents[3] / "seed/rg/provenance-mapping.toml"
    settings = mongo_test_settings(
        tmp_path,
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
        bearer_token = "{TOKEN}"
        [[data.exports.targets]]
        id = "nowhere"
        title = "A Graph Store nobody runs"
        kind = "graph_store"
        endpoint = "http://127.0.0.1:{unused_local_port()}/store"
        bearer_token = ""
        [[data.exports.targets]]
        id = "qlever-files"
        title = "Files for a QLever index"
        kind = "directory"
        directory = "{(tmp_path / "exports").as_posix()}"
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
            yield data.knowledge
    finally:
        release_test_database(settings)


def _open_export(requested_at: datetime, state: ExportState) -> ExportRecord:
    return ExportRecord(
        export_id=str(ExportId.generate()),
        dataset_id=str(DatasetId.generate()),
        version=1,
        project_id=str(ProjectId.generate()),
        target_id="stand-in",
        target_kind="graph_store",
        state=state,
        requested_by=str(UserId.generate()),
        requested_at=requested_at,
        finished_at=None,
        package_digest=sha256_digest(b"fictional package"),
        graphs=(),
        problem=None,
    )


async def test_recovery_fails_only_the_exports_a_stopped_server_left_open(
    knowledge: KnowledgeData,
) -> None:
    # Spec: Exports.recover, "an export left running or requested by a stopped server
    # failed" (export_interrupted). The server runs it in the background once MongoDB answers,
    # after it serves requests; an export this server requested since it started is its own
    # and finishes (batch 73's merge gate: the first round failed a test's export in flight,
    # and its own finish answered 409).
    earlier = datetime.now(UTC) - timedelta(hours=1)
    left = [_open_export(earlier, state) for state in (ExportState.REQUESTED, ExportState.RUNNING)]
    own = [
        _open_export(datetime.now(UTC), state)
        for state in (ExportState.REQUESTED, ExportState.RUNNING)
    ]
    for record in (*left, *own):
        await knowledge.records.exports.insert(record)

    await knowledge.exports.recover()

    failed = {
        record.export_id: record
        for record in await knowledge.records.exports.list_in_state(ExportState.FAILED)
    }
    open_ids = {
        record.export_id
        for state in (ExportState.REQUESTED, ExportState.RUNNING)
        for record in await knowledge.records.exports.list_in_state(state)
    }
    assert {record.export_id for record in left} <= set(failed)
    problems = [failed[record.export_id].problem for record in left]
    assert [problem.code if problem else None for problem in problems] == [
        ErrorCode.EXPORT_INTERRUPTED.identifier
    ] * len(left)
    assert {record.export_id for record in own} <= open_ids


async def test_recording_is_idempotent_and_the_store_answers_with_provenance(
    knowledge: KnowledgeData,
) -> None:
    facts = fictional.agent_facts()
    first = await knowledge.extractions.record(facts)
    again = await knowledge.extractions.record(facts)
    with pytest.raises(DmwError) as other:
        await knowledge.extractions.record(
            facts.model_copy(
                update={"annotations": facts.annotations[:1], "labels": facts.labels[:1]}
            )
        )

    assert (first.created, again.created) == (True, False)
    assert again.record == first.record
    assert first.record.state is CurationState.PROPOSED
    assert first.record.digests.mapping_version == "dmw-provenance@3"
    assert knowledge.mapping.mapping_version == "dmw-standard-provenance@1"
    other_facts = facts.model_copy(update={"project_id": str(ProjectId.generate())})
    # Use another source: an already recorded output cannot change its project.
    other_facts = other_facts.model_copy(update={"output_entry": facts.output_entry + 1})
    other_record = await knowledge.extractions.record(other_facts)
    assert other_record.record.digests.mapping_version == "dmw-standard-provenance@1"
    assert other.value.code is ErrorCode.IDEMPOTENCY_KEY_CONFLICT
    table = await knowledge.queries.select(
        ProjectId.parse(fictional.PROJECT),
        """PREFIX oa: <http://www.w3.org/ns/oa#>
        PREFIX prov: <http://www.w3.org/ns/prov#>
        SELECT ?segment ?activity WHERE {
          GRAPH ?data { ?annotation oa:hasTarget/oa:hasSource ?segment }
          GRAPH ?provenance { ?data prov:wasGeneratedBy ?activity }
        }""",
    )
    iris = knowledge.iris
    assert {row[1] for row in table.rows} == {
        f"<{iris.turn(facts.source.thread_id, _turn(facts)).value}>"
    }
    assert len(table.rows) == len(facts.annotations)
    other_project = await knowledge.queries.select(ProjectId.generate(), "ASK { ?s ?p ?o }")
    assert other_project.rows == ()


async def test_only_accepted_results_enter_a_version_and_a_version_never_changes(
    knowledge: KnowledgeData,
) -> None:
    project = ProjectId.parse(fictional.PROJECT)
    proposed = await knowledge.extractions.record(fictional.agent_facts(output_entry=3))
    dataset = await new_dataset(knowledge, project, METADATA, CURATOR)
    dataset_id = DatasetId.parse(dataset.dataset_id)
    with pytest.raises(DmwError) as not_accepted:
        await next_version(
            knowledge,
            dataset_id,
            members=[proposed.record.facts.source],
            expected_latest_version=0,
            actor=CURATOR,
        )
    with pytest.raises(DmwError) as no_reason:
        await knowledge.extractions.decide(
            proposed.record.facts.source,
            kind=CurationDecisionKind.REJECT,
            comment=" ",
            curator=CURATOR,
        )
    member = await accepted_result(knowledge, curator=CURATOR, output_entry=7)
    with pytest.raises(DmwError) as twice:
        await knowledge.extractions.decide(
            _source(member), kind=CurationDecisionKind.REJECT, comment="Late.", curator=CURATOR
        )

    first = await next_version(
        knowledge, dataset_id, members=[_source(member)], expected_latest_version=0, actor=CURATOR
    )
    package = await knowledge.datasets.package(first, PackageFormat.N_QUADS)
    await knowledge.datasets.update(dataset_id, METADATA.model_copy(update={"title": "Renamed"}))
    second_member = await accepted_result(knowledge, curator=CURATOR, output_entry=13)
    with pytest.raises(DmwError) as stale:
        await next_version(
            knowledge,
            dataset_id,
            members=[_source(second_member)],
            expected_latest_version=0,
            actor=CURATOR,
        )
    second = await next_version(
        knowledge,
        dataset_id,
        members=[_source(member), _source(second_member)],
        expected_latest_version=1,
        actor=CURATOR,
    )

    assert not_accepted.value.code is ErrorCode.DATASET_MEMBER_INVALID
    assert no_reason.value.code is ErrorCode.INVALID_VALUE
    assert twice.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION
    assert stale.value.code is ErrorCode.DATASET_VERSION_CONFLICT
    assert (first.release.number, second.release.number) == (1, 2)
    reread = await knowledge.datasets.version(dataset_id, 1)
    assert reread == first, "a version never changes"
    assert reread.release.metadata.title == METADATA.title
    assert await knowledge.datasets.package(reread, PackageFormat.N_QUADS) == package
    assert sha256_digest(package) == first.package_digest
    trig = await knowledge.datasets.package(reread, PackageFormat.TRIG)
    assert trig == await knowledge.datasets.package(reread, PackageFormat.TRIG)
    for content, rdf_format in (
        (package, pyoxigraph.RdfFormat.N_QUADS),
        (trig, pyoxigraph.RdfFormat.TRIG),
    ):
        store = pyoxigraph.Store()
        store.load(content, rdf_format)
        assert len(store) == first.package_quads
    second_package = await knowledge.datasets.package(second, PackageFormat.N_QUADS)
    assert b"Renamed" in second_package
    assert b"Renamed" not in package


async def test_a_version_without_a_check_report_keeps_its_bytes_but_is_not_exported(
    knowledge: KnowledgeData,
) -> None:
    """D4: what leaves DMW was checked as a whole. A version made before the release checks
    (or without module B, as here) has no report: it stays valid and readable, byte for
    byte, but an export is refused with nothing written."""
    member = await accepted_result(knowledge, curator=CURATOR, output_entry=7)
    dataset = await new_dataset(knowledge, ProjectId.parse(fictional.PROJECT), METADATA, CURATOR)
    version = await next_version(
        knowledge,
        DatasetId.parse(dataset.dataset_id),
        members=[_source(member)],
        expected_latest_version=0,
        actor=CURATOR,
    )
    stored_before_d4 = version.model_dump(mode="json", exclude={"checks"})

    with pytest.raises(DmwError) as refused:
        await knowledge.exports.push(version, target_id="stand-in", actor=CURATOR)

    assert version.checks is None
    assert refused.value.code is ErrorCode.DATASET_VERSION_UNCHECKED
    assert await knowledge.exports.list_of(version) == []
    assert DatasetVersion.model_validate(stored_before_d4) == version
    package = await knowledge.datasets.package(version, PackageFormat.N_QUADS)
    assert sha256_digest(package) == version.package_digest


async def test_an_export_pushes_every_graph_and_a_failure_is_recorded(
    knowledge: KnowledgeData, stand_in: GraphStoreStandIn, tmp_path: Path
) -> None:
    project = ProjectId.parse(fictional.PROJECT)
    member = await accepted_result(knowledge, curator=CURATOR, output_entry=7)
    dataset = await new_dataset(knowledge, project, METADATA, CURATOR)
    version = with_passing_checks(
        await next_version(
            knowledge,
            DatasetId.parse(dataset.dataset_id),
            members=[_source(member)],
            expected_latest_version=0,
            actor=CURATOR,
        )
    )

    pushed = await knowledge.exports.push(version, target_id="stand-in", actor=CURATOR)
    again = await knowledge.exports.push(version, target_id="stand-in", actor=CURATOR)
    answer = _query(
        stand_in.query_url,
        f"""PREFIX prov: <http://www.w3.org/ns/prov#>
        PREFIX oa: <http://www.w3.org/ns/oa#>
        SELECT ?segment ?model WHERE {{
          ?annotation oa:hasTarget/oa:hasSource ?segment .
          ?data prov:wasGeneratedBy ?turn .
          ?turn prov:qualifiedAssociation ?association .
          ?association prov:hadRole <{ProvenanceRole.AGENT.iri.value}> ; prov:agent ?model .
          FILTER(STRSTARTS(STR(?annotation), STR(?data)))
        }}""",
    )
    failed = await knowledge.exports.push(version, target_id="nowhere", actor=CURATOR)
    files = await knowledge.exports.push(version, target_id="qlever-files", actor=CURATOR)

    assert pushed.state is ExportState.SUCCEEDED
    assert len(pushed.graphs) == 3, "the result's two graphs and the version's metadata graph"
    assert {receipt.digest for receipt in again.graphs} == {r.digest for r in pushed.graphs}
    assert {row["model"] for row in answer} == {
        f"<{knowledge.iris.software_agent('agent', 'fake-agent', 'fictional-model-1').value}>"
    }
    assert failed.state is ExportState.FAILED
    assert failed.problem is not None
    assert failed.problem.code == "export_target_failed"
    assert TOKEN not in failed.model_dump_json()
    assert files.state is ExportState.SUCCEEDED
    written = (tmp_path / "exports" / f"{dataset.dataset_id}-v1.nq").read_bytes()
    assert written == await knowledge.datasets.package(version, PackageFormat.N_QUADS)
    listed = await knowledge.exports.list_of(version)
    assert {record.export_id for record in listed} == {
        record.export_id for record in (pushed, again, failed, files)
    }


def _query(url: str, query: str) -> list[dict[str, str]]:
    request = urllib.request.Request(  # noqa: S310 - the local stand-in
        url, data=query.encode(), method="POST", headers={"Authorization": f"Bearer {TOKEN}"}
    )
    with urllib.request.urlopen(request, timeout=5) as response:  # noqa: S310
        rows: list[dict[str, str]] = json.loads(response.read())["rows"]
    return rows


def _source(text: str) -> ThreadEntryRef:
    return ThreadEntryRef.parse(text)


def _turn(facts: ExtractionFacts) -> TurnId:
    assert isinstance(facts.generation, AgentGeneration)
    return TurnId.parse(facts.generation.turn_id)
