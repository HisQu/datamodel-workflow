"""Server adapters for the pure batch planner and vita assembler (W-14)."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

from pydantic import ValidationError

from dmw.content.public.process import (
    AboxBatchContent,
    ArtifactContent,
    BatchBudget,
    BatchParameters,
    BatchPlanContent,
    BatchSource,
    BatchUnit,
    BatchUnitVita,
    BuiltinToolRef,
    UnplannableVita,
    ValueKind,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import TurnId
from dmw.kernel.refs import SegmentPath, SegmentRef, ThreadEntryRef, VersionRef
from dmw.threads.domain.lifecycles import TurnState
from dmw.threads.domain.turn_entries import InstanceDataSet, StepOutputPayload, TurnFinishedPayload
from dmw.threads.extraction_planning.assembly import PartOutput, assemble_vita
from dmw.threads.extraction_planning.plan import PlanBudget, PlanSegment, PlanVita, plan_batches
from dmw.threads.frozen_scopes.models import PAGE_UNITS, FrozenScope
from dmw.threads.preparation.selector_values import segments_of_type
from dmw.threads.preparation.step_catalogue.batch_catalogue import PLAN_BATCHES
from dmw.threads.protocol.tool_turns import ToolValue, tool_value_digest
from dmw.threads.protocol.turns import TurnOutcome

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.kernel.ids import ThreadId
    from dmw.threads.domain.tool_turn_entries import ToolTurnRequestedPayload
    from dmw.threads.frozen_scopes.service import SourceInputs
    from dmw.threads.persistence.storage import ThreadsStorage


class BatchTools:
    def __init__(
        self, content: ContentModule, storage: ThreadsStorage, sources: SourceInputs
    ) -> None:
        self._content = content
        self._storage = storage
        self._sources = sources

    async def run(
        self, tool: BuiltinToolRef, thread_id: ThreadId, request: ToolTurnRequestedPayload
    ) -> dict[str, ToolValue]:
        try:
            if tool == PLAN_BATCHES:
                return {"plan": await self._plan(request)}
            return {"assembly": await self._assemble(thread_id, request)}
        except (TypeError, ValueError, ValidationError) as error:
            raise DmwError(
                ErrorCode.OUTPUT_INVALID, "Invalid batch tool input.", cause=error
            ) from error

    async def _plan(self, request: ToolTurnRequestedPayload) -> ToolValue:
        scope = FrozenScope.model_validate(request.run.inputs["units"].value)
        if (
            scope.content_version != request.versions_used.content_version
            or scope.corpus_version != request.versions_used.corpus_version
        ):
            message = "source scope must match the turn bindings"
            raise ValueError(message)
        parameters = dict(request.run.parameters)
        overrides = parameters.get("complexity_overrides", "{}")
        if isinstance(overrides, str):
            parameters["complexity_overrides"] = json.loads(overrides)
        settings = BatchParameters.model_validate(parameters)
        references: list[str] = []
        for offset in range(0, scope.unit_count, PAGE_UNITS):
            page = await self._sources.page(scope, offset=offset, limit=PAGE_UNITS)
            if any(unit.kind != "document" for unit in page.units):
                message = "the batch planner requires selected whole document versions"
                raise ValueError(message)
            references.extend(unit.unit for unit in page.units)
        vitae: list[PlanVita] = []
        sources: list[BatchSource] = []
        source_refs: list[str] = []
        for reference in references:
            opened = await self._content.corpora.open_document(VersionRef.parse(reference))
            document = opened.document
            heads: list[PlanSegment] = []
            regests: list[PlanSegment] = []
            # Paths are depth first in document order, exactly like subject_text.
            for segment_type, target in (
                (settings.head_segment_type, heads),
                (settings.regest_segment_type, regests),
            ):
                for segment, path in segments_of_type(document.root_segment, (), segment_type):
                    ref = str(SegmentRef(document=opened.reference, segment_path=SegmentPath(path)))
                    target.append(PlanSegment(ref, (len(document.text_of(segment)) + 3) // 4))
            if len(heads) != 1:
                message = "each selected vita must have exactly one head segment"
                raise ValueError(message)
            head = heads[0]
            vitae.append(
                PlanVita(
                    reference,
                    head,
                    tuple(regests),
                    settings.complexity_overrides.get(reference, settings.complexity),
                )
            )
            sources.append(
                BatchSource(
                    vita=reference, head=head.reference, regests=tuple(r.reference for r in regests)
                )
            )
            source_refs.extend((reference, head.reference, *(r.reference for r in regests)))
        budget = PlanBudget(
            settings.context_tokens,
            settings.prefix_tokens,
            settings.output_tokens,
            settings.earlier_context_tokens,
            settings.batch_size,
        )
        plan = plan_batches(vitae, budget)
        content = BatchPlanContent(
            format="dmw-batch-plan/1",
            budget=BatchBudget(
                context_tokens=budget.context_tokens,
                prefix_tokens=budget.prefix_tokens,
                output_tokens=budget.output_tokens,
                earlier_context_tokens=budget.earlier_context_tokens,
                batch_size=budget.batch_size,
            ),
            units=tuple(
                BatchUnit(
                    unit=u.unit,
                    vitae=tuple(
                        BatchUnitVita(
                            vita=v.vita,
                            head=v.head,
                            regests=v.regests,
                            part=v.part,
                            parts=v.parts,
                            head_role="context",
                        )
                        for v in u.vitae
                    ),
                    depends_on=u.depends_on,
                    estimated_tokens=u.estimated_tokens,
                    reason=u.reason,
                )
                for u in plan.units
            ),
            unplannable=tuple(
                UnplannableVita(vita=v.vita, reason=v.reason) for v in plan.unplannable
            ),
            sources=tuple(sources),
            source_refs=tuple(source_refs),
            scope_digest=scope.scope_digest,
            estimator="chars_div_4@1",
            planner="plan_batches@1",
            parameters=settings,
            plan_digest=plan.digest,
            model=request.versions_used.content_version,
            corpus_version=request.versions_used.corpus_version,
            workflow=request.versions_used.workflow,
        )
        return _artifact("Batch plan", "dmw-batch-plan/1", content.model_dump(mode="json"))

    async def _assemble(self, thread_id: ThreadId, request: ToolTurnRequestedPayload) -> ToolValue:
        value = request.run.inputs["plan"].value
        if not isinstance(value, dict) or not isinstance(value.get("content"), dict):
            message = "plan must be an artifact item"
            raise TypeError(message)
        artifact = ArtifactContent.model_validate(value["content"])
        if artifact.schema_name != "dmw-batch-plan/1":
            message = "plan must have schema dmw-batch-plan/1"
            raise ValueError(message)
        plan = BatchPlanContent.model_validate(artifact.content)
        vita = request.run.parameters.get("vita")
        if not isinstance(vita, str) or vita not in {source.vita for source in plan.sources}:
            message = "vita must name a document in the plan"
            raise ValueError(message)
        if vita in {source.vita for source in plan.unplannable}:
            message = "an unplannable vita cannot be assembled"
            raise ValueError(message)
        required = tuple(
            unit.unit for unit in plan.units if any(v.vita == vita for v in unit.vitae)
        )
        outputs = request.run.inputs["outputs"].value
        if not isinstance(outputs, list):
            message = "outputs must be item_refs labelled with unit ids"
            raise TypeError(message)
        parts: dict[str, PartOutput] = {}
        output_refs: set[str] = set()
        for output in outputs:
            if (
                not isinstance(output, dict)
                or not isinstance(output.get("ref"), str)
                or not isinstance(output.get("label"), str)
            ):
                message = "each output needs its Thread entry ref and unit id as label"
                raise TypeError(message)
            unit = output["label"]
            if unit not in required or unit in parts:
                message = "outputs name distinct required unit ids"
                raise ValueError(message)
            reference = output["ref"]
            if not isinstance(reference, str):
                message = "output ref must be text"
                raise TypeError(message)
            if reference in output_refs:
                message = "each unit needs a distinct output entry"
                raise ValueError(message)
            output_refs.add(reference)
            ref = ThreadEntryRef.parse(reference)
            if ref.thread_id != thread_id:
                message = "part outputs must be in this Thread"
                raise ValueError(message)
            statements = await self._part(ref, vita)
            if statements.model != plan.model:
                message = "part output model must match the plan"
                raise ValueError(message)
            parts[unit] = PartOutput(unit, str(ref), statements.statements)
        assembled = assemble_vita(
            vita, required, [parts[unit] for unit in required if unit in parts]
        )
        manifest = AboxBatchContent(
            format="dmw-abox-batch/1",
            vita=vita,
            plan_digest=plan.plan_digest,
            required_units=required,
            part_outputs=assembled.parts,
            complete=assembled.complete,
            missing_units=assembled.missing_units,
            membership=assembled.membership,
            digest=assembled.digest,
            assembly_tool="assemble_vita_abox@1",
        )
        return _artifact("Assembled vita", "dmw-abox-batch/1", manifest.model_dump(mode="json"))

    async def _part(self, reference: ThreadEntryRef, vita: str) -> InstanceDataSet:
        stored = await self._storage.entries.find(reference.thread_id, reference.entry_number)
        payload = stored.entry().payload if stored else None
        if not isinstance(payload, StepOutputPayload) or not isinstance(
            payload.output, InstanceDataSet
        ):
            message = "part must name checked instance_data"
            raise TypeError(message)
        turn = await self._storage.turns.find(TurnId.parse(payload.turn_id))
        if (
            turn is None
            or turn.thread_id != reference.thread_id
            or turn.state is not TurnState.COMPLETED
            or turn.finished_entry is None
        ):
            message = "part turn must have completed"
            raise ValueError(message)
        finished = await self._storage.entries.find(reference.thread_id, turn.finished_entry)
        result = finished.entry().payload if finished else None
        if (
            not isinstance(result, TurnFinishedPayload)
            or result.outcome is not TurnOutcome.COMPLETED
            or result.output_entry != reference.entry_number
        ):
            message = "part must be the final output, not a replaced draft"
            raise ValueError(message)
        if payload.output.document != vita:
            message = "part output must describe the requested vita"
            raise ValueError(message)
        return payload.output


def _artifact(name: str, schema: str, content: JsonValue) -> ToolValue:
    artifact = ArtifactContent.model_validate(
        {
            "kind": "artifact",
            "name": name,
            "media_type": "application/json",
            "schema": schema,
            "derived_from": [],
            "content": content,
        }
    )
    value: JsonValue = {
        "ref": None,
        "kind": "artifact",
        "content": artifact.model_dump(mode="json", by_alias=True),
    }
    return ToolValue(kind=ValueKind.ITEM, value=value, digest=tool_value_digest(value))
