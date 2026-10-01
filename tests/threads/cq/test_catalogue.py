"""Pinned catalogue CQs are local question inputs, never release approvals."""

from __future__ import annotations

from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    ResourceNotFound,
)

from dataclasses import replace
from types import SimpleNamespace
from datetime import UTC, datetime
from datamodel_workflow.threads.records import stored_item
from datamodel_workflow.threads.repository import ThreadRepository

from tests.support.threads import thread_record

import pytest

from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.datamodel_snapshots.models import ManifestSource
from datamodel_workflow.threads.cq.catalogue import (
    CatalogueCQModule,
    PinnedCQCatalogue,
    catalogue_menu,
    catalogue_snapshot,
)
from datamodel_workflow.threads.cq.decisions import (
    load_cq_decision_item,
    save_cq_decision,
)
from datamodel_workflow.threads.cq.contracts import (
    CQDecisionRequest,
    CQSourceSelection,
    CatalogueCQSource,
)
from datamodel_workflow.threads.cq.sources import (
    require_cq_decision_lineage,
    resolve_cq_sources,
)
from datamodel_workflow.threads.cq.transform import transform_questions
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.validation.models import CompetencyQuestion, ExpectedAnswer
from tests.support.modelling_actions import start_model_thread

_CLOSURE = "a" * 64
_MODULE = "rgo_core"

pytest_plugins = ("tests.support.mongo", "tests.support.modelling_routes")


def _catalogue(*questions: CompetencyQuestion) -> PinnedCQCatalogue:
    return PinnedCQCatalogue(
        _CLOSURE,
        (
            CatalogueCQModule(
                _MODULE,
                ManifestSource(
                    repository="ontology",
                    commit_sha="b" * 40,
                    path="cqs/core.json",
                    sha256="c" * 64,
                    blob_sha="d" * 40,
                ),
                questions,
            ),
        ),
    )


def _question(cq_id: str = "CQ1") -> CompetencyQuestion:
    return CompetencyQuestion(
        cq_id=cq_id,
        question="Who petitioned?",
        origin="reviewed-catalogue",
        revision="3",
        module_id=_MODULE,
        scope="segment",
        query="ASK { ?s ?p ?o }",
        expected=ExpectedAnswer("review:3", ask=False),
        reviewed_revision="review:3",
        source_commit_sha="b" * 40,
    )


def _source(cq_id: str = "CQ1") -> CatalogueCQSource:
    return CatalogueCQSource(
        kind="catalogue",
        closure_sha256=_CLOSURE,
        module_id=_MODULE,
        cq_id=cq_id,
    )


def test_menu_and_snapshot_share_one_local_proposal_and_preserve_original_row() -> None:
    catalogue = _catalogue(_question())
    menu = catalogue_menu(catalogue)
    choice = menu["modules"][0]["questions"][0]
    snapshot = catalogue_snapshot(catalogue, _source())
    proposal = choice["proposal"]

    assert choice["source"] == _source().model_dump(mode="json")
    assert proposal == snapshot.collection.questions[0].model_dump(mode="json")
    assert proposal["id"].startswith("cq-")
    assert proposal["scope"] == "segment"
    assert (
        choice["catalogue_question"]
        == snapshot.model_dump(mode="json")["catalogue_question"]
    )
    assert choice["catalogue_question"]["origin"] == "reviewed-catalogue"
    assert choice["catalogue_question"]["revision"] == "3"
    assert choice["catalogue_question"]["scope"] == "segment"
    assert snapshot.catalogue_question.cq_id == "CQ1"
    assert snapshot.catalogue_question.query == "ASK { ?s ?p ?o }"
    assert snapshot.model_dump(mode="json")["catalogue_question"]["expected"] == {
        "reviewed_revision": "review:3",
        "ask": False,
        "rows": None,
    }
    assert (
        snapshot.catalogue_source.model_dump(mode="json")
        == menu["modules"][0]["source"]
    )
    assert snapshot.source_sha256 == json_sha256(
        snapshot.collection.model_dump(mode="json")
    )
    assert (
        catalogue_snapshot(
            replace(catalogue, closure_sha256="e" * 64),
            _source().model_copy(update={"closure_sha256": "e" * 64}),
        )
        .collection.questions[0]
        .id
        == proposal["id"]
    )


