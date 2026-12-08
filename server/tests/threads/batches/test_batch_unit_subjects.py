"""A batch's units are its child Runs' subjects (SB-21): planning one is refused when its
Workflow can't take them, as a Run's start from such an entry offers no such Workflow
(F28, F123). Fictional register entries only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.public.process import StepContent
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from tests.threads.batch_support import planned_batch
from tests.threads.fictional_threads import ANNOTATION_PROMPT, LABELS, annotation_step
from tests.threads.hub_support import connected
from tests.threads.process_support import Proposal, use, workflow

if TYPE_CHECKING:
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


async def _reading_segments_of(
    world: World, segment_type: str
) -> tuple[VersionRef, CollectionVersionRef]:
    """A merged Workflow whose one agent step reads its subject's segments of one type."""
    proposal = Proposal(world)
    prompt = await proposal.add(ANNOTATION_PROMPT)
    labels = await proposal.add(LABELS)
    step = annotation_step(prompt, labels.split("@")[0], required=True).model_dump(mode="json")
    step["definition"]["placeholders"]["document"]["selector"]["scope"] = {
        "segment_type": segment_type
    }
    reference = await proposal.add(StepContent.model_validate(step))
    pipeline = await proposal.add(workflow([use("annotate", reference)]))
    return VersionRef.parse(pipeline), await proposal.merge()


def _each(segment_type: str) -> dict[str, object]:
    return {"segments": {"type": segment_type, "within": {"corpus": "bound"}}}


async def test_a_batch_per_unit_is_refused_when_its_workflow_takes_no_such_unit(
    world: World,
) -> None:
    reads_heads = await _reading_segments_of(world, "head")
    corpus = CollectionVersionRef.parse(str(world.bindings.corpus_version))
    async with connected(world):
        with pytest.raises(DmwError) as refused:
            await planned_batch(
                world, corpus, scope=_each("subentry"), workflow_version=reads_heads
            )
        assert refused.value.code is ErrorCode.INVALID_VALUE
        assert refused.value.details["field"] == "scope"

        # The same Workflow over the units it takes is planned.
        batch = await planned_batch(
            world, corpus, scope=_each("head"), workflow_version=reads_heads, client_key="heads"
        )
        assert batch.unit_count == 1
