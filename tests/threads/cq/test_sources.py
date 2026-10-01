"""Exact CQ decisions through the scoped thread API and Mongo audit store."""

from __future__ import annotations

from datamodel_workflow.core.errors import IntegrityViolation

import json
from copy import deepcopy
from datamodel_workflow.threads.context_models import CQQuestionCollection
from types import SimpleNamespace
from datetime import UTC, datetime

from tests.support.threads import decode_fixture_item, stored_preparation, thread_record

import pytest
import yaml

from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.threads.cq import CQDecisionRequest, save_cq_decision
from datamodel_workflow.threads.cq.contracts import (
    CQSourceSelection,
    DecisionCQSource,
    DraftCQSource,
)
from datamodel_workflow.threads.cq.sources import (
    require_cq_decision_lineage,
    resolve_cq_sources,
)
from datamodel_workflow.threads.cq.transform import transform_questions
from datamodel_workflow.corpus.models import CorpusReadAccessDenied
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.threads.repository import ThreadConflict, ThreadRepository
from datamodel_workflow.threads.records import stored_item
from datamodel_workflow.threads.prepared import make_attempt
from tests.support.modelling import (
    cq_first_recipe,
    search_output,
    cq_question as question,
)
from tests.support.modelling_actions import saved_search_model_draft

pytest_plugins = ("tests.support.mongo", "tests.support.modelling_routes")


def _item_document(raw):
    return ThreadRepository.item_document(
        raw["thread_id"],
        raw["item_id"],
        raw.get("sequence", 1),
        raw["type"],
        raw["body"],
        datetime(2026, 9, 29, tzinfo=UTC),
    )


def _item(raw):
    return stored_item(_item_document(raw))


def _attempt_body(prepared):
    attempt = make_attempt(prepared, ("initial",)).model_copy(
        update={"attempt_id": "attempt"}
    )
    return {
        **attempt.model_dump(mode="json"),
        "kind": "datamodel",
        "input_sha256": prepared.input_sha256,
        "prompt_sha256": prepared.prompt_sha256,
        "prepared": stored_preparation(prepared).model_dump(mode="json"),
    }


@pytest.mark.asyncio
async def test_search_backed_cq_draft_requires_current_discovered_source() -> None:
    prepared, output, discovered = await search_output()
    proposal = output.stages[0].proposal
    assert proposal is not None
    written = []

    records = {
        "draft": {
            "thread_id": "model",
            "item_id": "draft",
            "type": "draft",
            "body": {
                "revision": 1,
                "attempt_id": "attempt",
                "content": output.model_dump(mode="json"),
            },
        },
        "attempt": {
            "thread_id": "model",
            "item_id": "attempt",
            "type": "attempt",
            "body": _attempt_body(prepared),
        },
    }

    class Items:
        async def find_one(self, query):
            raw = (
                records.get(query.get("item_id"))
                if query.get("thread_id") == "model"
                else None
            )
            return _item_document(raw) if raw is not None else None

    class Repository:
        items = Items()
        item_for = ThreadRepository.item_for
        decode_item = staticmethod(decode_fixture_item)

        async def prepared_for(self, thread, attempt_id=None):
            assert attempt_id == "attempt"
            return prepared

        async def recover_item(self, _thread_id, _scope):
            return None

        async def get(self, _thread_id, _scope):
            return thread_record(
                thread_id=_thread_id,
                project_id=_scope.project_id,
                owner_id=_scope.owner_id,
                revision=3,
            )

        async def record_item(self, *_args, item, **kwargs):
            written.append(item.body)
            return _item(
                {
                    "thread_id": "model",
                    "item_id": item.item_id,
                    "type": "cq_decision",
                    "sequence": 3,
                    "body": item.body,
                }
            )

    service = SimpleNamespace(repository=Repository())
    scope = ThreadScope(project_id="rg", owner_id="owner")
    allowed = False

    async def check(_service, _scope, references):
        assert references == (
            *(source.document for source in prepared.inputs.evidence.sources),
            discovered.document,
        )
        if not allowed:
            raise CorpusReadAccessDenied("discovered source excluded")

    decision = CQDecisionRequest(
        operation_id="keep-search",
        source_selections=(
            {
                "source": {
                    "kind": "draft",
                    "item_id": "draft",
                    "revision": 1,
                    "stage_id": output.stages[0].stage_id,
                },
                "source_question_ids": ("q1",),
            },
        ),
        action="keep",
        results=(proposal.questions[0],),
        reason="Retain the reviewed question.",
    )
    with pytest.raises(CorpusReadAccessDenied):
        await save_cq_decision(
            service,
            "model",
            scope,
            expected_revision=3,
            request=decision,
            check_frozen_sources=check,
        )
    assert written == []
    allowed = True
    saved = await save_cq_decision(
        service,
        "model",
        scope,
        expected_revision=3,
        request=decision,
        check_frozen_sources=check,
    )
    assert saved.body.sources[0].source_sha256
    assert len(written) == 1


@pytest.mark.integration
@pytest.mark.asyncio
async def test_search_decision_lineage_rechecks_source_before_reuse(model_http) -> None:
    client, service, database, state = model_http
    thread_id = "cq-search-lineage"
    current, source, discovered = await saved_search_model_draft(
        client,
        service,
        database,
        state,
        thread_id,
    )
    first = await client.post(
        f"/api/threads/{thread_id}/cq-decisions",
        json={
            "operation_id": "search-first",
            "expected_revision": current["revision"],
            "source_selections": [{"source": source, "source_question_ids": ["q1"]}],
            "action": "reword",
            "results": [question("q1", "Which people petitioned?")],
            "reason": "Clarify who petitioned.",
        },
    )
    assert first.status_code == 200, first.text
    state["excluded_sources"] = {discovered.document}
    denied = await client.post(
        f"/api/threads/{thread_id}/cq-decisions",
        json={
            "operation_id": "search-second",
            "expected_revision": first.json()["revision"],
            "source_selections": [
                {
                    "source": {"kind": "decision", "item_id": "search-first"},
                    "source_question_ids": ["q1"],
                }
            ],
            "action": "keep",
            "results": [question("q1", "Which people petitioned?")],
            "reason": "Retain the question.",
        },
    )
    assert denied.status_code == 403
    assert (
        await database.thread_items.count_documents(
            {
                "thread_id": thread_id,
                "type": "cq_decision",
            }
        )
        == 1
    )
    state["excluded_sources"] = set()
    second = await client.post(
        f"/api/threads/{thread_id}/cq-decisions",
        json={
            "operation_id": "search-second",
            "expected_revision": first.json()["revision"],
            "source_selections": [
                {
                    "source": {"kind": "decision", "item_id": "search-first"},
                    "source_question_ids": ["q1"],
                }
            ],
            "action": "keep",
            "results": [question("q1", "Which people petitioned?")],
            "reason": "Retain the question.",
        },
    )
    assert second.status_code == 200, second.text
    recipe = cq_first_recipe()
    recipe["stages"] = recipe["stages"][1:]
    recipe["stages"][0]["inputs"]["cqs"] = "prepared.cqs"
    state["prompt_yaml"] = yaml.safe_dump(recipe, sort_keys=False)
    next_turn = {
        "expected_revision": second.json()["revision"],
        "selection": {"provider": "test", "model": "test"},
        "document_ids": ["s1", "s2"],
        "intent_item_id": f"{thread_id}:initial",
        "prior_draft_item_id": source["item_id"],
        "cq_decision_item_id": "search-second",
    }
    preparations = len(state["preparations"])
    state["excluded_sources"] = {discovered.document}
    blocked = await client.post(
        f"/api/threads/{thread_id}/model-preview", json=next_turn
    )
    assert blocked.status_code == 403
    assert len(state["preparations"]) == preparations
    state["excluded_sources"] = set()
    preview = await client.post(
        f"/api/threads/{thread_id}/model-preview", json=next_turn
    )
    assert preview.status_code == 200, preview.text
    state["excluded_sources"] = {discovered.document}
    refused_queue = await client.post(
        f"/api/threads/{thread_id}/model",
        json={
            **next_turn,
            "expected_prepared_sha256": preview.json()["prepared_input_sha256"],
        },
    )
    assert refused_queue.status_code == 403
    state["excluded_sources"] = set()
    queued = await client.post(
        f"/api/threads/{thread_id}/model",
        json={
            **next_turn,
            "expected_prepared_sha256": preview.json()["prepared_input_sha256"],
        },
    )
    assert queued.status_code == 202, queued.text
    frozen = (
        await service.repository.prepared_for(
            await service.repository.get(
                thread_id, ThreadScope(project_id="rg", owner_id="alice")
            )
        )
    ).model_dump(mode="json")
    assert (
        discovered.document.model_dump(mode="json")
        in frozen["inputs"]["reuse"]["selected_cqs"]["evidence_documents"]
    )
    assert len(state["calls"]) == 1


