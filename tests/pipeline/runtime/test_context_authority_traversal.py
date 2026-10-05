"""One fresh authority traversal per exact reference and invocation."""

import pytest

from datamodel_workflow.core.errors import IntegrityViolation, ResourceNotFound
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.pipeline.context import prepare
from datamodel_workflow.pipeline.models import Recipe, RecipeStep
from datamodel_workflow.runtime.bounded_execution import run_bounded
from datamodel_workflow.steps.kinds.installed import REGISTRY
from datamodel_workflow.steps.models import HumanInput, StepServices
from tests.pipeline.fixtures import SCOPE, SOURCE, prepared
from tests.support.pipeline_recording import execute_recorded
from tests.support.result_grants import RECIPIENT, shared_result


@pytest.mark.asyncio
async def test_shared_context_and_input_chain_is_linear_and_rechecks_revoked_grant(
    monkeypatch,
):
    results, grants, grant, original, _thread, _seen, _denied = await shared_result()
    await results.grant_result(grant, SCOPE)
    selected = (await results.lookup(grant.reference, RECIPIENT)).result
    recipe = Recipe(
        id="edit-with-recorded-context",
        source=SOURCE,
        external_inputs={"selected": "annotations"},
        steps=(
            RecipeStep(id="edit", kind="edit", inputs={"target": "external.selected"}),
        ),
    )

    def provider(value):
        async def provide(request):
            return value

        return provide

    for _ in range(3):
        draft = await prepared(
            REGISTRY,
            recipe=recipe,
            scope=RECIPIENT,
            bound_inputs={"external.selected": selected},
        )
        frozen = await prepare(
            recipe,
            draft.documents,
            draft.bound_inputs,
            draft.automation,
            RECIPIENT,
            draft.snapshot,
            draft.selection,
            draft.limits,
            {name: provider(value) for name, value in draft.steps[0].context.items()},
            registry=REGISTRY,
            context_reference=selected.reference,
        )
        outcome, _runtime, _thread = await execute_recorded(
            frozen,
            StepServices(run_bounded, result_check=results.checker(RECIPIENT)),
            database=results.store.database,
            human_inputs={
                "edit": HumanInput(
                    step_id="edit",
                    actor_id=RECIPIENT.owner_id,
                    reason="Retain the exact annotations",
                    payload=selected.payload,
                ),
            },
        )
        assert outcome.status == "complete"
        selected = outcome.checkpoints[-1].result

    consumer = original.model_copy(
        update={
            "scope": RECIPIENT,
            "context_reference": selected.reference,
            "bound_inputs": {"one": selected, "two": selected},
        }
    )
    calls = []
    lookup = results.lookup

    async def observed(reference, scope, **kwargs):
        calls.append(reference)
        return await lookup(reference, scope, **kwargs)

    monkeypatch.setattr(results, "lookup", observed)
    await results.check_bound_results(consumer)
    assert len(calls) == len(set(calls)) == 4
    calls.clear()
    await results.check_bound_results(consumer)
    assert len(calls) == 4
    await grants.revoke(grant.grant_id, SCOPE)
    calls.clear()
    with pytest.raises(ResourceNotFound) as failure:
        await results.check_bound_results(consumer)
    assert failure.value.code == "pipeline.grant_unavailable"
    assert len(calls) == 4


@pytest.mark.asyncio
async def test_deduplicated_authority_still_checks_every_bound_payload(monkeypatch):
    results, _grants, grant, original, _thread, _seen, _denied = await shared_result()
    selected = (await results.lookup(grant.reference, SCOPE)).result
    changed = selected.model_copy(update={"report": StageReport(valid=False)})
    consumer = original.model_copy(
        update={
            "context_reference": selected.reference,
            "bound_inputs": {"one": selected, "two": changed},
        }
    )
    calls = []
    lookup = results.lookup

    async def observed(reference, scope, **kwargs):
        calls.append(reference)
        return await lookup(reference, scope, **kwargs)

    monkeypatch.setattr(results, "lookup", observed)
    with pytest.raises(IntegrityViolation, match="Frozen input differs"):
        await results.check_bound_results(consumer)
    assert calls == [selected.reference]
