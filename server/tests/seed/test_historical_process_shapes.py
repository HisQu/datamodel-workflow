"""A project that still pins an older library version keeps its process check results when the
process graph states ontology modules, shapes graphs, competency questions, few-shot examples
and derivation rules too (audit Q08; user space). The library's history records every version
of its process shapes a project may pin; each runs, with the inference its header names, over
the graph the checks read of the RG seed, with and without those five kinds, and finds the
same; the readers' graph states them. Seed data only."""

from __future__ import annotations

import json
from dataclasses import replace
from functools import cache
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.graph.process_graph import GraphUse, for_use, process_graph
from dmw.content.process.graph.vocabulary import DMWP, PROCESS_VOCABULARY_VERSION
from dmw.content.project.rdf_item_files import read_rdf_item_header
from dmw.data import build_check_engine
from dmw.kernel.checks import CheckRequest, InferenceMode, RdfGraphSource, ShapesCheck
from tests.content.conftest import settings_for
from tests.seed.test_library_seed import IRIS, LIBRARY, SEED_GRAPHS, graph_input

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

PROCESS_SHAPES_ITEM: Final = "01a158ff-b22c-7065-9593-fedc1bdcf4b9"
"""The library's process shapes item, whose recorded versions a pinning project checks with."""


@cache
def _recorded_shapes() -> tuple[tuple[str, bytes], ...]:
    """Each version of the process shapes the library's history records, by where it is."""
    found: list[tuple[str, bytes]] = []
    for path in sorted((LIBRARY / "history").glob("*.json")):
        record = json.loads(path.read_text(encoding="utf-8"))
        for number, change_set in enumerate(record["change_sets"]):
            found.extend(
                (f"{path.name} change set {number}", item["file"].encode())
                for item in change_set["items"]
                if item.get("item_id") == PROCESS_SHAPES_ITEM and "file" in item
            )
    return tuple(found)


def test_the_history_records_the_versions_this_guards() -> None:
    # Four versions when written (10 Dec): the create in 03 and the replaces in 05 and 08.
    assert len(_recorded_shapes()) >= 4


@pytest.mark.asyncio
@pytest.mark.parametrize(("where", "shapes"), _recorded_shapes(), ids=lambda value: str(value)[:40])
async def test_a_recorded_version_finds_the_same_with_the_new_kinds(
    tmp_path: Path, where: str, shapes: bytes
) -> None:
    layers, pins_library = SEED_GRAPHS["rg"]
    full = graph_input(*layers, pins_library=pins_library)
    assert full.resources, "the RG seed holds modules, shapes, questions or examples"
    without = replace(
        full,
        resources=(),
        libraries=tuple(replace(library, resources=()) for library in full.libraries),
    )
    shapes_graph = f"<{DMWP.term('ShapesGraph').value}>"
    assert shapes_graph in process_graph(for_use(full, GraphUse.READERS), IRIS).decode()
    check = ShapesCheck(
        "recorded",
        RdfGraphSource(name="recorded", turtle=shapes),
        read_rdf_item_header(shapes).inference or InferenceMode.NONE,
    )
    engine = build_check_engine(settings_for(tmp_path).data.checks)
    engine.start()
    try:
        results = [
            await engine.run_checks(
                CheckRequest(
                    model=(RdfGraphSource(name=PROCESS_VOCABULARY_VERSION, turtle=DMWP.turtle),),
                    data=(RdfGraphSource(name="process graph", turtle=process_graph(graph, IRIS)),),
                    shapes_checks=(check,),
                    competency_question_checks=(),
                    run_consistency_checks=False,
                )
            )
            for graph in (for_use(full, GraphUse.CHECKS), without)
        ]
    finally:
        await engine.stop()
    with_kinds, without_kinds = (set(_findings(report.results)) for report in results)
    assert (sorted(with_kinds - without_kinds), sorted(without_kinds - with_kinds)) == ([], []), (
        where
    )


def _findings(results: object) -> Iterator[tuple[str, str, str, str | None]]:
    for result in results:  # type: ignore[attr-defined]
        yield result.check_id, result.status.value, "", None
        for finding in sorted(
            result.findings, key=lambda found: (found.message, found.focus or "")
        ):
            yield result.check_id, finding.severity.value, finding.message, finding.focus
