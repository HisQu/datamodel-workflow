"""The base process shapes and questions of the seed's library part on the item lifecycle
(PS-7, PS-8, PCQ-4, PCQ-9): pins follow it, a deprecated item says why and what replaces
it, and a withdrawn item's results are listed for re-review. Each on a passing and a
failing fictional case, through the real request builder and check engine."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pyoxigraph
import pytest

from dmw.content.process.artifacts import ArtifactContent
from dmw.content.process.lifecycle import ItemLifecycle, LifecycleState
from dmw.content.project.competency_question_files import parse_competency_question
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.kernel.checks import CheckStatus
from tests.content.process.graph.process_shape_cases import (
    IRIS,
    LIBRARY,
    fictional_prompt,
    findings_of,
    graph_of,
    new_version,
    report_on,
    result_of,
    seed_versions,
    step_pinning,
)

if TYPE_CHECKING:
    from dmw.kernel.config import DmwSettings


@pytest.mark.asyncio
async def test_ps7_pins_follow_the_lifecycle(settings: DmwSettings) -> None:
    replacement = fictional_prompt("Asks for entities.")
    deprecated = fictional_prompt(
        "Asked for entities.",
        ItemLifecycle(
            state=LifecycleState.DEPRECATED,
            reason="Fictional: split in two.",
            replaced_by=str(replacement.reference.item_id),
        ),
    )
    touched_step = step_pinning(deprecated)
    untouched_step = step_pinning(deprecated)
    graph = graph_of([replacement, deprecated, touched_step, untouched_step])
    report = await report_on(settings, graph, touched=[touched_step], questions=("pcq-4",))
    assert findings_of(report, "PS-7", touched_step) == ["violation"]
    assert findings_of(report, "PS-7", untouched_step) == ["warning"]
    assert findings_of(report, "PS-8", deprecated) == []
    migrations = result_of(report, "pcq-4")
    assert migrations.status is CheckStatus.NOT_CHECKED
    assert migrations.solution_count == 2


@pytest.mark.asyncio
async def test_ps8_a_deprecated_item_says_why_and_what_replaces_it(settings: DmwSettings) -> None:
    silent = fictional_prompt("Asked for entities.", ItemLifecycle(state=LifecycleState.DEPRECATED))
    explicit = fictional_prompt(
        "Asked for places.",
        ItemLifecycle(state=LifecycleState.DEPRECATED, reason="Fictional.", replaced_by="none"),
    )
    report = await report_on(settings, graph_of([silent, explicit]))
    assert findings_of(report, "PS-8", silent) == ["violation"]
    assert findings_of(report, "PS-8", explicit) == []


@pytest.mark.asyncio
async def test_ps7_flags_a_pin_of_a_withdrawn_item(settings: DmwSettings) -> None:
    withdrawn = fictional_prompt(
        "Asked for entities.",
        ItemLifecycle(state=LifecycleState.WITHDRAWN, reason="Fictional: it is unsafe."),
    )
    step = step_pinning(withdrawn)
    report = await report_on(settings, graph_of([withdrawn, step]), touched=[step])
    assert findings_of(report, "PS-7", step) == ["violation"]


@pytest.mark.asyncio
async def test_pcq9_lists_the_results_of_a_withdrawn_item_for_re_review(
    settings: DmwSettings,
) -> None:
    tool = next(v for v in seed_versions() if v.kind is ProjectItemKind.TOOL)
    withdrawn = new_version(
        tool.content.model_copy(
            update={
                "lifecycle": ItemLifecycle(
                    state=LifecycleState.WITHDRAWN, reason="Fictional: it writes wrong maps."
                )
            }
        ),
        item_id=tool.reference.item_id,
    )
    made_from_it = new_version(
        ArtifactContent.model_validate(
            {
                "kind": "artifact",
                "name": "Fictional map",
                "media_type": "text/markdown",
                "schema": "markdown",
                "derived_from": [str(tool.reference)],
                "content": "# Map\n",
                "description": "A map the withdrawn tool made.",
            }
        )
    )
    untouched = fictional_prompt("Asks for entities.")
    graph = graph_of([withdrawn, made_from_it, untouched, step_pinning(untouched)])
    report = await report_on(settings, graph, questions=("pcq-9",))
    assert result_of(report, "pcq-9").solution_count == 1

    store = pyoxigraph.Store()
    store.load(graph, pyoxigraph.RdfFormat.N_TRIPLES)
    question = parse_competency_question(
        (LIBRARY / "competency-questions" / "pcq-9-results-of-withdrawn-items.json").read_bytes()
    ).content
    assert question.sparql is not None
    rows = [
        (row["result"].value, row["withdrawn"].value, row["reason"].value)
        for row in store.query(question.sparql, use_default_graph_as_union=True)  # type: ignore[union-attr]
    ]
    assert rows == [
        (
            IRIS.item(made_from_it.reference.item_id).value,
            IRIS.item(tool.reference.item_id).value,
            "Fictional: it writes wrong maps.",
        )
    ]
