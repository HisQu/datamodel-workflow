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
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import TurnId
from dmw.kernel.refs import SegmentPath, SegmentRef, ThreadEntryRef, VersionRef
from dmw.threads.domain.lifecycles import TurnState
from dmw.threads.domain.turn_entries import InstanceDataSet, StepOutputPayload, TurnFinishedPayload
from dmw.threads.extraction_planning.assembly import PartOutput, assemble_vita
from dmw.threads.extraction_planning.currency import vita_parts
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
    from dmw.threads.services.tool_turns.batch_steps import BatchSteps


class BatchTools:
    def __init__(
        self, content: ContentModule, storage: ThreadsStorage, sources: SourceInputs
    ) -> None:
        self._content = content
        self._storage = storage
        self._sources = sources
        self._units: BatchSteps | None = None

    def connect(self, steps: BatchSteps) -> None:
        """Connected once the batch runs are built: parts from a Run's sub-Runs (E4)."""
        self._units = steps

    async def run(
        self, tool: BuiltinToolRef, thread_id: ThreadId, request: ToolTurnRequestedPayload
    ) -> dict[str, ToolValue]:
        try:
            if tool == PLAN_BATCHES:
                return {"plan": await self._plan(request)}
            return await self._assemble(thread_id, request)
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
        _require_at_most(settings.maximum_vitae, len(references))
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
            format=plan.format,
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

    async def _assemble(
        self, thread_id: ThreadId, request: ToolTurnRequestedPayload
    ) -> dict[str, ToolValue]:
        value = request.run.inputs["plan"].value
        if not isinstance(value, dict) or not isinstance(value.get("content"), dict):
            message = "plan must be an artifact item"
            raise TypeError(message)
        artifact = ArtifactContent.model_validate(value["content"])
        if artifact.schema_name != "dmw-batch-plan/1":
            message = "plan must have schema dmw-batch-plan/1"
            raise ValueError(message)
        plan = BatchPlanContent.model_validate(artifact.content)
        vita = _vita(plan, request.run.parameters.get("vita"))
        required = tuple(
            unit.unit for unit in plan.units if any(v.vita == vita for v in unit.vitae)
        )
        named = _named_parts(request.run.inputs["outputs"].value, required)
        parts: dict[str, PartOutput] = {}
        units: dict[str, ThreadEntryRef] = {}
        for unit, ref in named.items():
            if ref.thread_id == thread_id:
                statements = await self._part(ref, vita)
                if statements.model != plan.model:
                    message = "part output model must match the plan"
                    raise ValueError(message)
                parts[unit] = PartOutput(unit, str(ref), statements.statements)
            else:
                units[unit] = ref
        stale: frozenset[str] = frozenset()
        if units:
            # Parts from this Run's sub-Runs (E4): each must be its unit's current final
            # output, made from current earlier parts; a stale part counts as missing.
            run = await self._steps().run_units(
                thread_id, plan.plan_digest, {ref.thread_id for ref in units.values()}
            )
            stale = run.stale({unit: str(ref) for unit, ref in named.items()})
            current = {
                unit: run.current[unit]
                for unit in units
                if unit not in stale and unit in run.current
            }
            if any(output.model != plan.model for _, output in current.values()):
                message = "part output model must match the plan"
                raise ValueError(message)
            parts.update({part.unit: part for part in vita_parts(vita, required, current)})
            parts = {unit: part for unit, part in parts.items() if unit not in stale}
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
            stale_units=tuple(unit for unit in required if unit in stale),
        )
        abox: JsonValue = InstanceDataSet(
            output_kind="instance_data",
            document=vita,
            model=plan.model,
            statements=assembled.statements,
        ).model_dump(mode="json", exclude={"output_kind"})
        return {
            "assembly": _artifact(
                "Assembled vita", "dmw-abox-batch/1", manifest.model_dump(mode="json")
            ),
            "abox": ToolValue(
                kind=ValueKind.INSTANCE_DATA, value=abox, digest=tool_value_digest(abox)
            ),
        }

    def _steps(self) -> BatchSteps:
        if self._units is None:
            raise DmwError(ErrorCode.TOOL_RUNTIME_UNAVAILABLE, "Batch runs are not connected.")
        return self._units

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


def _require_at_most(maximum: int, selected: int) -> None:
    """A plan capped at `maximum` vitae refuses a larger selection before it reads any
    document, so no unit of it ever runs (E4); 0 is no cap."""
    if maximum and selected > maximum:
        vitae = "vita" if maximum == 1 else "vitae"
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            f"This Workflow plans at most {maximum} {vitae} per Run, and the selection holds "
            f"{selected}. Select fewer, and start another Run for the rest.",
            details={"parameter": "maximum_vitae", "maximum": maximum, "selected": selected},
        )


def _vita(plan: BatchPlanContent, chosen: object) -> str:
    """The vita to assemble: the one named, or the plan's only plannable one."""
    unplannable = {source.vita for source in plan.unplannable}
    plannable = [source.vita for source in plan.sources if source.vita not in unplannable]
    if chosen in {None, ""} and len(plannable) == 1:
        return plannable[0]
    if not isinstance(chosen, str) or chosen not in {source.vita for source in plan.sources}:
        message = "vita must name a document in the plan, unless the plan has only one"
        raise ValueError(message)
    if chosen in unplannable:
        message = "an unplannable vita cannot be assembled"
        raise ValueError(message)
    return chosen


def _named_parts(outputs: object, required: tuple[str, ...]) -> dict[str, ThreadEntryRef]:
    """Each required unit's part output as the step names it: item_refs labelled with
    unit ids, distinct units and distinct entries."""
    if not isinstance(outputs, list):
        message = "outputs must be item_refs labelled with unit ids"
        raise TypeError(message)
    named: dict[str, ThreadEntryRef] = {}
    for output in outputs:
        if (
            not isinstance(output, dict)
            or not isinstance(output.get("ref"), str)
            or not isinstance(output.get("label"), str)
        ):
            message = "each output needs its Thread entry ref and unit id as label"
            raise TypeError(message)
        unit, reference = str(output["label"]), str(output["ref"])
        if unit not in required or unit in named:
            message = "outputs name distinct required unit ids"
            raise ValueError(message)
        ref = ThreadEntryRef.parse(reference)
        if ref in named.values():
            message = "each unit needs a distinct output entry"
            raise ValueError(message)
        named[unit] = ref
    return named
