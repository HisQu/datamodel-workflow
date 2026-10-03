"""Unreleased model pilots use the ordinary runner and bind release configuration."""

from dataclasses import replace

import pytest

from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.extraction.candidate import prepare_candidate
from datamodel_workflow.extraction.release import ScientificReview
from datamodel_workflow.steps.kinds.installed import REGISTRY
from tests.support.extraction_release import (
    pinned_release_source,
)


from tests.support.pilot import pilot


@pytest.mark.asyncio
@pytest.mark.parametrize("computed", [False, True])
async def test_unreleased_pilot_is_draft_only_and_separate_approval_consumes_exact_evidence(
    computed,
):
    releases, database, scope, run, reference, preparation = await pilot(
        computed=computed
    )
    await releases.register_pilot(
        scope, run.run_id, "pilot", preparation.candidate.candidate_sha256, (reference,)
    )
    with pytest.raises(InvalidRequest) as failure:
        await releases._authority(
            run,
            (await releases.results.recorded(reference, scope)).stored.result,
            "main",
        )
    assert failure.value.code == "pipeline.accept_release"
    review = ScientificReview(
        decision="approved",
        reviewer_id=scope.owner_id,
        rationale="Pilot meets reviewed rubric",
        review_revision="review-1",
    )
    release = await releases.approve_release(
        scope,
        operation_id="approval",
        branch="main",
        preparation=preparation,
        pilot_thread_id=run.run_id,
        pilot_id="pilot",
        review=review,
    )
    assert release.pilot_members[0].output_sha256 == reference.sha256
    assert (
        len(database["extraction_releases"].rows) == 1
        and not database["accepted_results"].rows
    )
    assert (
        await releases.approve_release(
            scope,
            operation_id="approval",
            branch="main",
            preparation=preparation,
            pilot_thread_id=run.run_id,
            pilot_id="pilot",
            review=review,
        )
        == release
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "changed",
    [
        "recipe",
        "tools",
        "validation",
        "evidence",
        "labels",
        "limits",
        "temperature",
        "knowledge_mode",
        "model_identity",
        "missing_model",
        "checker",
        "missing",
    ],
)
async def test_old_reviewed_pilot_cannot_back_changed_execution(changed):
    releases, _database, scope, _run, reference, preparation = await pilot()
    candidate = preparation.candidate
    execution = candidate.execution_policy
    source = candidate.recipe_source
    contract = candidate.contract
    if changed in {"recipe", "tools"}:
        text = source.content.decode()
        text = (
            text.replace("Propose instance assertions", "Propose changed assertions")
            if changed == "recipe"
            else text.replace("kind: extract", "kind: extract\n  tools: [term_search]")
        )
        source = pinned_release_source("changed.yaml", text.encode())
    elif changed == "validation":
        contract = replace(
            contract,
            policy=replace(
                contract.policy, max_results=contract.policy.max_results + 1
            ),
        )
    elif changed == "evidence":
        execution = execution.model_copy(
            update={
                "evidence": execution.evidence.model_copy(
                    update={
                        "interpretation_allowed": not execution.evidence.interpretation_allowed
                    }
                )
            }
        )
    elif changed == "labels":
        execution = execution.model_copy(
            update={
                "guidelines": execution.guidelines.model_copy(
                    update={"allowed_labels": ("Changed",)}
                )
            }
        )
    elif changed == "limits":
        execution = execution.model_copy(
            update={
                "limits": execution.limits.model_copy(
                    update={"max_total_provider_calls": 1}
                )
            }
        )
    elif changed == "temperature":
        execution = execution.model_copy(update={"temperature": 0.3})
    elif changed == "knowledge_mode":
        execution = execution.model_copy(update={"knowledge_mode": "ranked"})
    elif changed == "missing":
        execution = None
    candidate = prepare_candidate(
        contract,
        model_origin=candidate.model_origin,
        recipe_source=source,
        execution_policy=execution,
    )
    if changed == "checker":
        candidate = replace(
            candidate,
            tool_versions={**candidate.tool_versions, "checker": "other-build"},
        )
    elif changed == "model_identity":
        candidate = replace(
            candidate,
            model_origin=candidate.model_origin.model_copy(update={"sha256": "0" * 64}),
        )
    elif changed == "missing_model":
        candidate = replace(candidate, model_origin=None)
    altered = replace(preparation, candidate=candidate, recipe_source=source)
    with pytest.raises(InvalidRequest) as failure:
        await releases._pilot_member(scope, reference, "main", altered)
    assert failure.value.code in {
        "pipeline.pilot_execution_changed",
        "pipeline.pilot_recipe_changed",
        "pipeline.pilot_execution_required",
    }


@pytest.mark.asyncio
async def test_changed_mapping_recipe_cannot_reuse_an_approved_computed_pilot():
    releases, _database, scope, _run, reference, preparation = await pilot(
        computed=True
    )
    policy = preparation.candidate.execution_policy
    changed = policy.mapping_recipe.model_copy(
        update={"class_rationale": "Changed authored rule"}
    )
    source = pinned_release_source(
        "changed-mapping.json", changed.model_dump_json().encode()
    )
    policy = policy.model_copy(
        update={"mapping_recipe": changed, "mapping_recipe_source": source}
    )
    candidate = prepare_candidate(
        preparation.candidate.contract,
        model_origin=preparation.candidate.model_origin,
        recipe_source=preparation.candidate.recipe_source,
        execution_policy=policy,
    )
    with pytest.raises(InvalidRequest) as failure:
        await releases._pilot_member(
            scope, reference, "main", replace(preparation, candidate=candidate)
        )
    assert failure.value.code == "pipeline.pilot_execution_changed"


@pytest.mark.asyncio
async def test_exact_released_execution_still_has_acceptance_authority():
    releases, _database, scope, run, reference, _preparation = await pilot(
        release_bound=True
    )
    result = (await releases.results.recorded(reference, scope)).stored.result
    authority = await releases._authority(run, result, "main")
    assert authority == REGISTRY.codec("release").decode(
        run.bound_inputs["external.model"]
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("altered", ["prompts", "tool_policy"])
async def test_same_recipe_id_with_changed_execution_cannot_accept_under_old_release(
    altered,
):
    releases, database, scope, run, reference, _preparation = await pilot(
        release_bound=True, altered=altered
    )
    result = (await releases.results.recorded(reference, scope)).stored.result
    assert result.report.valid
    with pytest.raises(InvalidRequest) as failure:
        await releases.prepare_acceptance(
            run, result, scope.owner_id, "cannot-accept", branch="main"
        )
    assert failure.value.code in {
        "pipeline.pilot_execution_changed",
        "pipeline.pilot_recipe_changed",
    }
    assert not database["accepted_results"].rows
