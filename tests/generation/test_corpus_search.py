"""Search receipts stay exact across a tool round and checkpoint replay."""

from __future__ import annotations

from datamodel_workflow.runtime.bounded_execution import run_bounded

from tests.support.modelling import modelling_evidence

from datamodel_workflow.generation.execution import ProviderExecution
from datamodel_workflow.generation.modelling import CheckpointPersistence

from datamodel_workflow.core.errors import IntegrityViolation

import json
from dataclasses import dataclass, field, replace

import pytest
from pydantic import ValidationError
from gta.completion import (
    CompletionResponse,
    CompletionService,
    Message,
    MockAdapter,
    ToolCall,
)

from datamodel_workflow.corpus.config import CorpusSearchPolicy
from datamodel_workflow.generation.context import CompletionSelection
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.generation.limits import RunLimits
from datamodel_workflow.generation.execution import RunBudget, ToolRuntime, run_stage
from datamodel_workflow.generation.modelling import run_modelling
from datamodel_workflow.generation.modelling_inputs import evidence_sources
from datamodel_workflow.generation.modelling_checkpoint import (
    _stage_reservations,
    make_checkpoint,
)
from datamodel_workflow.generation.modelling_output import (
    discovered_documents,
    restore_durable_stage,
    selected_proposals,
)
from datamodel_workflow.generation.modelling_render import (
    initial_modelling_artifacts,
    _values,
    render_modelling_stage_messages,
)
from datamodel_workflow.generation.pipelines import resolve_installed_pipeline
from datamodel_workflow.generation.prompts import parse_prompt_set
from datamodel_workflow.generation.search import (
    SearchHit,
    SearchReceipt,
    SearchSession,
    parse_corpus_search_transcript,
)
from datamodel_workflow.generation.stages.modelling import (
    AssertionEvidence,
    validate_assertion_evidence,
)
from datamodel_workflow.core.source import SourceDocument
from datamodel_workflow.core.text_references import (
    document_reference,
    segment_reference,
)
from datamodel_workflow.validation.models import RdfTerm

from tests.support.prompts import FINISH_MESSAGES
from tests.support.knowledge import request_tool_context
from tests.support.modelling import modelling_inputs, search_output


def _source(document_id: str, text: str) -> SourceDocument:
    document = document_reference(
        project_id="rg",
        corpus_id="rg",
        document_id=document_id,
        revision="v1",
        text=text,
    )
    return SourceDocument(
        source_id=f"search-{document_id}",
        document=document,
        text=text,
        segments=(
            segment_reference(
                document=document,
                segment_id="body",
                text=text,
                start=0,
                end=len(text),
            ),
        ),
    )


def _receipt(
    policy: CorpusSearchPolicy,
    query: str,
    sources: tuple[SourceDocument, ...],
) -> SearchReceipt:
    return SearchReceipt(
        project_id="rg",
        corpus_id="rg",
        query=query,
        normalized_query=policy.normalized_query(query),
        limit=policy.default_results,
        visibility_version=4,
        candidate_count=len(sources),
        candidate_cap=policy.candidate_cap,
        incomplete=False,
        hits=tuple(
            SearchHit(source=source, score=float(len(sources) - index))
            for index, source in enumerate(sources)
        ),
    )


@dataclass(frozen=True)
class _Call:
    selection: CompletionSelection = field(
        default_factory=lambda: CompletionSelection(provider="test", model="test"),
    )
    messages: tuple[Message, ...] = (Message(role="user", content="Find evidence"),)
    feedback_limit: int = 0
    max_output_tokens: int = 100
    request_token_budget: int = 100_000
    temperature: float | None = None

    @property
    def run_limits(self) -> RunLimits:
        return RunLimits(
            feedback_limit=self.feedback_limit,
            max_output_tokens=self.max_output_tokens,
            request_token_budget=self.request_token_budget,
        )


@pytest.mark.asyncio
async def test_search_then_reference_and_citation_in_one_stage() -> None:
    policy = CorpusSearchPolicy()
    source = _source("retrieved", "Alice petitioned.")
    prepared = request_tool_context()
    context = replace(prepared, enabled_tools=("corpus_search", "source_reference"))
    discovered: list[tuple] = []
    session = SearchSession(
        policy=policy,
        project_id="rg",
        corpus_id="rg",
        prepared_sources=context.sources,
        on_discovered=discovered.append,
    )
    calls = (
        ToolCall(id="find", name="corpus_search", arguments={"query": "Alice"}),
        ToolCall(
            id="read",
            name="source_reference",
            arguments={"reference": source.source_id},
        ),
    )
    responses = (
        CompletionResponse(message=Message(role="assistant", tool_calls=calls)),
        CompletionResponse(message=Message(role="assistant", content="final")),
    )
    searches = 0

    async def search(query: str, limit: int) -> SearchReceipt:
        nonlocal searches
        searches += 1
        assert (query, limit) == ("Alice", policy.default_results)
        return _receipt(policy, query, (source,))

    async def evaluate(raw: str) -> tuple[str, StageReport]:
        claim = AssertionEvidence.model_validate(
            {
                "subject_iri": "https://example.test/p1",
                "predicate_iri": "https://example.test/petitioner",
                "object": RdfTerm("uri", "https://example.test/alice"),
                "source_id": source.source_id,
                "segment_id": "body",
                "start": 0,
                "end": 5,
                "quote": "Alice",
                "basis": "explicit",
            }
        )
        check = validate_assertion_evidence(
            "<https://example.test/p1> <https://example.test/petitioner> "
            "<https://example.test/alice> .",
            (claim,),
            session.sources,
        )
        return raw, StageReport(valid=not check.issues, issues=check.issues)

    result = await run_stage(
        _Call(),
        evaluate=evaluate,
        feedback=lambda _issues: "Fix",
        finish=FINISH_MESSAGES,
        execution=ProviderExecution(CompletionService(MockAdapter(responses))),
        tools=ToolRuntime(context, search_session=session, corpus_search=search),
    )
    assert result.report.valid
    assert searches == 1
    assert discovered == [(source.document,)]
    read_reply = next(
        message
        for message in result.transcript
        if message.role == "tool" and message.tool_call_id == "read"
    )
    assert json.loads(read_reply.content or "")["source_id"] == source.source_id
    restored = SearchSession(
        policy=policy, project_id="rg", corpus_id="rg", prepared_sources=context.sources
    )
    assert parse_corpus_search_transcript(result.transcript, session=restored) == (
        _receipt(policy, "Alice", (source,)),
    )
    assert restored.sources == session.sources


def test_repeat_discovery_does_not_double_charge_and_overflow_is_explicit() -> None:
    policy = CorpusSearchPolicy(
        max_source_characters=8, max_total_discovered_characters=10
    )
    first, second = _source("first", "Alice!!"), _source("second", "Bobby!!")
    session = SearchSession(policy=policy, project_id="rg", corpus_id="rg")
    initial = session.bound(_receipt(policy, "Alice", (first,)))
    session.accept(initial, query="Alice", limit=policy.default_results)
    repeated = session.bound(_receipt(policy, "Alice", (first,)))
    session.accept(repeated, query="Alice", limit=policy.default_results)
    assert repeated.hits[0].source == first
    overflow = session.bound(_receipt(policy, "Bobby", (second,)))
    assert overflow.hits == ()
    assert overflow.incomplete and overflow.omission_reasons == ("total_limit",)
    session.accept(overflow, query="Bobby", limit=policy.default_results)
    assert session.sources == (first,)


def test_prepared_targets_reject_duplicates_but_search_rediscovery_is_evidence_only() -> (
    None
):
    inputs = modelling_inputs()
    primary = inputs.evidence.sources[0]
    with pytest.raises(ValidationError) as failure:
        modelling_inputs(evidence=modelling_evidence(sources=(primary, primary)))
    assert {(error["type"], error["loc"]) for error in failure.value.errors()} == {
        ("value_error", ())
    }
    with pytest.raises(ValidationError) as failure:
        modelling_inputs(evidence=modelling_evidence(reference_materials=(primary,)))
    assert {(error["type"], error["loc"]) for error in failure.value.errors()} == {
        ("value_error", ())
    }
    policy = CorpusSearchPolicy()
    session = SearchSession(
        policy=policy,
        project_id=inputs.scope.project_id,
        corpus_id=primary.document.corpus_id,
        prepared_sources=evidence_sources(inputs),
    )
    receipt = SearchReceipt(
        project_id=inputs.scope.project_id,
        corpus_id=primary.document.corpus_id,
        query="Alice",
        normalized_query="Alice",
        limit=policy.default_results,
        visibility_version=1,
        candidate_count=1,
        candidate_cap=policy.candidate_cap,
        incomplete=False,
        hits=(SearchHit(source=primary, score=1.0),),
    )
    session.accept(receipt, query="Alice", limit=policy.default_results)
    assert session.sources == evidence_sources(inputs)
    assert inputs.evidence.sources[0] == primary and len(inputs.evidence.sources) == 2


def test_multibyte_reply_omits_whole_ranked_source() -> None:
    policy = CorpusSearchPolicy(
        max_source_characters=20_000, max_total_discovered_characters=40_000
    )
    first = _source("emoji1", "😀" * 10_000)
    second = _source("emoji2", "😀" * 10_000)
    session = SearchSession(policy=policy, project_id="rg", corpus_id="rg")
    bounded = session.bound(_receipt(policy, "emoji", (first, second)))
    assert bounded.incomplete and "reply_limit" in bounded.omission_reasons
    assert len(bounded.hits) == 1 and bounded.hits[0].source == first
    assert len(bounded.model_dump_json().encode("utf-8")) < 64_000
    session.accept(bounded, query="emoji", limit=policy.default_results)
    assert session.sources == (first,)


def test_transcript_rejects_changed_query_and_duplicate_json_keys() -> None:
    policy = CorpusSearchPolicy()
    source = _source("retrieved", "Alice petitioned.")
    call = Message(
        role="assistant",
        tool_calls=(
            ToolCall(
                id="find",
                name="corpus_search",
                arguments={"query": "Alice"},
            ),
        ),
    )
    wrong = _receipt(policy, "Bob", (source,))
    session = SearchSession(policy=policy, project_id="rg", corpus_id="rg")
    frozen_state = session.sources
    with pytest.raises(IntegrityViolation) as failure:
        parse_corpus_search_transcript(
            (
                call,
                Message(
                    role="tool", tool_call_id="find", content=wrong.model_dump_json()
                ),
            ),
            session=session,
        )
    assert failure.value.code == ("integrity_violation")
    assert session.sources == frozen_state
    frozen_state = session.sources
    with pytest.raises(ValueError) as failure:
        parse_corpus_search_transcript(
            (
                call,
                Message(
                    role="tool",
                    tool_call_id="find",
                    content='{"query":"A","query":"B"}',
                ),
            ),
            session=session,
        )
    assert type(failure.value) is ValueError
    assert session.sources == frozen_state


@pytest.mark.asyncio
async def test_completed_search_checkpoint_restores_without_searching_again() -> None:
    prepared, output, source = await search_output()
    assert discovered_documents(prepared, output.stages) == (source.document,)
    prompt = parse_prompt_set(prepared.prompt_yaml)
    stage = resolve_installed_pipeline(prompt, "datamodel")[0]
    rendered = render_modelling_stage_messages(
        prompt,
        stage,
        prepared.inputs,
        _values(prepared.inputs),
        artifacts=initial_modelling_artifacts(prepared.inputs),
    )
    saved = output.stages[0]
    result = restore_durable_stage(
        saved,
        max_triples=prepared.inputs.target.base.policy.max_triples,
    )
    calls, tokens = _stage_reservations(
        saved,
        stage,
        prepared.inputs.execution.limits.max_output_tokens,
        search_policy=prepared.inputs.evidence.corpus_search_policy,
    )
    budget = RunBudget(prepared.inputs.execution.limits)
    budget.restore_usage(calls, tokens)
    leaf = make_checkpoint(
        prepared,
        run_id="attempt-search",
        previous=None,
        stage=stage,
        result=result,
        artifacts_before=initial_modelling_artifacts(prepared.inputs),
        rendered_messages=rendered,
        run_budget=budget,
    )
    discovered: set = set()
    access_checks = 0

    async def check_access() -> None:
        nonlocal access_checks
        access_checks += 1
        assert source.document in discovered

    async def unexpected_checkpoint(_leaf: object, _pause: bool) -> None:
        raise AssertionError("completed stage must not be checkpointed again")

    from datamodel_workflow.runtime.modelling import rebuild_modelling_tool_context

    resumed = await run_modelling(
        prepared,
        execution=ProviderExecution(None, before_sensitive_use=check_access),
        tool_context=rebuild_modelling_tool_context(prepared),
        on_discovered=discovered.update,
        checkpoint=CheckpointPersistence(
            run_id="attempt-search", resume=(leaf,), on_checkpoint=unexpected_checkpoint
        ),
        bounded_executor=run_bounded,
    )
    assert resumed.status == "proposed"
    assert access_checks == 1
    assert discovered == {source.document}


@pytest.mark.asyncio
async def test_composed_model_can_cite_discovered_evidence() -> None:
    prepared, output, source = await search_output(model=True)
    assert output.report.valid
    assert discovered_documents(prepared, output.stages) == (source.document,)
    selected = selected_proposals(prepared, output)
    assert selected.model is not None
    assert selected.model.evidence[0].source_id == source.source_id


@pytest.mark.asyncio
async def test_invalid_search_query_becomes_tool_feedback_without_adapter_use() -> None:
    policy = CorpusSearchPolicy()
    context = replace(request_tool_context(), enabled_tools=("corpus_search",))
    session = SearchSession(
        policy=policy,
        project_id=context.project_id,
        corpus_id="rg",
        prepared_sources=context.sources,
    )

    async def search(_query: str, _limit: int) -> SearchReceipt:
        raise AssertionError("invalid provider query must not reach the search adapter")

    async def evaluate(raw: str) -> tuple[str, StageReport]:
        return raw, StageReport(valid=True)

    adapter = MockAdapter(
        [
            CompletionResponse(
                message=Message(
                    role="assistant",
                    tool_calls=(
                        ToolCall(
                            id="invalid",
                            name="corpus_search",
                            arguments={"query": "---"},
                        ),
                    ),
                )
            ),
            CompletionResponse(message=Message(role="assistant", content="final")),
        ]
    )
    result = await run_stage(
        _Call(),
        evaluate=evaluate,
        feedback=lambda _issues: "Correct the answer",
        finish=FINISH_MESSAGES,
        execution=ProviderExecution(CompletionService(adapter)),
        tools=ToolRuntime(context, search_session=session, corpus_search=search),
    )
    assert result.report.valid and len(adapter.requests) == 2
    reply = next(message for message in result.transcript if message.role == "tool")
    assert reply.tool_call_id == "invalid"
    assert json.loads(reply.content)["error"] == "invalid_tool_input"
