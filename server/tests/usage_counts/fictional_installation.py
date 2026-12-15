"""A fictional installation for the usage counts' spec test: three projects with corpora,
items, change sets, check runs, Threads and extraction results, written through DMW's own
adapters and services. MongoDB and Git; fictional records only."""

from __future__ import annotations

import hashlib
import uuid
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final

from pymongo import MongoClient

from dmw.accounts import (
    AccountRole,
    AccountState,
    DisplayName,
    EmailAddress,
    User,
)
from dmw.accounts.domain.users import AccountKind
from dmw.accounts.persistence.users import USERS_COLLECTION_NAME, UserRepository
from dmw.content.corpus.tree_layout import CORPUS_MANIFEST_PATH, document_path
from dmw.content.domain.project_items import CheckRun, CheckRunId
from dmw.content.persistence.mongo import MongoContentRecords
from dmw.content.process.artifacts import ArtifactContent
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
from dmw.content.project.competency_question_files import serialise_competency_question
from dmw.content.project.item_contents import CompetencyQuestionContent
from dmw.content.project.item_edits import file_suffix_of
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
from dmw.content.reviews.history import HistoricalActor, ReviewHistory
from dmw.content.versioning.branch_operations import commit_on_branch
from dmw.content.versioning.pygit2_store import CommitterIdentity, Pygit2VersionStoreProvider
from dmw.content.versioning.repository_layout import branch_reference
from dmw.data import (
    CurationDecisionKind,
    CurationState,
    ExtractionRecord,
    GraphDigests,
    KnowledgeData,
    open_data_module,
)
from dmw.kernel.checks import CheckKind, CheckReport, CheckResult, CheckStatus
from dmw.kernel.ids import ChangeSetId, CollectionId, ItemId, ProjectId, ThreadId, UserId
from dmw.kernel.refs import CollectionVersionRef, GitObjectId
from dmw.threads.domain.lifecycles import ThreadState
from dmw.threads.domain.recordings import ImportedExample
from dmw.threads.persistence.imports import ImportRepository, stored_import
from dmw.threads.persistence.thread_records import StoredThread
from dmw.threads.persistence.threads import ThreadRepository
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

ALPHA: Final = ProjectId.parse(fictional.PROJECT)
BETA: Final = ProjectId.generate()
OTHER: Final = ProjectId.generate()
ACTOR: Final = UserId.generate()
AT: Final = datetime(2026, 11, 2, 9, 30, tzinfo=UTC)
COMMIT: Final = GitObjectId("3b18e512dba79e4c8300dd08aeb37f8e728b8dad")
OTHER_COMMIT: Final = GitObjectId("4c29f623ecb80f5d9411ee19bfc48f9f839c9ebe")
MAIN: Final = branch_reference("main")
MESSAGE: Final = CommitDescription(message="Fictional fixture", author=None)
LIBRARY_STEP: Final = ItemId.generate()
"""A library step alpha's Workflow pins (twice)."""
OTHER_LIBRARY_STEP: Final = ItemId.generate()
BOUND_WORKFLOW: Final = ItemId.generate()
"""A library Workflow alpha's bindings run."""
SECOND_TRIPLE: Final = '<urn:dmw:entity:ada> <http://example.invalid/fictional#title> "F" .'


