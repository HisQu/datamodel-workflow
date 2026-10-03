"""A preparation exposes the messages dispatch will use, without inventing outputs."""

import pytest

from datamodel_workflow.pipeline.context import render
from datamodel_workflow.pipeline.preview import rendered_steps
from datamodel_workflow.steps.kinds.installed import REGISTRY
from tests.pipeline.fixtures import prepared


@pytest.mark.asyncio
async def test_preview_matches_dispatch_and_keeps_intermediate_dependencies_unrendered():
    value = await prepared(REGISTRY, name="ner_opa")
    preview = rendered_steps(value, REGISTRY)
    assert preview[0].status == "ready"
    assert preview[0].messages == render(value.steps[0], {})
    assert value.documents[0].text in "\n".join(
        message.content or "" for message in preview[0].messages
    )
    assert [step.status for step in preview[1:3]] == [
        "awaiting_output",
        "awaiting_output",
    ]
    assert all(not step.messages for step in preview[1:])
    assert preview[1].awaiting_inputs
    assert preview[-1].mode == "human"
