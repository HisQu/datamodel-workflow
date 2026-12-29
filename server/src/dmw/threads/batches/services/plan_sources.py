"""Resolve reviewed plans and validate their source selections before any work."""

from __future__ import annotations

from typing import TYPE_CHECKING

from pydantic import ValidationError

from dmw.content.public.process import (
    ArtifactContent,
    BatchPlanContent,
    SourceScopeSelector,
    ValueKind,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import SegmentPath, SegmentRef, ThreadEntryRef, VersionRef
from dmw.threads.domain.entries import HumanInputPayload, HumanStepRequestedPayload
from dmw.threads.domain.settings import ThreadBindings
from dmw.threads.domain.turn_entries import ToolValueOutput
from dmw.threads.preparation.selector_values import segments_of_type

if TYPE_CHECKING:
    from dmw.threads.batches.domain.source import PlanBatchSource
    from dmw.threads.batches.services.planning import BatchRequest
    from dmw.threads.frozen_scopes.service import SourceInputs
    from dmw.threads.services.dependencies import ServiceContext
    from dmw.threads.services.run_visibility import RunVisibility
    from dmw.threads.services.thread_actions.thread_starts import ThreadStarts


async def reviewed_plan(  # noqa: PLR0913 - the services a plan is checked with, by keyword
    context: ServiceContext,
    starts: ThreadStarts,
    request: BatchRequest,
    source: PlanBatchSource,
    *,
    source_inputs: SourceInputs,
    visibility: RunVisibility,
) -> BatchPlanContent:
    """Admit only complete plans over the independently rebound frozen selection."""
    try:
        plan = await _reviewed_plan(context, starts, request, source, visibility)
        frozen = await source_inputs.freeze(
            SourceScopeSelector.for_documents(tuple(s.vita for s in plan.sources)),
            ThreadBindings(
                content_version=plan.model,
                corpus_version=plan.corpus_version or str(request.corpus_version),
                subject=None,
            ),
        )
        if frozen.scope_digest != plan.scope_digest:
            message = "Plan sources must match the original frozen selection."
            raise _invalid(message)
    except ValidationError as error:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "The reviewed plan or its selection is invalid.",
            details={"field": "source"},
            cause=error,
        ) from error
    return plan


async def _reviewed_plan(
    context: ServiceContext,
    starts: ThreadStarts,
    request: BatchRequest,
    source: PlanBatchSource,
    visibility: RunVisibility,
) -> BatchPlanContent:
    reference = source.reference
    if "#" in reference:
        ref = ThreadEntryRef.parse(reference)
        thread = await context.storage.threads.find(ref.thread_id)
        # One answer for no Run, another project's and one the planner may not read.
        if thread is None or not await visibility.sees_in(
            request.actor, request.project_id, thread
        ):
            msg = "The reviewed plan must belong to this project."
            raise _invalid(msg)
        entry = await context.log.entry_on_path(thread, ref.entry_number)
        payload = entry.payload if entry else None
        if not isinstance(payload, HumanInputPayload):
            msg = "The plan entry must be a confirmed review_output."
            raise _invalid(msg)
        asked = await context.log.entry_on_path(thread, payload.answers_entry)
        question = asked.payload if asked else None
        if (
            not isinstance(question, HumanStepRequestedPayload)
            or question.response.get("kind") != "review_output"
        ):
            msg = "The plan entry must answer a review_output step."
            raise _invalid(msg)
        value = payload.result
        if (
            not isinstance(value, ToolValueOutput)
            or value.value_kind is not ValueKind.ITEM
            or not isinstance(value.value, dict)
        ):
            msg = "The reviewed value must be an artifact item."
            raise _invalid(msg)
        artifact = ArtifactContent.model_validate(value.value.get("content"))
    else:
        ref_item = VersionRef.parse(reference)
        await starts.check_references(request.project_id, ref_item)
        if not await context.content.project_content.item_version_is_merged(ref_item):
            msg = "The plan artifact must be a merged project-content version."
            raise _invalid(msg)
        artifact = await context.content.process_items.open_artifact(ref_item)
    if artifact.schema_name != "dmw-batch-plan/1":
        msg = "The artifact must have schema dmw-batch-plan/1."
        raise _invalid(msg)
    plan = BatchPlanContent.model_validate(artifact.content)
    if plan.model != str(request.content_version):
        msg = "The content version must match the plan's model version."
        raise _invalid(msg)
    if plan.corpus_version is not None and plan.corpus_version != str(request.corpus_version):
        message = (
            f"The batch corpus version {request.corpus_version} differs from the plan corpus "
            f"version {plan.corpus_version}."
        )
        raise _invalid(message)
    await _check_sources(context, starts, request, plan)
    _check_parts(plan)
    for unit in plan.units:
        if (
            unit.estimated_tokens + plan.budget.output_tokens > plan.budget.context_tokens
            or len({vita.vita for vita in unit.vitae}) > plan.budget.batch_size
        ):
            message = "A reviewed unit exceeds the plan's budget."
            raise _invalid(message)
        selection = tuple(ref for vita in unit.vitae for ref in (vita.head, *vita.regests))
        await starts.check_bindings(
            request.project_id,
            ThreadBindings(
                content_version=plan.model,
                corpus_version=plan.corpus_version or str(request.corpus_version),
                subject=selection[0],
                selection=selection,
            ),
            reader=request.actor,
        )
    return plan


async def _check_sources(
    context: ServiceContext, starts: ThreadStarts, request: BatchRequest, plan: BatchPlanContent
) -> None:
    for source in plan.sources:
        await starts.check_bindings(
            request.project_id,
            ThreadBindings(
                content_version=plan.model,
                corpus_version=plan.corpus_version or str(request.corpus_version),
                subject=source.vita,
            ),
            reader=request.actor,
        )
        opened = await context.content.corpora.open_document(VersionRef.parse(source.vita))
        expected = [
            tuple(
                str(SegmentRef(document=opened.reference, segment_path=SegmentPath(path)))
                for _, path in segments_of_type(opened.document.root_segment, (), segment_type)
            )
            for segment_type in (
                plan.parameters.head_segment_type,
                plan.parameters.regest_segment_type,
            )
        ]
        if expected[0] != (source.head,) or expected[1] != source.regests:
            message = "Plan sources must retain their original head and ordered regest boundaries."
            raise _invalid(message)


def _check_parts(plan: BatchPlanContent) -> None:
    omitted = {source.vita for source in plan.unplannable}
    for source in plan.sources:
        if source.vita in omitted:
            continue
        parts = [
            (unit, vita) for unit in plan.units for vita in unit.vitae if vita.vita == source.vita
        ]
        if tuple(regest for _, vita in parts for regest in vita.regests) != source.regests:
            message = "Vita parts must retain original regest order."
            raise _invalid(message)
        for number, (unit, vita) in enumerate(parts, 1):
            if (
                vita.part != number
                or vita.parts != len(parts)
                or (number > 1 and parts[number - 2][0].unit not in unit.depends_on)
            ):
                message = (
                    "Vita parts need consecutive numbers and their previous part as a dependency."
                )
                raise _invalid(message)


def _invalid(message: str) -> DmwError:
    return DmwError(ErrorCode.INVALID_VALUE, message, details={"field": "source"})