async def fictional_installation(settings: DmwSettings, connection: DatabaseConnection) -> None:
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
    other = await _collection(records, OTHER, CollectionKind.PROJECT_CONTENT)
    create_project_content_repository(
        provider, collection_id=other, main_branch=MAIN, description=MESSAGE
    )
    await _change_sets(records, content, corpus, await _installation(connection))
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
    library_step, other_library_step = (
        f"{item}@{'5' * 40}" for item in (LIBRARY_STEP, OTHER_LIBRARY_STEP)
    )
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
    prompt_id = ItemId.generate()
    bindings = ArtifactContent.model_validate(
        {
            "kind": "artifact",
            "name": "Fictional bindings",
            "media_type": "application/json",
            "schema": "dmw-bindings/1",
            "derived_from": [],
            "content": {
                "module": "project",
                "libraries": {},
                "roles": {"annotation_guideline": str(prompt_id)},
                "workflows": [str(BOUND_WORKFLOW)],
            },
            "description": "Binds a fictional role to the project's own prompt.",
        }
    )
    items = [
        (ProjectItemKind.WORKFLOW, ItemId.generate(), workflow),
        (ProjectItemKind.STEP, step.reference.item_id, step.content),
        (ProjectItemKind.PROMPT, prompt_id, prompt),
        (ProjectItemKind.ARTIFACT, ItemId.generate(), bindings),
    ]
    question_id = ItemId.generate()
    question = CompetencyQuestionContent(
        kind="competency_question",
        question="Which fictional persons are there?",
        sparql="SELECT ?person WHERE { ?person a <http://example.invalid/fictional#Person> }",
        example_answer=None,
        expected_result=None,
        tags=(),
    )
    return [
        *(
            WriteFile(
                item_path(kind, item_id, file_suffix_of(item)),
                serialise_definition(item_id, item, limits),
            )
            for kind, item_id, item in items
        ),
        WriteFile(
            item_path(ProjectItemKind.COMPETENCY_QUESTION, question_id),
            serialise_competency_question(question_id, question),
        ),
    ]


def _change_set(
    collection: CollectionId,
    state: ChangeSetState,
    *events: ChangeSetEvent,
    ready: bool = True,
    opened_by: UserId = ACTOR,
    replayed: bool = False,
) -> ChangeSetRecord:
    return ChangeSetRecord(
        change_set_id=ChangeSetId.generate(),
        collection_id=collection,
        title="Fictional change",
        target_branch_name="main",
        base_commit=COMMIT,
        state=state,
        revision=1,
        opened_by=opened_by,
        opened_at=AT,
        merge=None,
        history=tuple(
            ChangeSetHistoryEntry(event=event, actor=ACTOR, at=AT, reason="") for event in events
        ),
        proposal_ready=ready,
        imported_review_history=_review_history(state) if replayed else None,
    )


def _review_history(state: ChangeSetState) -> ReviewHistory:
    return ReviewHistory(
        source_change_set_id=str(uuid.uuid4()),
        reviewed_head=str(COMMIT),
        state=state,
        author=HistoricalActor(display_name="Fictional", email="fictional@example.invalid"),
        opened_at=AT,
        transitions=(),
        decisions=(),
    )


async def _installation(connection: DatabaseConnection) -> UserId:
    """The installation's own account, as its first start makes it."""
    account = User(
        id=UserId.generate(),
        email=EmailAddress("installation@dmw.invalid"),
        display_name=DisplayName("DMW"),
        account_role=AccountRole.ADMINISTRATOR,
        state=AccountState.ACTIVE,
        created_at=AT,
        email_verified=True,
        kind=AccountKind.INSTALLATION,
    )
    users = UserRepository(connection.document_collection(USERS_COLLECTION_NAME))
    await users.insert(account, None, first_administrator=False)
    return account.id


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
    records: MongoContentRecords, content: CollectionId, corpus: CollectionId, installation: UserId
) -> None:
    merged = _change_set(content, ChangeSetState.MERGED, ChangeSetEvent.MERGE)
    resubmitted = _change_set(
        content, ChangeSetState.OPEN, ChangeSetEvent.SEND_BACK, ChangeSetEvent.RESUBMIT
    )
    sent_back = _change_set(content, ChangeSetState.SENT_BACK, ChangeSetEvent.SEND_BACK)
    scrapped = _change_set(content, ChangeSetState.SCRAPPED, ChangeSetEvent.SCRAP, replayed=True)
    pending = _change_set(corpus, ChangeSetState.OPEN, ready=False)
    library_update = _change_set(
        content, ChangeSetState.MERGED, ChangeSetEvent.MERGE, opened_by=installation
    )
    for record in (merged, resubmitted, sent_back, scrapped, pending, library_update):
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
    """Results recorded and accepted through knowledge data's own service, which writes
    their graphs to a running (in-memory) store; the counts later read no store at all."""
    async with open_data_module(
        settings.data, connection, now=lambda: datetime.now(UTC), store_directory=None
    ) as data:
        await data.knowledge.recover()
        await _record_results(data.knowledge)


async def _record_results(knowledge: KnowledgeData) -> None:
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


def database_snapshot(settings: DmwSettings) -> dict[str, object]:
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


def files_snapshot(root: Path) -> dict[str, str]:
    return {
        path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }
