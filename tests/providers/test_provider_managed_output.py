"""Pinned managed-output estimates preserve history and durable allowance guards."""

from __future__ import annotations

from datamodel_workflow.connections.usage import UsageReservation
import json
import pytest
from gta.completion import CompletionService, MockAdapter, Usage
from pydantic import ValidationError
from datamodel_workflow.core.content_hash import utf8_sha256
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.generation.context import PreparedRun
from datamodel_workflow.generation.engine import prepare_annotation, run_annotation
from datamodel_workflow.threads.prepared import prepared_payload, prepared_run
from datamodel_workflow.generation.modelling import prepare_modelling
from datamodel_workflow.generation.modelling_inputs import PreparedModellingRun
from tests.support.modelling import (
    modelling_execution,
    modelling_inputs,
    SOURCE as MODEL_SOURCE,
)
from datamodel_workflow.generation.limits import RunLimits
from datamodel_workflow.generation.prompts import (
    bundled_annotation_prompt,
    bundled_cq_prompt,
)
from datamodel_workflow.generation.token_accounting import output_reservation_tokens
from datamodel_workflow.connections.usage import (
    ConnectionUsageService,
    UsageLimitExceeded,
)
from datamodel_workflow.connections.usage_models import (
    ResourceUsagePolicy,
    UsageContext,
    UsagePolicy,
)
from tests.support.annotation import annotation_inputs, SOURCE, response, VALID

pytest_plugins = ("tests.support.mongo",)


def test_current_capped_identity_and_managed_estimate_are_exact():
    # The exact current producer JSON remains the frozen modelling identity.
    capped = modelling_inputs()
    assert (
        utf8_sha256(capped.model_dump_json())
        == "b8bc9a0c8fe7cf4689fdcbe4c833bd6ea555cd4dbaa5a36f0b9a3bff60cff1f9"
    )
    current = prepare_modelling(
        capped, prompt_yaml=bundled_cq_prompt(), source=MODEL_SOURCE
    )
    assert current.input_sha256 == utf8_sha256(capped.model_dump_json())
    assert prepared_run(prepared_payload(current)) == current
    assert current.resolved_workflow.input_sha256 == current.input_sha256
    annotation = prepare_annotation(
        annotation_inputs().model_copy(update={"max_output_tokens": 4096}),
        prompt_yaml=bundled_annotation_prompt(),
        source=SOURCE,
    )
    assert (
        utf8_sha256(annotation.model_dump_json())
        == "b7384454e8950b4e984d82f6b41e8ec7afa55ff82b0643198edec1f3a01f8164"
    )
    assert "estimated_output_tokens" not in capped.execution.limits.model_dump(
        mode="json"
    )
    assert (
        output_reservation_tokens(
            capped.execution.limits.max_output_tokens,
            capped.execution.limits.estimated_output_tokens,
        )
        == 4096
    )
    first = modelling_inputs(
        execution=modelling_execution(
            limits=RunLimits(
                **{
                    **capped.execution.limits.model_dump(),
                    "max_output_tokens": None,
                    "estimated_output_tokens": 2000,
                }
            )
        )
    )
    second = modelling_inputs(
        execution=modelling_execution(
            limits=RunLimits(
                **{
                    **first.execution.limits.model_dump(),
                    "estimated_output_tokens": 3000,
                }
            )
        )
    )
    assert (
        first.model_dump(mode="json")["execution"]["limits"]["estimated_output_tokens"]
        == 2000
    )
    assert utf8_sha256(first.model_dump_json()) != utf8_sha256(second.model_dump_json())


def test_recorded_managed_modelling_requires_its_output_estimate():
    current = prepare_modelling(
        modelling_inputs(
            execution=modelling_execution(
                limits=RunLimits(
                    **{
                        **modelling_execution().limits.model_dump(),
                        "max_output_tokens": None,
                        "estimated_output_tokens": 20,
                    }
                )
            )
        ),
        prompt_yaml=bundled_cq_prompt(),
        source=MODEL_SOURCE,
    )
    recorded = prepared_payload(current)
    assert prepared_run(recorded) == current
    recorded["inputs"]["execution"]["limits"].pop("estimated_output_tokens")
    with pytest.raises(ValidationError) as failure:
        PreparedModellingRun.model_validate_json(json.dumps(recorded))
    assert [(error["type"], error["loc"]) for error in failure.value.errors()] == [
        ("value_error", ())
    ]


@pytest.mark.asyncio
async def test_fresh_managed_prepare_executes_and_missing_recorded_estimate_is_rejected():
    inputs = annotation_inputs().model_copy(
        update={"max_output_tokens": None, "estimated_output_tokens": 20}
    )
    fresh = prepare_annotation(
        inputs, prompt_yaml=bundled_annotation_prompt(), source=SOURCE
    )
    adapter = MockAdapter([response(VALID)])
    assert (
        await run_annotation(fresh, service=CompletionService(adapter))
    ).report.valid
    assert adapter.requests[0].max_output_tokens is None
    recorded = fresh.model_dump(mode="json")
    assert PreparedRun.model_validate_json(json.dumps(recorded)) == fresh
    recorded.pop("estimated_output_tokens")
    with pytest.raises(ValidationError) as failure:
        PreparedRun.model_validate_json(json.dumps(recorded))
    assert [(error["type"], error["loc"]) for error in failure.value.errors()] == [
        ("value_error", ())
    ]
    with pytest.raises(InvalidRequest) as failure:
        prepare_annotation(
            inputs.model_copy(update={"estimated_output_tokens": None}),
            prompt_yaml=bundled_annotation_prompt(),
            source=SOURCE,
        )
    assert failure.value.code == "generation.output_estimate_required"