async def _shared_lineage():
    prepared, output, discovered = await search_output()
    thread_id = "lineage"
    records = {
        ("draft", "draft"): {
            "thread_id": thread_id,
            "item_id": "draft",
            "type": "draft",
            "body": {
                "revision": 1,
                "attempt_id": "attempt",
                "content": output.model_dump(mode="json"),
            },
        },
        ("attempt", "attempt"): {
            "thread_id": thread_id,
            "item_id": "attempt",
            "type": "attempt",
            "body": _attempt_body(prepared),
        },
    }
    checked = []
    access = {"allowed": True}

    class Items:
        async def find_one(self, query):
            if query.get("thread_id") != thread_id:
                return None
            raw = next(
                (
                    item
                    for (_kind, identifier), item in records.items()
                    if identifier == query.get("item_id")
                ),
                None,
            )
            return _item_document(raw) if raw is not None else None

    class Repository:
        items = Items()
        item_for = ThreadRepository.item_for
        decode_item = staticmethod(decode_fixture_item)

        async def prepared_for(self, thread, attempt_id=None):
            assert attempt_id == "attempt"
            return prepared

        async def get(self, _thread_id, _scope):
            return thread_record(
                thread_id=_thread_id,
                project_id=_scope.project_id,
                owner_id=_scope.owner_id,
            )

        async def recover_item(self, _thread_id, _scope):
            return None

    service = SimpleNamespace(repository=Repository())
    scope = ThreadScope(project_id="rg", owner_id="owner")

    async def check(_service, _scope, references):
        checked.append(references)
        if not access["allowed"]:
            raise CorpusReadAccessDenied("source excluded")

    draft = CQSourceSelection(
        source=DraftCQSource(
            kind="draft",
            item_id="draft",
            revision=1,
            stage_id=output.stages[0].stage_id,
        ),
        source_question_ids=("q1",),
    )
    (leaf,) = await resolve_cq_sources(
        service,
        thread_id,
        scope,
        "proposal",
        (draft,),
        check,
    )

    def decision(identifier, sequence, sources):
        sources = [
            source.model_dump(mode="json") if hasattr(source, "model_dump") else source
            for source in sources
        ]
        action = "merge" if len(sources) > 1 else "keep"
        request = CQDecisionRequest.model_validate(
            {
                "operation_id": identifier,
                "source_selections": [
                    {
                        "source": {
                            key: value
                            for key, value in source.items()
                            if key in {"kind", "item_id", "revision", "stage_id"}
                        },
                        "source_question_ids": ["q1"],
                    }
                    for source in sources
                ],
                "action": action,
                "results": (
                    [question("merged", "Which people are in both sources?")]
                    if action == "merge"
                    else [sources[0]["collection"]["questions"][0]]
                ),
                "reason": "Review source lineage.",
            }
        )
        result, _ = transform_questions(
            [
                CQQuestionCollection.model_validate_json(
                    json.dumps(source["collection"])
                )
                for source in sources
            ],
            request,
        )
        item = {
            "thread_id": thread_id,
            "item_id": identifier,
            "type": "cq_decision",
            "sequence": sequence,
            "body": {
                "request": request.model_dump(mode="json"),
                "sources": sources,
                "result": result.model_dump(mode="json"),
                "result_sha256": json_sha256(result.model_dump(mode="json")),
                "links": [],
                "actor_id": scope.owner_id,
            },
        }
        records[("cq_decision", identifier)] = item
        return item

    def edge(identifier):
        parent = records[("cq_decision", identifier)]
        collection = parent["body"]["result"]
        result_sha = parent["body"]["result_sha256"]
        return {
            "kind": "decision",
            "item_id": identifier,
            "collection": collection,
            "source_sha256": result_sha,
            "source_decision_sha256": result_sha,
        }

    decision("a", 10, [leaf])
    decision("b", 20, [edge("a")])
    decision("c", 21, [edge("a")])
    root = decision("root", 30, [edge("b"), edge("c")])
    checked.clear()
    return (
        service,
        thread_id,
        scope,
        records,
        _item(root),
        discovered,
        checked,
        access,
        check,
    )


@pytest.mark.asyncio
async def test_shared_ancestor_is_checked_once_for_ordered_sources() -> None:
    (
        service,
        thread_id,
        scope,
        _,
        root,
        discovered,
        checked,
        access,
        check,
    ) = await _shared_lineage()
    references = await require_cq_decision_lineage(
        service,
        thread_id,
        scope,
        "proposal",
        root,
        check,
    )
    assert len(references) == len(set(references)) == 3
    assert discovered.document in references
    assert checked == [references]
    checked.clear()
    selections = tuple(
        CQSourceSelection(
            source=DecisionCQSource(kind="decision", item_id=identifier),
            source_question_ids=("q1",),
        )
        for identifier in ("b", "c")
    )
    snapshots = await resolve_cq_sources(
        service,
        thread_id,
        scope,
        "proposal",
        selections,
        check,
    )
    assert [source.item_id for source in snapshots] == ["b", "c"]
    assert len(checked) == 1
    access["allowed"] = False
    with pytest.raises(CorpusReadAccessDenied):
        await require_cq_decision_lineage(
            service,
            thread_id,
            scope,
            "proposal",
            root,
            check,
        )


@pytest.mark.asyncio
async def test_malformed_singular_saved_decision_is_rejected_at_storage_boundary() -> (
    None
):
    (
        service,
        thread_id,
        scope,
        records,
        root,
        _discovered,
        checked,
        _,
        check,
    ) = await _shared_lineage()
    old = records[("cq_decision", "a")]["body"]
    selection = old["request"].pop("source_selections")[0]
    old["request"]["source"] = selection["source"]
    old["request"]["source_question_ids"] = selection["source_question_ids"]
    old["source"] = old.pop("sources")[0]
    checked.clear()
    with pytest.raises(IntegrityViolation) as rejection:
        await require_cq_decision_lineage(
            service,
            thread_id,
            scope,
            "proposal",
            root,
            check,
        )
    assert rejection.value.code == "integrity_violation"
    assert checked == []


@pytest.mark.asyncio
async def test_saved_lineage_rejects_foreign_stale_corrupt_and_cyclic_edges() -> None:
    service, thread_id, scope, records, root, _, _, _, check = await _shared_lineage()
    with pytest.raises(ThreadConflict):
        await require_cq_decision_lineage(
            service,
            thread_id,
            scope,
            "other",
            root,
            check,
        )
    foreign = root.model_copy(update={"thread_id": "other"})
    with pytest.raises(IntegrityViolation) as rejection:
        await require_cq_decision_lineage(
            service,
            thread_id,
            scope,
            "proposal",
            foreign,
            check,
        )
    assert rejection.value.code == "integrity_violation"
    original_body = root.body.model_dump(mode="json")

    def modified(source_id=None, *, corrupt=False, change_request=False):
        body = deepcopy(original_body)
        if source_id is not None:
            body["sources"][0]["item_id"] = source_id
        if corrupt:
            body["sources"][0]["source_sha256"] = "0" * 64
        if change_request:
            body["request"]["source_selections"][0]["source"]["item_id"] = source_id
        return _item(
            {
                "thread_id": thread_id,
                "item_id": root.item_id,
                "type": "cq_decision",
                "sequence": root.sequence,
                "body": body,
            }
        )

    with pytest.raises(IntegrityViolation) as rejection:
        await require_cq_decision_lineage(
            service, thread_id, scope, "proposal", modified(corrupt=True), check
        )
    assert rejection.value.code == "integrity_violation"
    records[("cq_decision", "foreign")] = {
        **records[("cq_decision", "b")],
        "thread_id": "other",
        "item_id": "foreign",
    }
    for change_request in (False, True):
        with pytest.raises(IntegrityViolation) as rejection:
            await require_cq_decision_lineage(
                service,
                thread_id,
                scope,
                "proposal",
                modified("foreign", change_request=change_request),
                check,
            )
        assert rejection.value.code == "integrity_violation"
    records[("cq_decision", "b")]["sequence"] = root.sequence
    with pytest.raises(IntegrityViolation) as rejection:
        await require_cq_decision_lineage(
            service, thread_id, scope, "proposal", root, check
        )
    assert rejection.value.code == "integrity_violation"
    records[("cq_decision", "b")]["sequence"] = 20
    with pytest.raises(IntegrityViolation) as rejection:
        await require_cq_decision_lineage(
            service,
            thread_id,
            scope,
            "proposal",
            modified("root", change_request=True),
            check,
        )
    assert rejection.value.code == "integrity_violation"
