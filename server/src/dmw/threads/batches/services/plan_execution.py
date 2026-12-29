"""Plan-unit dependencies, frozen context and deterministic vita manifests (W-15), and
which unit outputs are current (E4)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.public.process import AboxBatchContent
from dmw.data import assemble_vita
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import ThreadEntryRef
from dmw.threads.batches.domain.observation import ItemProblem
from dmw.threads.batches.domain.source import unit_bindings
from dmw.threads.batches.domain.states import BatchItemEvent, BatchItemState
from dmw.threads.domain.settings import ThreadBindings
from dmw.threads.domain.turn_entries import InstanceDataSet
from dmw.threads.extraction_planning.currency import vita_parts
from dmw.threads.services.tool_turns.batch_steps import UnitParts

if TYPE_CHECKING:
    from dmw.kernel.ids import BatchId, ThreadId
    from dmw.threads.batches.persistence.batches import BatchRecord
    from dmw.threads.batches.persistence.items import BatchItemRecord
    from dmw.threads.batches.persistence.storage import BatchStorage
    from dmw.threads.preparation.earlier_results import EarlierResults
    from dmw.threads.services.dependencies import ServiceContext
    from dmw.threads.services.turns.runner_parts import LoadedThread


class PlanExecution:
    def __init__(
        self, context: ServiceContext, storage: BatchStorage, earlier_results: EarlierResults
    ) -> None:
        self._earlier_results = earlier_results
        self._context = context
        self._storage = storage

    async def final_output(self, item: BatchItemRecord) -> tuple[str, InstanceDataSet] | None:
        if item.thread_id is None:
            return None
        return _final_output(await self._context.runner.load(item.thread_id))

    async def run_units(
        self, run_thread: ThreadId, plan_digest: str, unit_threads: set[ThreadId]
    ) -> UnitParts:
        """The units of the one batch a step of `run_thread` ran for the plan, as they are
        now. Every Thread named must be a unit's current sub-Run of that batch; a part from
        another Run, plan or attempt is refused."""
        batches: set[BatchId] = set()
        for thread in unit_threads:
            item = await self._storage.items.find_by_thread(thread)
            if item is None:
                raise _foreign_part()
            batches.add(item.key.batch_id)
        batch = await self._storage.batches.find(batches.pop()) if len(batches) == 1 else None
        if (
            batch is None
            or batch.parent is None
            or batch.parent.thread_id != str(run_thread)
            or batch.plan_digest != plan_digest
        ):
            raise _foreign_part()
        return await self.unit_outputs(batch)

    async def unit_outputs(self, batch: BatchRecord) -> UnitParts:
        """Every plan unit's final output now, whatever its item's state, and the
        earlier-part outputs frozen into its run: a reviewed part changed after its unit
        finished counts as changed (E4)."""
        current: dict[str, tuple[str, InstanceDataSet]] = {}
        made_from: dict[str, tuple[str, ...]] = {}
        for item in await self._storage.items.all_of(batch.batch_id):
            if item.plan_unit is None or item.thread_id is None:
                continue
            loaded = await self._context.runner.load(item.thread_id)
            found = _final_output(loaded)
            if found is not None:
                current[item.plan_unit.unit] = found
            made_from[item.plan_unit.unit] = tuple(loaded.view.bindings.context_outputs)
        plan = batch.plan
        depends_on = {unit.unit: unit.depends_on for unit in plan.units} if plan else {}
        return UnitParts(current=current, made_from=made_from, depends_on=depends_on)

    async def bindings(self, batch: BatchRecord, item: BatchItemRecord) -> ThreadBindings | None:
        """What the item's child Thread binds; a plan unit's earlier parts are read for the
        batch's starter, who starts and hosts it."""
        unit = item.plan_unit
        if unit is None:
            return unit_bindings(batch.content_version, batch.corpus_version, item.unit)
        plan = batch.plan
        if plan is None:
            raise DmwError(ErrorCode.INTERNAL_ERROR, "A plan unit has no plan.")
        predecessors = {
            other.plan_unit.unit: other
            for other in await self._storage.items.all_of(batch.batch_id)
            if other.plan_unit is not None
        }
        earlier = [predecessors[dependency] for dependency in unit.depends_on]
        await self._earlier_results.admit(
            [part.thread_id for part in earlier if part.thread_id is not None],
            project_id=batch.project_id,
            reader=batch.created_by,
        )
        references: list[str] = []
        for predecessor in earlier:
            if predecessor.state is not BatchItemState.DONE:
                return None
            output = await self.final_output(predecessor)
            if output is None:
                await self.fail(
                    item,
                    DmwError(
                        ErrorCode.PREDECESSOR_FAILED,
                        "A completed predecessor has no final instance-data output.",
                    ),
                )
                return None
            references.append(output[0])
        rendered = await self._earlier_results.text(
            references, project_id=batch.project_id, reader=batch.created_by
        )
        if len(rendered) / 4 > plan.budget.earlier_context_tokens:
            await self.fail(
                item,
                DmwError(
                    ErrorCode.CONTEXT_LIMIT_EXCEEDED,
                    "Earlier results exceed the plan's context allowance. Revise the plan "
                    "explicitly.",
                ),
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

    async def fail(self, item: BatchItemRecord, error: DmwError) -> None:
        failed = await self._storage.items.transition(
            item,
            BatchItemEvent.FAIL,
            now=self._context.now(),
            changes={
                "problem": ItemProblem.of(error).model_dump(mode="python"),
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
                    await self.fail(
                        item,
                        DmwError(ErrorCode.PREDECESSOR_FAILED, "A required predecessor failed."),
                    )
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
            assembled = assemble_vita(
                source.vita, required, vita_parts(source.vita, required, outputs)
            )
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


def _final_output(loaded: LoadedThread) -> tuple[str, InstanceDataSet] | None:
    """The latest instance-data output on a unit Thread's path, a review's result included,
    with its entry."""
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


def _foreign_part() -> DmwError:
    return DmwError(
        ErrorCode.OUTPUT_INVALID,
        "Each part must be a unit's sub-Run of the batch this Run's step ran for the plan.",
        details={"input": "outputs"},
    )
