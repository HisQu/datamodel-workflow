"""Spec: `dmw-usage-counts` (dmw.usage_counts) counts, per named project, what each row of the
paper's table of use defines, and writes nothing: the database and the content repositories
are byte for byte the same afterwards. It names projects only by the aliases it is given.
MongoDB and Git; fictional records only."""

from __future__ import annotations

import hashlib
import uuid
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final

import pytest
from pymongo import MongoClient

from dmw.content.corpus.tree_layout import CORPUS_MANIFEST_PATH, document_path
from dmw.content.domain.project_items import CheckRun, CheckRunId
from dmw.content.persistence.mongo import MongoContentRecords
from dmw.content.process.definition_files import serialise_definition
from dmw.content.process.prompts import PromptContent
from dmw.content.process.steps import HumanStepDefinition
from dmw.content.process.workflows import (
    SequenceStructure,
    StepStart,
    StepUse,
    WorkflowContent,
    WorkflowRole,
)
from dmw.content.project.item_kinds import ProjectItemKind, item_path
from dmw.content.project.project_repository import create_project_content_repository
from dmw.content.public.versioning import (
    ChangeSetEvent,
    ChangeSetHistoryEntry,
    ChangeSetRecord,
    ChangeSetState,
    CollectionKind,
    CollectionRecord,
    CommitDescription,
    WriteFile,
)
from dmw.content.versioning.branch_operations import commit_on_branch
from dmw.content.versioning.pygit2_store import CommitterIdentity, Pygit2VersionStoreProvider
from dmw.content.versioning.repository_layout import branch_reference
from dmw.data import (
    CurationDecisionKind,
    CurationState,
    ExtractionRecord,
    GraphDigests,
    build_knowledge_data,
)
from dmw.kernel.checks import CheckKind, CheckReport, CheckResult, CheckStatus
from dmw.kernel.ids import ChangeSetId, CollectionId, ItemId, ProjectId, ThreadId, UserId
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from dmw.kernel.refs import CollectionVersionRef, GitObjectId
from dmw.threads.domain.lifecycles import ThreadState
from dmw.threads.domain.recordings import ImportedExample
from dmw.threads.persistence.imports import ImportRepository, stored_import
from dmw.threads.persistence.thread_records import StoredThread
from dmw.threads.persistence.threads import ThreadRepository
from dmw.usage_counts.counting import count_usage
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.content.process.graph.process_shape_cases import seed_step
from tests.data.knowledge import fictional_facts as fictional
from tests.data.knowledge.persistence.fictional_records import decision
from tests.data.knowledge.test_lineages import _first
from tests.mongo_databases import disposable_mongo_url
from tests.seed.seed_files import item_file_codec

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.kernel.config import DmwSettings
    from dmw.kernel.persistence.ports import DatabaseConnection

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

ALPHA: Final = ProjectId.parse(fictional.PROJECT)
BETA: Final = ProjectId.generate()
OTHER: Final = ProjectId.generate()
ACTOR: Final = UserId.generate()
AT: Final = datetime(2026, 11, 2, 9, 30, tzinfo=UTC)
COMMIT: Final = GitObjectId("3b18e512dba79e4c8300dd08aeb37f8e728b8dad")
OTHER_COMMIT: Final = GitObjectId("4c29f623ecb80f5d9411ee19bfc48f9f839c9ebe")
MAIN: Final = branch_reference("main")
MESSAGE: Final = CommitDescription(message="Fictional fixture", author=None)
SECOND_TRIPLE: Final = '<urn:dmw:entity:ada> <http://example.invalid/fictional#title> "F" .'


async def test_each_row_counts_what_it_defines_and_nothing_is_written(tmp_path: Path) -> None:
    settings = mongo_test_settings(tmp_path)
    try:
        async with open_mongo_database_connection(settings.mongo) as connection:
            await _fixture(settings, connection)
            database_before = _database_snapshot(settings)
            repositories_before = _files_snapshot(settings.content.repositories_root_directory)

            report = await count_usage(settings, connection, {"alpha": ALPHA, "beta": BETA})

            assert _database_snapshot(settings) == database_before
            assert (
                _files_snapshot(settings.content.repositories_root_directory) == repositories_before
            )
    finally:
        release_test_database(settings)

    assert report.other_projects == 1
    assert set(report.projects) == {"alpha", "beta"}
    assert report.projects["alpha"] == {
        "corpus_documents": 3,  # the archived corpus's two are not the project's corpus
        "corpora": 1,
        "own_process_items": 3,  # the Workflow, its own step and a prompt
        "pinned_items_of_other_projects": 2,  # two library steps, one pinned twice
        "change_sets": {
            "opened": 5,
            "merged": 1,
            "sent_back": 2,  # one sent back and resubmitted, one sent back now
            "scrapped": 1,
            "open_now": 3,
            "with_failing_check": 2,  # a failing process check counts; cannot_run does not
        },
        "runs": {"recorded": 3, "completed": 2, "imported": 1},
        "accepted_results": {
            "accepted_results": 3,
            "accepted_instance_data_results": 2,
            "accepted_statements": 3,
            "statements_with_complete_provenance": 2,
            "results_without_resolvable_provenance": 1,
        },
    }
    beta = report.projects["beta"]
    assert beta["own_process_items"] == 0
    assert beta["change_sets"] == {
        "opened": 0,
        "merged": 0,
        "sent_back": 0,
        "scrapped": 0,
        "open_now": 0,
        "with_failing_check": 0,
    }
    assert fictional.PROJECT not in str(report.as_json(None))


async def _fixture(settings: DmwSettings, connection: DatabaseConnection) -> None:
    records = MongoContentRecords(connection)
    provider = Pygit2VersionStoreProvider(
        root_directory=settings.content.repositories_root_directory,
        main_branch_name="main",
        committer=CommitterIdentity(name="Fictional", email="fictional@example.invalid"),
        synchronise_writes_to_disk=False,
    )
    content = await _collection(records, ALPHA, CollectionKind.PROJECT_CONTENT)
    create_project_content_repository(
        provider, collection_id=content, main_branch=MAIN, description=MESSAGE
    )
    _write(provider, content, _own_items())
    corpus = await _collection(records, ALPHA, CollectionKind.CORPUS)
    _write(provider, corpus, _documents(3), first=True)
    archived = await _collection(records, ALPHA, CollectionKind.CORPUS, archived=True)
    _write(provider, archived, _documents(2), first=True)
    beta = await _collection(records, BETA, CollectionKind.PROJECT_CONTENT)
    create_project_content_repository(
        provider, collection_id=beta, main_branch=MAIN, description=MESSAGE
    )
    await _collection(records, OTHER, CollectionKind.PROJECT_CONTENT)
    await _change_sets(records, content, corpus)
    await _threads(connection)
    await _results(settings, connection)


async def _collection(
    records: MongoContentRecords,
    project: ProjectId,
    kind: CollectionKind,
    *,
    archived: bool = False,
) -> CollectionId:
    record = CollectionRecord(
        collection_id=CollectionId.generate(),
        project_id=project,
        kind=kind,
        name="Fictional collection",
        created_by=ACTOR,
        created_at=AT,
        archived_at=AT if archived else None,
    )
    await records.collections.insert(record)
    return record.collection_id


def _write(
    provider: Pygit2VersionStoreProvider,
    collection: CollectionId,
    files: list[WriteFile],
    *,
    first: bool = False,
) -> None:
    store = provider.create(collection) if first else provider.open(collection)
    commit_on_branch(
        store,
        branch=MAIN,
        expected_head=None if first else store.read_reference(MAIN),
        changes=files,
        description=MESSAGE,
    )


def _documents(count: int) -> list[WriteFile]:
    return [
        WriteFile(CORPUS_MANIFEST_PATH, b'{"format": "fictional"}'),
        *(WriteFile(document_path(ItemId.generate()), b"{}") for _ in range(count)),
    ]


def _own_items() -> list[WriteFile]:
    limits = item_file_codec().definition_limits
    step = seed_step(HumanStepDefinition)
    library_step, other_library_step = (f"{ItemId.generate()}@{'5' * 40}" for _ in range(2))
    uses = [
        StepUse(
            key=key,
            step=reference,
            role=WorkflowRole.MAIN,
            start=StepStart.ON_REQUEST,
            input_bindings={},
        )
        for key, reference in (
            ("own", str(step.reference)),
            ("library", library_step),
            ("library_again", library_step),
            ("other_library", other_library_step),
        )
    ]
    workflow = WorkflowContent(
        kind="workflow",
        name="Fictional Workflow",
        description="Runs fictional steps.",
        structure=SequenceStructure(kind="sequence"),
        steps=tuple(uses),
        exports={},
        derived_from=None,
    )
    prompt = PromptContent(kind="prompt", name="Fictional prompt", text="Read {document}.\n")
    items = [
        (ProjectItemKind.WORKFLOW, ItemId.generate(), workflow),
        (ProjectItemKind.STEP, step.reference.item_id, step.content),
        (ProjectItemKind.PROMPT, ItemId.generate(), prompt),
    ]
    return [
        WriteFile(item_path(kind, item_id), serialise_definition(item_id, item, limits))
        for kind, item_id, item in items
    ]


def _change_set(
    collection: CollectionId, state: ChangeSetState, *events: ChangeSetEvent, ready: bool = True
) -> ChangeSetRecord:
    return ChangeSetRecord(
        change_set_id=ChangeSetId.generate(),
        collection_id=collection,
        title="Fictional change",
        target_branch_name="main",
        base_commit=COMMIT,
        state=state,
        revision=1,
        opened_by=ACTOR,
        opened_at=AT,
        merge=None,
        history=tuple(
            ChangeSetHistoryEntry(event=event, actor=ACTOR, at=AT, reason="") for event in events
        ),
        proposal_ready=ready,
    )


def _check_run(
    change_set: ChangeSetRecord,
    commit: GitObjectId,
    model: CheckStatus,
    process: CheckStatus | None = None,
) -> CheckRun:
    def report(status: CheckStatus) -> CheckReport:
        result = CheckResult(
            check_id="fictional",
            kind=CheckKind.CONSISTENCY,
            status=status,
            summary="",
            cannot_run_reason=None,
            findings=(),
            finding_count=0,
            solution_count=None,
        )
        return CheckReport(
            engine="fictional",
            asserted_triple_count=0,
            inferred_triple_count=None,
            results=(result,),
        )

    return CheckRun(
        check_run_id=CheckRunId.generate(),
        change_set_id=change_set.change_set_id,
        version=CollectionVersionRef(collection_id=change_set.collection_id, commit=commit),
        ran_at=AT,
        report=report(model),
        process_report=report(process) if process is not None else None,
    )


async def _change_sets(
    records: MongoContentRecords, content: CollectionId, corpus: CollectionId
) -> None:
    merged = _change_set(content, ChangeSetState.MERGED, ChangeSetEvent.MERGE)
    resubmitted = _change_set(
        content, ChangeSetState.OPEN, ChangeSetEvent.SEND_BACK, ChangeSetEvent.RESUBMIT
    )
    sent_back = _change_set(content, ChangeSetState.SENT_BACK, ChangeSetEvent.SEND_BACK)
    scrapped = _change_set(content, ChangeSetState.SCRAPPED, ChangeSetEvent.SCRAP)
    pending = _change_set(corpus, ChangeSetState.OPEN, ready=False)
    for record in (merged, resubmitted, sent_back, scrapped, pending):
        await records.change_sets.insert(record)
    for run in (
        _check_run(merged, COMMIT, CheckStatus.PASSED, CheckStatus.FAILED),
        _check_run(merged, OTHER_COMMIT, CheckStatus.PASSED, CheckStatus.PASSED),
        _check_run(resubmitted, COMMIT, CheckStatus.CANNOT_RUN),
        _check_run(scrapped, COMMIT, CheckStatus.FAILED),
    ):
        await records.check_runs.insert(run)


