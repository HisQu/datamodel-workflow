"""Exact CQ decisions through the scoped thread API and Mongo audit store."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
import yaml

from src.datamodel_workflow.content_hash import json_sha256
from src.datamodel_workflow.threads.cq import CQDecisionRequest, save_cq_decision
from src.datamodel_workflow.threads.cq.contracts import (
    CQSourceSelection, DecisionCQSource, DraftCQSource,
)
from src.datamodel_workflow.threads.cq.sources import (
    require_cq_decision_lineage, resolve_cq_sources,
)
from src.datamodel_workflow.threads.cq.transform import transform_questions
from src.datamodel_workflow.corpus.models import CorpusReadAccessDenied
from src.datamodel_workflow.threads.models import ThreadScope
from src.datamodel_workflow.threads.repository import ThreadConflict
from tests.support.modelling import cq_first_recipe, search_output, cq_question as question
from tests.support.modelling_actions import saved_search_model_draft

pytest_plugins = ("tests.support.mongo", "tests.support.modelling_routes")


@pytest.mark.asyncio
async def test_search_backed_cq_draft_requires_current_discovered_source() -> None:
    prepared, output, discovered = await search_output()
    proposal = output.stages[0].proposal
    assert proposal is not None
    written = []

    class Items:
        async def find_one(self, query):
            if query.get("type") == "draft":
                return {"item_id": "draft", "body": {
                    "attempt_id": "attempt", "content": output.model_dump(mode="json"),
                }}
            if query.get("type") == "attempt":
                return {"item_id": "attempt", "body": {
                    "prepared": prepared.model_dump(mode="json"),
                }}
            return None

    class Repository:
        items = Items()

        async def recover_item(self, _thread_id, _scope):
            return None

        async def get(self, _thread_id, _scope):
            return {"task": "datamodel", "branch": "proposal", "revision": 3}

        async def _record(self, *_args, **kwargs):
            written.append(kwargs["body"])
            return {"type": "cq_decision", "body": kwargs["body"]}

    service = SimpleNamespace(repository=Repository())
    scope = ThreadScope(project_id="rg", owner_id="owner")
    allowed = False

    async def check(_service, _scope, references):
        assert references == (*(
            source.document for source in prepared.inputs.sources
        ), discovered.document)
        if not allowed:
            raise CorpusReadAccessDenied("discovered source excluded")

    decision = CQDecisionRequest(
        operation_id="keep-search", source={"kind": "draft", "item_id": "draft",
                                            "revision": 1, "stage_id": output.stages[0].stage_id},
        action="keep", source_question_ids=("q1",), results=(proposal.questions[0],),
        reason="Retain the reviewed question.",
    )
    with pytest.raises(CorpusReadAccessDenied):
        await save_cq_decision(
            service, "model", scope, expected_revision=3,
            request=decision, check_frozen_sources=check,
        )
    assert written == []
    allowed = True
    saved = await save_cq_decision(
        service, "model", scope, expected_revision=3,
        request=decision, check_frozen_sources=check,
    )
    assert saved["body"]["sources"][0]["source_sha256"]
    assert len(written) == 1


@pytest.mark.integration
@pytest.mark.asyncio
async def test_search_decision_lineage_rechecks_source_before_reuse(model_http) -> None:
    client, service, database, state = model_http
    thread_id = "cq-search-lineage"
    current, source, discovered = await saved_search_model_draft(
        client, service, database, state, thread_id,
    )
    first = await client.post(f"/api/threads/{thread_id}/cq-decisions", json={
        "operation_id": "search-first", "expected_revision": current["revision"],
        "source": source, "action": "reword", "source_question_ids": ["q1"],
        "results": [question("q1", "Which people petitioned?")],
        "reason": "Clarify who petitioned.",
    })
    assert first.status_code == 200, first.text
    state["excluded_sources"] = {discovered.document}
    denied = await client.post(f"/api/threads/{thread_id}/cq-decisions", json={
        "operation_id": "search-second", "expected_revision": first.json()["revision"],
        "source": {"kind": "decision", "item_id": "search-first"},
        "action": "keep", "source_question_ids": ["q1"],
        "results": [question("q1", "Which people petitioned?")],
        "reason": "Retain the question.",
    })
    assert denied.status_code == 403
    assert await database.thread_items.count_documents({
        "thread_id": thread_id, "type": "cq_decision",
    }) == 1
    state["excluded_sources"] = set()
    second = await client.post(f"/api/threads/{thread_id}/cq-decisions", json={
        "operation_id": "search-second", "expected_revision": first.json()["revision"],
        "source": {"kind": "decision", "item_id": "search-first"},
        "action": "keep", "source_question_ids": ["q1"],
        "results": [question("q1", "Which people petitioned?")],
        "reason": "Retain the question.",
    })
    assert second.status_code == 200, second.text
    recipe = cq_first_recipe()
    recipe["stages"] = recipe["stages"][1:]
    recipe["stages"][0]["inputs"]["cqs"] = "prepared.cqs"
    state["prompt_yaml"] = yaml.safe_dump(recipe, sort_keys=False)
    next_turn = {
        "expected_revision": second.json()["revision"],
        "selection": {"provider": "test", "model": "test"},
        "document_ids": ["s1", "s2"], "intent_item_id": f"{thread_id}:initial",
        "prior_draft_item_id": source["item_id"],
        "cq_decision_item_id": "search-second",
    }
    preparations = len(state["preparations"])
    state["excluded_sources"] = {discovered.document}
    blocked = await client.post(f"/api/threads/{thread_id}/model-preview", json=next_turn)
    assert blocked.status_code == 403
    assert len(state["preparations"]) == preparations
    state["excluded_sources"] = set()
    preview = await client.post(f"/api/threads/{thread_id}/model-preview", json=next_turn)
    assert preview.status_code == 200, preview.text
    state["excluded_sources"] = {discovered.document}
    refused_queue = await client.post(f"/api/threads/{thread_id}/model", json={
        **next_turn, "expected_prepared_sha256": preview.json()["prepared_input_sha256"],
    })
    assert refused_queue.status_code == 403
    state["excluded_sources"] = set()
    queued = await client.post(f"/api/threads/{thread_id}/model", json={
        **next_turn, "expected_prepared_sha256": preview.json()["prepared_input_sha256"],
    })
    assert queued.status_code == 202, queued.text
    frozen = (await database.threads.find_one({"_id": thread_id}))["work"]["prepared"]
    assert discovered.document.model_dump(mode="json") in frozen["inputs"]["selected_cqs"][
        "evidence_documents"
    ]
    assert len(state["calls"]) == 1


async def _shared_lineage():
    prepared, output, discovered = await search_output()
    thread_id = "lineage"
    records = {
        ("draft", "draft"): {
            "thread_id": thread_id, "item_id": "draft", "type": "draft",
            "body": {"revision": 1, "attempt_id": "attempt",
                     "content": output.model_dump(mode="json")},
        },
        ("attempt", "attempt"): {
            "thread_id": thread_id, "item_id": "attempt", "type": "attempt",
            "body": {"prepared": prepared.model_dump(mode="json")},
        },
    }
    checked = []
    access = {"allowed": True}

    class Items:
        async def find_one(self, query):
            if query.get("thread_id") != thread_id:
                return None
            item = records.get((query.get("type"), query.get("item_id")))
            if item and "body.revision" in query and item["body"]["revision"] != query[
                "body.revision"
            ]:
                return None
            return item

    class Repository:
        items = Items()

        async def get(self, _thread_id, _scope):
            return {"task": "datamodel", "branch": "proposal"}

        async def recover_item(self, _thread_id, _scope):
            return None

    service = SimpleNamespace(repository=Repository())
    scope = ThreadScope(project_id="rg", owner_id="owner")

    async def check(_service, _scope, references):
        checked.append(references)
        if not access["allowed"]:
            raise CorpusReadAccessDenied("source excluded")

    draft = CQSourceSelection(
        source=DraftCQSource(kind="draft", item_id="draft", revision=1,
                             stage_id=output.stages[0].stage_id),
        source_question_ids=("q1",),
    )
    (leaf,) = await resolve_cq_sources(
        service, thread_id, scope, "proposal", (draft,), check,
    )
    def decision(identifier, sequence, sources):
        action = "merge" if len(sources) > 1 else "keep"
        request = CQDecisionRequest.model_validate({
            "operation_id": identifier,
            "source_selections": [{
                "source": {key: value for key, value in source.items()
                           if key in {"kind", "item_id", "revision", "stage_id"}},
                "source_question_ids": ["q1"],
            } for source in sources],
            "action": action,
            "results": ([question("merged", "Which people are in both sources?")]
                        if action == "merge" else [sources[0]["collection"]["questions"][0]]),
            "reason": "Review source lineage.",
        })
        result, _ = transform_questions(
            [source["collection"] for source in sources], request,
        )
        item = {
            "thread_id": thread_id, "item_id": identifier, "type": "cq_decision",
            "sequence": sequence,
            "body": {"request": request.model_dump(mode="json"),
                     "sources": sources, "result": result,
                     "result_sha256": json_sha256(result)},
        }
        records[("cq_decision", identifier)] = item
        return item

    def edge(identifier):
        parent = records[("cq_decision", identifier)]
        collection = parent["body"]["result"]
        result_sha = parent["body"]["result_sha256"]
        return {"kind": "decision", "item_id": identifier,
                "collection": collection, "source_sha256": result_sha,
                "source_decision_sha256": result_sha}

    decision("a", 10, [leaf])
    decision("b", 20, [edge("a")])
    decision("c", 21, [edge("a")])
    root = decision("root", 30, [edge("b"), edge("c")])
    checked.clear()
    return service, thread_id, scope, records, root, discovered, checked, access, check


@pytest.mark.asyncio
async def test_shared_ancestor_is_checked_once_for_ordered_sources() -> None:
    service, thread_id, scope, _, root, discovered, checked, access, check = (
        await _shared_lineage()
    )
    references = await require_cq_decision_lineage(
        service, thread_id, scope, "proposal", root, check,
    )
    assert len(references) == len(set(references)) == 3
    assert discovered.document in references
    assert checked == [references]
    checked.clear()
    selections = tuple(CQSourceSelection(
        source=DecisionCQSource(kind="decision", item_id=identifier),
        source_question_ids=("q1",),
    ) for identifier in ("b", "c"))
    snapshots = await resolve_cq_sources(
        service, thread_id, scope, "proposal", selections, check,
    )
    assert [source["item_id"] for source in snapshots] == ["b", "c"]
    assert len(checked) == 1
    access["allowed"] = False
    with pytest.raises(CorpusReadAccessDenied):
        await require_cq_decision_lineage(
            service, thread_id, scope, "proposal", root, check,
        )


@pytest.mark.asyncio
async def test_legacy_singular_request_and_source_remain_readable() -> None:
    service, thread_id, scope, records, root, discovered, checked, _, check = (
        await _shared_lineage()
    )
    old = records[("cq_decision", "a")]["body"]
    selection = old["request"].pop("source_selections")[0]
    old["request"]["source"] = selection["source"]
    old["request"]["source_question_ids"] = selection["source_question_ids"]
    old["source"] = old.pop("sources")[0]
    checked.clear()
    references = await require_cq_decision_lineage(
        service, thread_id, scope, "proposal", root, check,
    )
    assert discovered.document in references
    assert checked == [references]


@pytest.mark.asyncio
async def test_saved_lineage_rejects_foreign_stale_corrupt_and_cyclic_edges() -> None:
    service, thread_id, scope, records, root, _, _, _, check = await _shared_lineage()
    with pytest.raises(ThreadConflict):
        await require_cq_decision_lineage(
            service, thread_id, scope, "other", root, check,
        )
    foreign = {**root, "thread_id": "other"}
    with pytest.raises(ValueError, match="outside the selected thread"):
        await require_cq_decision_lineage(
            service, thread_id, scope, "proposal", foreign, check,
        )
    original = root["body"]["sources"][0]
    root["body"]["sources"][0] = {**original, "source_sha256": "0" * 64}
    with pytest.raises(ValueError, match="differs from its lineage"):
        await require_cq_decision_lineage(
            service, thread_id, scope, "proposal", root, check,
        )
    root["body"]["sources"][0] = original
    records[("cq_decision", "foreign")] = {
        **records[("cq_decision", "b")], "thread_id": "other", "item_id": "foreign",
    }
    selected_source = root["body"]["request"]["source_selections"][0]["source"]
    root["body"]["sources"][0] = {**original, "item_id": "foreign"}
    with pytest.raises(ValueError, match="recorded request"):
        await require_cq_decision_lineage(
            service, thread_id, scope, "proposal", root, check,
        )
    selected_source["item_id"] = "foreign"
    with pytest.raises(ValueError, match="outside the selected thread"):
        await require_cq_decision_lineage(
            service, thread_id, scope, "proposal", root, check,
        )
    root["body"]["sources"][0] = original
    selected_source["item_id"] = "b"
    records[("cq_decision", "b")]["sequence"] = root["sequence"]
    with pytest.raises(ValueError, match="predate"):
        await require_cq_decision_lineage(
            service, thread_id, scope, "proposal", root, check,
        )
    records[("cq_decision", "b")]["sequence"] = 20
    root["body"]["sources"][0] = {**original, "item_id": "root"}
    selected_source["item_id"] = "root"
    with pytest.raises(ValueError, match="predate|cycle"):
        await require_cq_decision_lineage(
            service, thread_id, scope, "proposal", root, check,
        )