@pytest.mark.integration
@pytest.mark.asyncio
async def test_numeric_cap_denies_managed_before_any_receipt(disposable_mongo):
    meter = ConnectionUsageService(
        disposable_mongo,
        resource_policy=ResourceUsagePolicy(
            project=UsagePolicy(
                max_calls=5, max_estimated_tokens=1000, max_output_tokens=20
            )
        ),
    )
    context = UsageContext(project_id="project", thread_id="thread")
    with pytest.raises(UsageLimitExceeded) as failure:
        await meter.reserve(
            "alice",
            "device",
            "openai",
            UsageReservation(
                reservation_id="blocked",
                estimated_tokens=5,
                max_output_tokens=None,
                estimated_output_tokens=20,
            ),
            context=context,
            connection_mode="local",
        )
    assert failure.value.code == "usage.limit.output_cap_required"
    assert await meter.receipts.count_documents({}) == 0
    assert (
        await meter.resource_summary(meter.resource_scopes("alice", context)[0])
    ).reserved_calls == 0


@pytest.mark.integration
@pytest.mark.asyncio
async def test_managed_allowance_reconciles_aggregate_usage_and_blocks_next_submission(
    disposable_mongo,
):
    policy = UsagePolicy(max_calls=3, max_estimated_tokens=40, max_output_tokens=None)
    meter = ConnectionUsageService(
        disposable_mongo,
        resource_policy=ResourceUsagePolicy(
            project=policy, thread=policy, batch=policy
        ),
    )
    context = UsageContext(project_id="project", thread_id="thread", batch_id="batch")
    await meter.reserve(
        "alice",
        "device",
        "openai",
        UsageReservation(
            reservation_id="first",
            estimated_tokens=5,
            max_output_tokens=None,
            estimated_output_tokens=20,
        ),
        context=context,
        connection_mode="local",
    )
    await meter.finalize(
        "alice", "device", "first", Usage(input_tokens=10, output_tokens=50)
    )
    assert not await meter.finalize(
        "alice", "device", "first", Usage(input_tokens=10, output_tokens=50)
    )
    for scope in meter.resource_scopes("alice", context):
        assert (await meter.resource_summary(scope)).guard_tokens == 60
    with pytest.raises(UsageLimitExceeded) as failure:
        await meter.reserve(
            "bob",
            "installation",
            "openai",
            UsageReservation(
                reservation_id="second",
                estimated_tokens=1,
                max_output_tokens=None,
                estimated_output_tokens=20,
            ),
            context=UsageContext(project_id="project", thread_id="other"),
        )
    assert failure.value.code == "usage.limit.tokens"
    assert await meter.receipts.count_documents({}) == 1
    receipt = await meter.receipts.find_one({"_id": "first"})
    assert (
        receipt["max_output_tokens"] is None
        and receipt["estimated_output_tokens"] == 20
    )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_managed_unknown_outcome_stays_charged_and_missing_estimate_cannot_submit(
    disposable_mongo,
):
    policy = UsagePolicy(max_calls=1, max_estimated_tokens=1000, max_output_tokens=None)
    meter = ConnectionUsageService(
        disposable_mongo, resource_policy=ResourceUsagePolicy(project=policy)
    )
    context = UsageContext(project_id="project", thread_id="thread")
    with pytest.raises(InvalidRequest) as failure:
        await meter.reserve(
            "alice",
            "device",
            "openai",
            UsageReservation(
                reservation_id="missing", estimated_tokens=5, max_output_tokens=None
            ),
            context=context,
            connection_mode="local",
        )
    assert failure.value.code == "generation.output_estimate_required"
    await meter.reserve(
        "alice",
        "device",
        "openai",
        UsageReservation(
            reservation_id="unknown",
            estimated_tokens=5,
            max_output_tokens=None,
            estimated_output_tokens=20,
        ),
        context=context,
        connection_mode="local",
    )
    await meter.finalize("alice", "device", "unknown", None)
    summary = await meter.resource_summary(meter.resource_scopes("alice", context)[0])
    assert (summary.guard_tokens, summary.unknown_calls, summary.pending_calls) == (
        25,
        1,
        0,
    )
    with pytest.raises(UsageLimitExceeded) as failure:
        await meter.reserve(
            "alice",
            "device",
            "openai",
            UsageReservation(
                reservation_id="next",
                estimated_tokens=5,
                max_output_tokens=None,
                estimated_output_tokens=20,
            ),
            context=context,
            connection_mode="local",
        )
    assert failure.value.code == "usage.limit.calls"