def _thread(project: ProjectId, workflow: str | None, *, completed: bool = False) -> StoredThread:
    return StoredThread(
        thread_id=ThreadId.generate().value,
        project_id=project.value,
        title="Fictional Thread",
        parent=None,
        parent_thread_id=None,
        first_own_number=1,
        created_at=AT,
        created_by=ACTOR.value,
        creation_key=None,
        projected_through=1,
        state=ThreadState.SAVED,
        host=ACTOR.value,
        attached_connector=None,
        workflow=workflow,
        open_turn_id=None,
        open_human_step_entry=None,
        last_turn_failed=False,
        workflow_step_failed=False,
        last_entry_number=1,
        last_entry_at=AT,
        workflow_completed=completed,
    )


async def _threads(connection: DatabaseConnection) -> None:
    threads = ThreadRepository(connection)
    imports = ImportRepository(connection)
    imported_run = _thread(ALPHA, fictional.WORKFLOW, completed=True)
    imported_free = _thread(ALPHA, None)
    for stored in (
        _thread(ALPHA, fictional.WORKFLOW, completed=True),
        _thread(ALPHA, fictional.WORKFLOW),
        imported_run,
        imported_free,
        _thread(OTHER, fictional.WORKFLOW),
    ):
        await threads.insert(stored)
    for stored in (imported_run, imported_free):
        await imports.insert(
            stored_import(
                ThreadId(stored.thread_id),
                project_id=ALPHA,
                imported_by=ACTOR,
                imported_at=AT,
                example=ImportedExample(
                    recorded_at=AT,
                    model="fictional",
                    connector_version="0.0.0",
                    recording_sha256="sha256-jcs:" + uuid.uuid4().hex * 2,
                ),
            )
        )


async def _results(settings: DmwSettings, connection: DatabaseConnection) -> None:
    knowledge = build_knowledge_data(
        settings.data, connection, now=lambda: datetime.now(UTC), store_directory=None
    )
    first = _first()
    (statement,) = first.instance_data.statements if first.instance_data else ()
    two_statements = first.instance_data.model_copy(  # type: ignore[union-attr]
        update={
            "statements": (
                statement,
                statement.model_copy(update={"triples": (SECOND_TRIPLE,)}),
            )
        }
    )
    accepted = [
        first.model_copy(update={"instance_data": two_statements}),
        fictional.agent_facts(output_entry=9),  # an annotation set: no statements
    ]
    for facts in accepted:
        await knowledge.extractions.record(facts)
        await knowledge.extractions.decide(
            facts.source, kind=CurationDecisionKind.ACCEPT, comment="", curator=ACTOR
        )
    await knowledge.extractions.record(first.model_copy(update={"output_entry": 11}))
    unresolvable = ExtractionRecord(
        facts=first.model_copy(update={"output_entry": 13}),
        state=CurationState.PROPOSED,
        digests=GraphDigests(
            mapping_version="1",
            assertion="sha256:" + "a" * 64,
            provenance="sha256:" + "a" * 64,
            quads=1,
        ),
        recorded_at=AT,
        decisions=(),
    )
    await knowledge.records.extractions.insert(
        unresolvable.model_copy(
            update={
                "state": CurationState.ACCEPTED,
                "decisions": (decision(unresolvable, CurationDecisionKind.ACCEPT),),
            }
        )
    )


def _database_snapshot(settings: DmwSettings) -> dict[str, object]:
    client: MongoClient[dict[str, object]] = MongoClient(disposable_mongo_url())
    try:
        database = client[settings.mongo.database_name]
        return {
            name: (
                sorted(repr(document) for document in database[name].find()),
                database[name].index_information(),
            )
            for name in sorted(database.list_collection_names())
        }
    finally:
        client.close()


def _files_snapshot(root: Path) -> dict[str, str]:
    return {
        path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }
