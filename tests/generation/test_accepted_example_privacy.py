"""Shared accepted examples expose reviewed annotations, not producer turns."""

from __future__ import annotations

from datamodel_workflow.runtime.bounded_execution import run_bounded

from datamodel_workflow.generation.examples import ExampleSelectionRequest

import json
from dataclasses import replace
from types import SimpleNamespace

import pytest
from gta.completion import Message, Usage

from datamodel_workflow.core.errors import ResourceNotFound
from datamodel_workflow.generation.context import (
    AnnotationDraft,
    AnnotationEntity,
    GenerationTurn,
    StageResult,
)
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.generation.engine import prepare_annotation
from datamodel_workflow.generation.examples import (
    AcceptedExampleGroup,
    document_vector_id,
    select_examples,
)
from datamodel_workflow.generation.prompts import bundled_annotation_prompt
from datamodel_workflow.generation.request_tools import (
    RequestToolContext,
    execute_request_tool,
)
from datamodel_workflow.threads.acceptance import AcceptanceService
from datamodel_workflow.threads.models import Draft
from datamodel_workflow.core.scopes import ThreadScope
from tests.support.annotation import SOURCE, annotation_inputs
from tests.support.knowledge import request_tool_context
from tests.support.threads import (
    accepted_scope,
    command,
    create_reviewable,
    sample_refs,
)

pytest_plugins = ("tests.support.mongo",)


class OneAcceptedRanker:
    def __init__(self, document_id: str) -> None:
        self.document_id = document_id

    def similar(self, query_id, query_text_sha256, eligible, limit):
        assert self.document_id in eligible and limit == 1
        return SimpleNamespace(
            hits=(
                SimpleNamespace(
                    document_id=self.document_id,
                    score=0.9,
                ),
            ),
            reason=None,
        )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_other_owner_receives_only_reviewed_annotation_projection(
    disposable_mongo,
):
    secret = "PRIVATE_PRODUCER_INTENT_AND_TURN_SENTINEL"
    service = AcceptanceService(disposable_mongo, bounded_executor=run_bounded)
    alice, document, _ = await create_reviewable(service.repository)
    _first, query, _scope, _snapshot = sample_refs()
    report = StageReport(valid=True)
    generated = StageResult(
        status="valid",
        draft=AnnotationDraft(
            header=(
                AnnotationEntity(
                    type="Person",
                    value="one",
                    start=0,
                    end=3,
                ),
            ),
            subentries=(),
        ),
        report=report,
        section_spans=((0, 3),),
        turns=(
            GenerationTurn(
                messages=(Message(role="user", content=secret),),
                raw_response=secret,
                usage=Usage(input_tokens=1, output_tokens=1),
                report=report,
            ),
        ),
    )
    thread = await service.repository.get("t1", alice)
    await service.repository.add_draft(
        "t1",
        alice,
        Draft(
            attempt_id="t1:attempt",
            revision=2,
            content=generated.model_dump(mode="json"),
        ),
        thread.revision,
        item_id="t1:draft:2",
    )
    await service.accept(
        command(
            "t1",
            document,
            operation_id="accept-private",
            draft_revision=2,
            draft_item_id="t1:draft:2",
        )
    )
    raw_slot = await service.slots.find_one(
        {"scope.document.document_id": document.document_id}
    )
    assert secret in json.dumps(raw_slot["current"]["content"])

    bob = ThreadScope(project_id="rg", owner_id="bob")
    with pytest.raises(ResourceNotFound) as denied:
        await service.repository.get("t1", bob)
    assert denied.value.code == "not_found"
    public = await service.accepted_only(accepted_scope(document))
    batch = await service.accepted_many((accepted_scope(document),))
    assert public == batch[0]
    assert set(public["content"]) == {"draft", "report", "section_spans"}
    assert secret not in json.dumps(public, default=str)
    assert public["revision"] == 1
    assert public["provenance"]["draft_item_id"] == "t1:draft:2"

    async def current_sources(references):
        return {document: "one"}

    selected = await select_examples(
        accepted=service,
        ranker=OneAcceptedRanker(document_vector_id(document)),
        current_loader=current_sources,
        request=ExampleSelectionRequest(
            query=query,
            query_text="two",
            branch="main",
            task="annotation",
            snapshot_sha256="b" * 64,
            max_examples=1,
        ),
    )
    assert len(selected.examples) == 1
    example = selected.examples[0]
    assert secret not in json.dumps(example.accepted_output)
    assert example.accepted is not None
    assert example.accepted.operation_id == "accept-private"
    prepared = prepare_annotation(
        annotation_inputs().model_copy(update={"examples": (example,)}),
        prompt_yaml=bundled_annotation_prompt(),
        source=SOURCE,
    )
    assert secret not in prepared.model_dump_json()
    context = request_tool_context()
    tool_context = RequestToolContext(
        project_id="rg",
        branch="main",
        snapshot_sha256="b" * 64,
        index=replace(context.index, closure_sha256="b" * 64),
        enabled_tools=("similar_examples",),
        example_groups=(
            AcceptedExampleGroup(
                task="annotation",
                examples=(example,),
                selection_reason="selected",
            ),
        ),
    )
    tool_reply = execute_request_tool("similar_examples", {}, tool_context)
    assert secret not in json.dumps(tool_reply)
    assert "Person" in json.dumps(tool_reply)
