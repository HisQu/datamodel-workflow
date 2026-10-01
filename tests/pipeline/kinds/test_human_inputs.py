"""Malformed public human action payloads have one stable rejection contract."""

import pytest
from datamodel_workflow.core.artifacts import artifact_ref
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.pipeline.kinds import decide, edit, review
from datamodel_workflow.pipeline.models import HumanInput, StepResult
from datamodel_workflow.pipeline.registry import StepFrame, StepServices


@pytest.mark.asyncio
@pytest.mark.parametrize("module", [review, edit, decide])
async def test_human_payload_validation_has_stable_rule(module):
    target = StepResult(
        reference=artifact_ref("plan", "plan", {}),
        payload={},
        report=StageReport(valid=True),
    )
    request = HumanInput(
        step_id="human", actor_id="historian", reason="Reviewed", payload={}
    )
    frame = StepFrame(
        {"target": target},
        {"human": request.model_dump(mode="json")},
        StepServices(lambda *args, **kwargs: None),
    )
    with pytest.raises(InvalidRequest) as rejected:
        await module.produce(frame)
    assert rejected.value.code == "pipeline.human_payload"