def test_catalogue_rejects_duplicate_missing_and_wrong_module_questions() -> None:
    with pytest.raises(IntegrityViolation) as rejection:
        catalogue_menu(_catalogue(_question(), _question()))
    assert rejection.value.code == "integrity_violation"
    with pytest.raises(IntegrityViolation) as rejection:
        catalogue_menu(replace(_catalogue(), modules=(_catalogue().modules[0],) * 2))
    assert rejection.value.code == "integrity_violation"
    with pytest.raises(IntegrityViolation) as rejection:
        catalogue_snapshot(
            _catalogue(replace(_question(), module_id="other")), _source()
        )
    assert rejection.value.code == "integrity_violation"
    with pytest.raises(ResourceNotFound):
        catalogue_snapshot(_catalogue(_question()), _source("CQ2"))
    with pytest.raises(InvalidRequest) as rejection:
        catalogue_snapshot(
            replace(_catalogue(_question()), closure_sha256="e" * 64), _source()
        )
    assert rejection.value.code == "cq.catalogue.closure_mismatch"
    with pytest.raises(ResourceNotFound):
        catalogue_snapshot(replace(_catalogue(), modules=()), _source())


@pytest.mark.asyncio
async def test_two_catalogue_questions_share_one_pinned_module_read_and_merge() -> None:
    catalogue = _catalogue(_question(), _question("CQ2"))
    reads = []

    async def reader(closure: str | None, modules: tuple[str, ...] | None):
        reads.append((closure, modules))
        return catalogue

    class Repository:
        async def get(self, _thread_id, _scope):
            return thread_record(
                thread_id=_thread_id,
                project_id=_scope.project_id,
                owner_id=_scope.owner_id,
            )

    menu_questions = catalogue_menu(catalogue)["modules"][0]["questions"]
    request = CQDecisionRequest(
        operation_id="merge-catalogue",
        source_selections=tuple(
            CQSourceSelection(
                source=choice["source"],
                source_question_ids=(choice["proposal"]["id"],),
            )
            for choice in menu_questions
        ),
        action="merge",
        results=(
            {
                "id": "merged",
                "question": "Which people petitioned?",
                "rationale": "Combine the two catalogue inputs.",
                "scope": "segment",
            },
        ),
        reason="Use one local question for review.",
    )
    sources = await resolve_cq_sources(
        SimpleNamespace(repository=Repository()),
        "thread",
        ThreadScope(project_id="rg", owner_id="owner"),
        "proposal",
        request.source_selections,
        None,
        reader,
    )
    result, links = transform_questions(
        [source.collection for source in sources], request
    )
    assert reads == [(_CLOSURE, (_MODULE,))]
    assert [question.id for question in result.questions] == ["merged"]
    assert [link.source_selection_index for link in links] == [0, 1]


@pytest.mark.asyncio
async def test_catalogue_source_and_lineage_read_exact_module_and_reject_changed_row() -> (
    None
):
    catalogue = _catalogue(_question())
    calls: list[tuple[str | None, tuple[str, ...] | None]] = []

    async def reader(closure: str | None, modules: tuple[str, ...] | None):
        calls.append((closure, modules))
        return catalogue

    class Repository:
        async def get(self, _thread_id, _scope):
            return thread_record(
                thread_id=_thread_id,
                project_id=_scope.project_id,
                owner_id=_scope.owner_id,
            )

    service = SimpleNamespace(repository=Repository())
    scope = ThreadScope(project_id="rg", owner_id="owner")
    source = _source()
    choice = catalogue_menu(catalogue)["modules"][0]["questions"][0]
    request = CQDecisionRequest(
        operation_id="catalogue-keep",
        source_selections=(
            CQSourceSelection(
                source=source,
                source_question_ids=(choice["proposal"]["id"],),
            ),
        ),
        action="keep",
        results=(choice["proposal"],),
        reason="Retain the wording.",
    )
    snapshots = await resolve_cq_sources(
        service,
        "thread",
        scope,
        "proposal",
        request.source_selections,
        None,
        reader,
    )
    result, _ = transform_questions([snapshots[0].collection], request)
    item = {
        "thread_id": "thread",
        "item_id": "decision",
        "type": "cq_decision",
        "sequence": 2,
        "body": {
            "request": request.model_dump(mode="json"),
            "sources": [source.model_dump(mode="json") for source in snapshots],
            "result": result.model_dump(mode="json"),
            "result_sha256": json_sha256(result.model_dump(mode="json")),
            "links": [],
            "actor_id": scope.owner_id,
        },
    }
    item = stored_item(
        ThreadRepository.item_document(
            "thread",
            "decision",
            2,
            "cq_decision",
            item["body"],
            datetime(2026, 9, 29, tzinfo=UTC),
        )
    )
    assert (
        await require_cq_decision_lineage(
            service,
            "thread",
            scope,
            "proposal",
            item,
            None,
            reader,
        )
        == ()
    )
    assert calls == [(_CLOSURE, (_MODULE,)), (_CLOSURE, (_MODULE,))]

    catalogue = _catalogue(replace(_question(), query="ASK { ?x ?y ?z }"))
    with pytest.raises(IntegrityViolation) as rejection:
        await require_cq_decision_lineage(
            service,
            "thread",
            scope,
            "proposal",
            item,
            None,
            reader,
        )
    assert rejection.value.code == "integrity_violation"
    catalogue = _catalogue(_question())
    changed_source = catalogue.modules[0].source.model_copy(
        update={"commit_sha": "f" * 40},
    )
    catalogue = replace(
        catalogue,
        modules=(
            replace(
                catalogue.modules[0],
                source=changed_source,
            ),
        ),
    )
    with pytest.raises(IntegrityViolation) as rejection:
        await require_cq_decision_lineage(
            service,
            "thread",
            scope,
            "proposal",
            item,
            None,
            reader,
        )
    assert rejection.value.code == "integrity_violation"
    calls_before = list(calls)
    body_before = json_sha256(item.body.model_dump(mode="json"))
    with pytest.raises(RuntimeError):
        await require_cq_decision_lineage(
            service,
            "thread",
            scope,
            "proposal",
            item,
            None,
        )
    assert calls == calls_before
    assert json_sha256(item.body.model_dump(mode="json")) == body_before


@pytest.mark.integration
@pytest.mark.asyncio
async def test_pinned_catalogue_decision_persists_one_row_and_rechecks_on_reuse(
    model_http,
) -> None:
    client, service, database, _state = model_http
    thread = await start_model_thread(client, "catalogue-owner")
    catalogue = _catalogue(_question())

    async def reader(closure: str | None, modules: tuple[str, ...] | None):
        assert (closure, modules) == (_CLOSURE, (_MODULE,))
        return catalogue

    choice = catalogue_menu(catalogue)["modules"][0]["questions"][0]
    request = CQDecisionRequest(
        operation_id="pinned-cq",
        source_selections=(
            CQSourceSelection(
                source=choice["source"],
                source_question_ids=(choice["proposal"]["id"],),
            ),
        ),
        action="keep",
        results=(choice["proposal"],),
        reason="Keep this catalogue question as a local proposal.",
    )
    scope = ThreadScope(project_id="rg", owner_id="alice")
    saved = await save_cq_decision(
        service,
        "catalogue-owner",
        scope,
        expected_revision=thread["revision"],
        request=request,
        catalogue_reader=reader,
    )
    snapshot = saved.body.sources[0]
    assert (
        snapshot.model_dump(mode="json")["catalogue_question"]["expected"]["ask"]
        is False
    )
    assert snapshot.catalogue_source.model_dump(mode="json")["commit_sha"] == "b" * 40
    assert len(snapshot.collection.questions) == 1
    assert (
        await database.thread_items.count_documents(
            {
                "thread_id": "catalogue-owner",
                "type": "cq_decision",
            }
        )
        == 1
    )
    loaded = await load_cq_decision_item(
        service,
        "catalogue-owner",
        scope,
        "pinned-cq",
        branch="proposal",
        catalogue_reader=reader,
    )
    assert loaded.evidence_documents == ()
    assert [
        question.model_dump(mode="json")
        for question in loaded.item.body.result.questions
    ] == [choice["proposal"]]

    catalogue = _catalogue(replace(_question(), query="ASK { ?x ?y ?z }"))
    with pytest.raises(IntegrityViolation) as rejection:
        await load_cq_decision_item(
            service,
            "catalogue-owner",
            scope,
            "pinned-cq",
            branch="proposal",
            catalogue_reader=reader,
        )
    assert rejection.value.code == "integrity_violation"
