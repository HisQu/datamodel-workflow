"""Plan-unit dependencies, frozen context and deterministic vita manifests (W-15)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.public.process import AboxBatchContent
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import SegmentRef, ThreadEntryRef
from dmw.threads.batches.domain.states import BatchItemEvent, BatchItemState
from dmw.threads.batches.persistence.items import StoredProblem
from dmw.threads.domain.settings import ThreadBindings
from dmw.threads.domain.turn_entries import InstanceDataSet
from dmw.threads.extraction_planning.assembly import PartOutput, assemble_vita
from dmw.threads.preparation.earlier_results import read_context

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.threads.batches.persistence.batches import BatchRecord
    from dmw.threads.batches.persistence.items import BatchItemRecord
    from dmw.threads.batches.persistence.storage import BatchStorage
    from dmw.threads.services.dependencies import ServiceContext


class PlanExecution:
    def __init__(self, context: ServiceContext, storage: BatchStorage) -> None:
        self._context = context
        self._storage = storage

    async def final_output(self, item: BatchItemRecord) -> tuple[str, InstanceDataSet] | None:
        if item.thread_id is None:
            return None
        loaded = await self._context.runner.load(item.thread_id)
        outputs = [
            part
            for part in loaded.view.outputs.values()
            if isinstance(part.structured, InstanceDataSet)
        ]
        if not outputs:
            return None
        final = max(outputs, key=lambda output: output.entry)
        output = final.structured
        if not isinstance(output, InstanceDataSet):
            return None
        entry = next(entry for entry in loaded.path if entry.number == final.entry)
        return str(ThreadEntryRef.parse(f"{entry.thread_id}#{entry.number}")), output

    async def bindings(self, batch: BatchRecord, item: BatchItemRecord) -> ThreadBindings | None:
        unit = item.plan_unit
        if unit is None:
            return ThreadBindings(
                content_version=batch.content_version,
                corpus_version=batch.corpus_version,
                subject=item.unit,
            )
        plan = batch.plan
        if plan is None:
            raise DmwError(ErrorCode.INTERNAL_ERROR, "A plan unit has no plan.")
        predecessors = {
            other.plan_unit.unit: other
            for other in await self._storage.items.all_of(batch.batch_id)
            if other.plan_unit is not None
        }
        references: list[str] = []
        for dependency in unit.depends_on:
            predecessor = predecessors[dependency]
            if predecessor.state is not BatchItemState.DONE:
                return None
            output = await self.final_output(predecessor)
            if output is None:
                await self.fail(
                    item,
                    "predecessor_failed",
                    "A completed predecessor has no final instance-data output.",
                )
                return None
            references.append(output[0])
        rendered = await read_context(self._context.storage, references)
        if len(rendered) / 4 > plan.budget.earlier_context_tokens:
            await self.fail(
                item,
                "context_over_budget",
                "Earlier results exceed the plan's context allowance. Revise the plan explicitly.",
            )
            return None
        selection = tuple(ref for vita in unit.vitae for ref in (vita.head, *vita.regests))
        return ThreadBindings(
            content_version=plan.model,
            corpus_version=plan.corpus_version or batch.corpus_version,
            subject=selection[0],
            selection=selection,
            context_outputs=tuple(references),
        )

    async def fail(self, item: BatchItemRecord, code: str, detail: str) -> None:
        failed = await self._storage.items.transition(
            item,
            BatchItemEvent.FAIL,
            now=self._context.now(),
            changes={
                "problem": StoredProblem(code=code, detail=detail, step_key=None).model_dump(
                    mode="python"
                ),
                "finished_at": self._context.now(),
            },
        )
        if failed is not None:
            await self._storage.batches.note_item_finished(
                item.key.batch_id, failed=True, now=self._context.now()
            )

    async def ready(self, batch: BatchRecord) -> list[BatchItemRecord]:
        items = await self._storage.items.all_of(batch.batch_id)
        by_unit = {item.plan_unit.unit: item for item in items if item.plan_unit is not None}
        pending = [item for item in items if item.state is BatchItemState.PENDING]
        ready = [
            item
            for item in pending
            if item.plan_unit is None
            or all(
                by_unit[dependency].state is BatchItemState.DONE
                for dependency in item.plan_unit.depends_on
            )
        ]
        # Propagate failure only once independent work and human reviews have finished.
        if not ready and not any(
            item.state in {BatchItemState.RUNNING, BatchItemState.WAITING_FOR_HUMAN}
            for item in items
        ):
            for item in pending:
                if item.plan_unit is not None and any(
                    by_unit[dependency].state in {BatchItemState.FAILED, BatchItemState.CANCELLED}
                    for dependency in item.plan_unit.depends_on
                ):
                    await self.fail(item, "predecessor_failed", "A required predecessor failed.")
        return ready

    async def assemble(self, batch: BatchRecord) -> BatchRecord | None:
        plan = batch.plan
        if plan is None:
            return batch
        items = await self._storage.items.all_of(batch.batch_id)
        outputs: dict[str, tuple[str, InstanceDataSet]] = {}
        for item in items:
            if item.plan_unit is not None and item.state is BatchItemState.DONE:
                output = await self.final_output(item)
                if output is not None:
                    outputs[item.plan_unit.unit] = output
        manifests: list[AboxBatchContent] = []
        for source in plan.sources:
            required = tuple(
                unit.unit
                for unit in plan.units
                if any(vita.vita == source.vita for vita in unit.vitae)
            )
            if not required:
                continue
            assembled = assemble_vita(source.vita, required, _parts(source.vita, required, outputs))
            manifests.append(
                AboxBatchContent(
                    format="dmw-abox-batch/1",
                    vita=source.vita,
                    plan_digest=plan.plan_digest,
                    required_units=required,
                    part_outputs=assembled.parts,
                    complete=assembled.complete,
                    missing_units=assembled.missing_units,
                    membership=assembled.membership,
                    digest=assembled.digest,
                    assembly_tool="assemble_vita_abox@1",
                )
            )
        if tuple(manifests) != batch.assemblies:
            return await self._storage.batches.update(
                batch,
                {"assemblies": [manifest.model_dump(mode="python") for manifest in manifests]},
                now=self._context.now(),
            )
        return batch


def _parts(
    vita: str, required: Sequence[str], outputs: dict[str, tuple[str, InstanceDataSet]]
) -> list[PartOutput]:
    parts: list[PartOutput] = []
    for unit in required:
        found = outputs.get(unit)
        if found is None:
            continue
        reference, output = found
        # Grouped output membership is evidence-based, never graph reachability.
        statements = tuple(
            statement
            for statement in output.statements
            if any(
                str(SegmentRef.parse(span.segment).document) == vita for span in statement.evidence
            )
        )
        parts.append(PartOutput(unit, reference, statements))
    return parts
