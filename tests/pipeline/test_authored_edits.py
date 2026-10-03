"""The shared runner encodes plain authored values and keeps the actual checks."""

import pytest

from datamodel_workflow.core.artifacts import SavedArtifactOrigin
from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.pipeline.models import (
    AutomationPolicy,
    Recipe,
    RecipeStep,
    RecordedRun,
)
from datamodel_workflow.pipeline.recording import verified_recorded_results
from datamodel_workflow.pipeline.recipes import bundled_recipe
from datamodel_workflow.pipeline.runner import RunPorts, run
from datamodel_workflow.runtime.bounded_execution import run_bounded
from datamodel_workflow.runtime.provider import build_provider_execution
from datamodel_workflow.steps.kinds.installed import REGISTRY
from datamodel_workflow.steps.models import HumanInput, StepServices
from tests.pipeline.fixtures import SOURCE, prepared


async def editing_run():
    recipe = Recipe(
        id="authored-annotations",
        source=SOURCE,
        steps=(
            bundled_recipe("annotation", SOURCE).steps[0],
            RecipeStep(id="revise", kind="edit", inputs={"target": "annotate"}),
        ),
    )
    frozen = await prepared(
        REGISTRY,
        "annotation",
        recipe=recipe,
        automation=AutomationPolicy(human_steps=("annotate",)),
    )
    saved = []

    async def save(checkpoint):
        saved.append(checkpoint)

    ports = RunPorts(
        REGISTRY,
        build_provider_execution(None),
        StepServices(run_bounded),
        save,
        origin=lambda step, sha: SavedArtifactOrigin(
            thread_id="authored",
            attempt_id=frozen.run_id,
            item_id=f"{frozen.run_id}:{step.id}",
            stage_id=step.id,
            sha256=sha,
        ),
    )
    paused = await run(
        frozen,
        ports,
        human_inputs={
            "annotate": HumanInput(
                step_id="annotate",
                actor_id="owner",
                reason="Original",
                payload={"header": [], "subentries": []},
            )
        },
    )
    assert paused.status == "paused" and paused.pending_step_id == "revise"
    return frozen, ports, paused, saved


@pytest.mark.asyncio
@pytest.mark.parametrize("label,valid", [("Person", True), ("Unknown", False)])
async def test_plain_edit_gets_server_identity_actual_check_and_immutable_ancestor(
    label, valid
):
    frozen, ports, paused, saved = await editing_run()
    original = paused.checkpoints[0].model_dump_json()
    payload = {
        "header": [{"type": label, "value": "Alice", "start": 0, "end": 5}],
        "subentries": [],
    }
    action = HumanInput(
        step_id="revise", actor_id="owner", reason="Correct the labels", payload=payload
    )
    outcome = await run(
        frozen, ports, resume=paused.checkpoints, human_inputs={"revise": action}
    )
    assert outcome.status == ("complete" if valid else "invalid")
    assert outcome.checkpoints[0].model_dump_json() == original
    checkpoint = outcome.checkpoints[-1]
    result = checkpoint.result
    assert result is not None
    assert result.report == checkpoint.report
    assert result.report.valid is valid
    assert result.reference.producer_id == "revise"
    assert (
        result.reference.kind
        == paused.checkpoints[0].result.reference.kind
        == "annotations"
    )
    assert result.reference.sha256 == json_sha256(result.payload)
    assert result.reference.origin.stage_id == "revise"
    assert result.reference != paused.checkpoints[0].result.reference
    assert checkpoint.actor_mode == "person" and checkpoint.action == action
    assert checkpoint.calls_used == 0
    assert len(saved) == 2
    assert result.check_evidence == checkpoint.check_evidence
    if not valid:
        assert "invalid_label" in {issue.code for issue in result.report.issues}
    verified_recorded_results(
        RecordedRun(prepared=frozen, checkpoints=outcome.checkpoints), REGISTRY
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "payload", [{}, {"summary": "Wrong type", "questions": []}, "legacy"]
)
async def test_malformed_or_old_enveloped_edit_has_stable_rejection(payload):
    frozen, ports, paused, saved = await editing_run()
    if payload == "legacy":
        payload = paused.checkpoints[0].result.model_dump(mode="json")
    with pytest.raises(InvalidRequest) as rejected:
        await run(
            frozen,
            ports,
            resume=paused.checkpoints,
            human_inputs={
                "revise": HumanInput(
                    step_id="revise",
                    actor_id="owner",
                    reason="Reviewed",
                    payload=payload,
                )
            },
        )
    assert rejected.value.code == "pipeline.human_payload"
    assert saved == list(paused.checkpoints)
