"""Reviewed plans cannot silently shrink their independently frozen selection."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.public.corpus import CorpusImportRecord
from dmw.content.public.process import BatchPlanContent, SourceScopeSelector, ValueKind
from dmw.kernel.errors import DmwError
from dmw.threads.preparation.step_catalogue.batch_catalogue import PLAN_BATCHES
from dmw.threads.protocol.tool_turns import ToolValue, tool_value_digest
from dmw.threads.services.tool_turns.batch_tools import BatchTools
from tests.threads.batches.test_plan_executor import planned
from tests.threads.batches.test_plan_unit_steps import _corpus
from tests.threads.hub_support import connected
from tests.threads.services.tool_turns.test_batch_tools import _content, _plan

if TYPE_CHECKING:
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


@pytest.mark.parametrize("edit", ["segment", "document", "new_scope"])
async def test_reviewed_plan_covers_its_frozen_selection(processes_world: World, edit: str) -> None:
    # Spec: workflows.md W-14 Legal parts/Review before extraction: every selected
    # non-head segment exactly once after edits. BND02: only a newly frozen smaller
    # selection permits dropping an originally selected document.
    world = processes_world
    _, _, value = await _plan(
        world,
        records=tuple(
            CorpusImportRecord(key=key, text=f"Invented {key}.\n1. First.\n2. Second.")
            for key in ("alpha", "beta")
        ),
    )
    original = BatchPlanContent.model_validate(_content(value))
    selected = original.sources[0]
    assert len(selected.regests) == 2
    if edit == "segment":
        removed = selected.regests[1]
        sources = tuple(
            s.model_copy(update={"regests": s.regests[:1]}) if s == selected else s
            for s in original.sources
        )
        units = tuple(
            u.model_copy(
                update={
                    "vitae": tuple(
                        v.model_copy(
                            update={"regests": tuple(r for r in v.regests if r != removed)}
                        )
                        for v in u.vitae
                    )
                }
            )
            for u in original.units
        )
    else:
        sources = original.sources[1:]
        units = tuple(
            u.model_copy(update={"vitae": kept})
            for u in original.units
            if (kept := tuple(v for v in u.vitae if v.vita != selected.vita))
        )
    candidate = original.model_copy(update={"sources": sources, "units": units})
    if edit == "new_scope":
        frozen = await world.threads.source_inputs.freeze(
            SourceScopeSelector.model_validate(
                {
                    "kind": "source_scope",
                    "version": 1,
                    "scope": {"documents": [s.vita for s in sources]},
                }
            ),
            world.bindings.model_copy(update={"content_version": original.model}),
        )
        candidate = candidate.model_copy(
            update={
                "scope_digest": frozen.scope_digest,
                "source_refs": tuple(ref for s in sources for ref in (s.vita, s.head, *s.regests)),
            }
        )
    async with connected(world) as socket:
        if edit == "new_scope":
            batch = await planned(world, plan=candidate)
            assert batch.plan is not None
            assert batch.plan.sources == sources
        else:
            # planned recomputes the edited canonical digest and merges the artifact:
            # rejection must be at admission, not artifact parsing or child execution.
            with pytest.raises(DmwError) as caught:
                await planned(world, plan=candidate)
            assert caught.value.code.identifier == "invalid_value"
        assert not socket.of_type("turn.start")


async def test_large_plan_and_scope_forms_preserve_the_frozen_digest(
    processes_world: World,
) -> None:
    # Spec: BND02/S1: list-declaration caps must not limit valid corpus-selected plans;
    # freezing the same pinned document set has the same digest, independent of scope form.
    world = processes_world
    loaded, request, _ = await _plan(world)
    # B's 5000-reference list bound is a constant captured by its validated type.
    # Use the smallest real corpus beyond it; call the real built-in adapter directly
    # so artifact transport limits do not obscure the admission regression.
    await _corpus(world, *((f"doc-{n}", "Head.\n1. Text.") for n in range(5001)))
    bindings = world.bindings.model_copy(
        update={"content_version": request.versions_used.content_version}
    )
    frozen = await world.threads.source_inputs.freeze(
        SourceScopeSelector.model_validate(
            {"kind": "source_scope", "version": 1, "scope": {"corpus": "bound"}}
        ),
        bindings,
    )
    value = frozen.model_dump(mode="json")
    run = request.run.model_copy(
        update={
            "inputs": {
                "units": ToolValue(
                    kind=ValueKind.TEXT_UNITS, value=value, digest=tool_value_digest(value)
                )
            },
            "parameters": {**request.run.parameters, "batch_size": 3},
        }
    )
    request = request.model_copy(
        update={
            "run": run,
            "versions_used": request.versions_used.model_copy(
                update={"corpus_version": bindings.corpus_version}
            ),
        }
    )
    output = (
        await BatchTools(world.content, world.threads.storage, world.threads.source_inputs).run(
            PLAN_BATCHES, loaded.thread.thread_id, request
        )
    )["plan"]
    plan = BatchPlanContent.model_validate(_content(output))
    batch = await planned(world, plan=plan)
    assert batch.unit_count == 1667
    documents = tuple(s.vita for s in plan.sources)
    for selected, baseline in ((documents, frozen), (documents[:-1], None)):
        original = baseline
        if original is None:
            original = await world.threads.source_inputs.freeze(
                SourceScopeSelector.model_validate(
                    {"kind": "source_scope", "version": 1, "scope": {"documents": selected}}
                ),
                bindings,
            )
        rebound = await world.threads.source_inputs.freeze(
            SourceScopeSelector.for_documents(selected), bindings
        )
        assert rebound.unit_count == len(selected)
        assert rebound.scope_digest == original.scope_digest
