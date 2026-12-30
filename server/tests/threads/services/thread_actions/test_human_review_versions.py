"""Spec: W-11 and human-checks freeze the result in the response's named input slot."""

from __future__ import annotations

from typing import TYPE_CHECKING, cast
from unittest.mock import Mock

import pytest

from dmw.content.public.project import ProjectItemKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import CollectionVersionRef
from dmw.threads.domain.entries import HumanStepInput, HumanStepRequestedPayload
from dmw.threads.domain.turn_entries import Annotation, AnnotationSet
from dmw.threads.services.output_checks.human import check_human_output
from dmw.threads.services.thread_actions.human_responses import check_response
from tests.threads.services.turns.test_fork_point_binding import STEP, _instance_data

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.threads.domain.turn_entries import InstanceDataSet
    from tests.threads.support import World


def _request(value: InstanceDataSet | AnnotationSet | None) -> HumanStepRequestedPayload:
    return HumanStepRequestedPayload(
        kind="human_step_requested",
        step_key="correct",
        step=STEP,
        instructions="Check the fictional answer.",
        inputs=(
            HumanStepInput(
                slot="other", from_entry=1, part="result", text="", value=_instance_data("Other")
            ),
            HumanStepInput(slot="reviewed", from_entry=2, part="result", text="", value=value),
        ),
        response={"kind": "review_output", "input": "reviewed", "comment": "optional"},
    )


@pytest.mark.asyncio
async def test_review_freezes_the_named_inputs_model_and_source_versions() -> None:
    """Spec: human-checks refuses substituted model/source versions before reading any."""
    content = cast("ContentModule", Mock(spec_set=()))  # Any access raises AttributeError.
    reviewed = _instance_data("Ada")
    reviewed = reviewed.model_copy(update={"model": reviewed.model.replace("b" * 40, "c" * 40)})
    request = _request(reviewed)
    check_response(request, comment=None, choice=None, result=reviewed)
    for edited in (
        _instance_data("Ada"),
        reviewed.model_copy(update={"documents": (reviewed.document,)}),
        reviewed.model_copy(update={"document": reviewed.document.replace("a" * 40, "d" * 40)}),
    ):
        with pytest.raises(DmwError) as refused:
            check_response(request, comment=None, choice=None, result=edited)
        with pytest.raises(DmwError) as unread:
            await check_human_output(content, request, edited, maximum_items=1)
        for told in (refused.value, unread.value):
            assert told.code is ErrorCode.OUTPUT_INVALID
            assert "versions" in str(told.details["problems"])


def test_a_review_with_no_structured_input_cannot_admit_an_arbitrary_result() -> None:
    """Spec: human-checks requires a frozen reviewed result, even with other valued inputs."""
    with pytest.raises(DmwError) as refused:
        check_response(_request(None), comment=None, choice=None, result=_instance_data("Ada"))
    assert refused.value.code is ErrorCode.OUTPUT_INVALID
    assert "no structured result" in str(refused.value.details["problems"])


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_human_annotations_use_the_shared_label_and_span_checks(world: World) -> None:
    """Spec: W-6 and human-checks refuse bad labels, spans and duplicate marks, each once."""
    listing = await world.content.project_content.list_items(
        CollectionVersionRef.parse(world.bindings.content_version), offset=0, limit=100
    )
    labels = next(
        item.reference for item in listing.items if item.kind is ProjectItemKind.LABEL_LIST
    )
    mark = Annotation(
        segment=f"{world.document}#head",
        start=0,
        end=16,
        quote="Ortwin Fabelmann",
        label="person",
        note="",
    )
    output = AnnotationSet(
        output_kind="annotations",
        document=str(world.document),
        label_list=str(labels),
        annotations=(mark,),
    )
    request = _request(output)
    assert await check_human_output(world.content, request, output, maximum_items=1) == output
    for marks, finding in (
        ((mark.model_copy(update={"label": "invented"}),), "no label"),
        ((mark.model_copy(update={"start": 1}),), "offset"),
        ((mark.model_copy(update={"segment": f"{world.document}#missing"}),), "no segment"),
        (
            (mark.model_copy(update={"segment": f"{world.document.item_id}@{'e' * 40}#head"}),),
            "outside",
        ),
        ((mark, mark), "same span"),
    ):
        with pytest.raises(DmwError) as refused:
            await check_human_output(
                world.content,
                request,
                output.model_copy(update={"annotations": marks}),
                maximum_items=2,
            )
        assert refused.value.code is ErrorCode.OUTPUT_INVALID
        problems = refused.value.details["problems"]
        assert isinstance(problems, list)
        assert len(problems) == 1, problems
        assert finding in str(problems)


@pytest.mark.asyncio
async def test_human_answers_are_bounded_like_agent_submissions() -> None:
    """Spec: human-checks: an answer holds no more statements or annotations than an
    agent's submission may (threads.mcp_endpoint.maximum_annotations_per_submission)."""
    data = _instance_data("Ada")
    content = cast("ContentModule", Mock(spec_set=()))  # Any content access raises AttributeError.
    mark = Annotation(
        segment=f"{data.document}#head", start=0, end=3, quote="Ada", label="person", note=""
    )
    for output, finding in (
        (data.model_copy(update={"statements": data.statements * 2}), "Between 1 and 1"),
        (data.model_copy(update={"statements": ()}), "Between 1 and 1"),
        (
            AnnotationSet(
                output_kind="annotations",
                document=data.document,
                label_list=data.model,
                annotations=(mark, mark),
            ),
            "At most 1",
        ),
    ):
        with pytest.raises(DmwError) as refused:
            await check_human_output(content, _request(output), output, maximum_items=1)
        assert refused.value.code is ErrorCode.OUTPUT_INVALID
        assert finding in str(refused.value.details["problems"])
