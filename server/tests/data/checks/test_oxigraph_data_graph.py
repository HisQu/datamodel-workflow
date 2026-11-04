"""The Oxigraph data graph pySHACL validates (check-engines.md SE-1, guards on
`pyshacl_oxigraph`): writing a validation result reads none of the checked graph, and the
graph's truth value is whether its store holds a triple. Fictional vocabularies only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest
from rdflib import Graph, Literal, URIRef

from dmw.data import CheckLimits, EmbeddedCheckEngine
from dmw.data.checks.shacl.oxigraph_dataset import CheckedDefaultGraph, checked_oxigraph_dataset
from dmw.kernel.checks import (
    CheckRequest,
    CheckStatus,
    InferenceMode,
    RdfGraphSource,
    ReasoningProfile,
    ShapesCheck,
)
from dmw.kernel.config import ShaclEngineName

if TYPE_CHECKING:
    from collections.abc import Mapping

LIMITS: Final = CheckLimits(
    maximum_input_triples=1_000,
    maximum_inferred_triples=10_000,
    maximum_run_seconds=60,
    maximum_query_solutions=1_000,
    maximum_findings_per_check=100,
    maximum_checks_per_run=1_000,
)
LABEL_REQUIRED: Final = ShapesCheck(
    check_id="label-required",
    shapes=RdfGraphSource(
        name="label-required",
        turtle=b"""
@prefix ex: <https://fictional.example/model#> .
@prefix sh: <http://www.w3.org/ns/shacl#> .
ex:LabelRequired a sh:NodeShape ;
    sh:targetClass ex:Item ;
    sh:property [ sh:path ex:label ; sh:minCount 1 ; sh:message "An item needs a label." ] .
""",
    ),
    inference=InferenceMode.NONE,
)


def _unlabelled_items(count: int) -> RdfGraphSource:
    items = "\n".join(f"ex:item{number} a ex:Item ." for number in range(count))
    return RdfGraphSource(
        name="items",
        turtle=f"@prefix ex: <https://fictional.example/model#> .\n{items}\n".encode(),
    )


async def _findings_and_counts(items: int, counted: list[int]) -> tuple[int, int]:
    """The findings of a run on `items` unlabelled items, and how often it counted the
    checked graph."""
    counted.clear()
    engine = EmbeddedCheckEngine(
        LIMITS,
        shacl_engine=ShaclEngineName.PYSHACL_OXIGRAPH,
        reasoning_profile=ReasoningProfile.OWL_2_RL,
        maximum_concurrent_runs=1,
    )
    engine.start()
    try:
        report = await engine.run_checks(
            CheckRequest(
                model=(_unlabelled_items(items),),
                data=(),
                shapes_checks=(LABEL_REQUIRED,),
                competency_question_checks=(),
                run_consistency_checks=False,
            )
        )
    finally:
        await engine.stop()
    (result,) = report.results
    assert result.status is CheckStatus.FAILED
    return len(result.findings), len(counted)


@pytest.mark.asyncio
async def test_writing_a_result_reads_none_of_the_checked_graph(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """pySHACL asks the data graph's truth value for every result it writes; a count of the
    whole graph each time made a check's cost grow with its findings times the graph's size
    (the DMW library's history replay, 4 Nov 2026)."""
    counted: list[int] = []
    count = CheckedDefaultGraph.__len__

    def counting(graph: CheckedDefaultGraph, context: Graph | None = None) -> int:
        counted.append(1)
        return count(graph, context)

    monkeypatch.setattr(CheckedDefaultGraph, "__len__", counting)

    one = await _findings_and_counts(1, counted)
    fifty = await _findings_and_counts(50, counted)

    assert (one[0], fifty[0]) == (1, 50)
    assert fifty[1] == one[1]


def _one_triple() -> Graph:
    graph = Graph()
    graph.add((URIRef("urn:fictional:s"), URIRef("urn:fictional:p"), Literal("o")))
    return graph


@pytest.mark.parametrize(
    ("checked", "context", "holds_a_triple"),
    [
        (Graph(), {}, False),
        (_one_triple(), {}, True),
        (Graph(), {"urn:fictional:context": _one_triple()}, True),
    ],
    ids=["empty", "a checked triple", "a context triple only"],
)
def test_the_checked_graph_is_true_when_its_store_holds_a_triple(
    *, checked: Graph, context: Mapping[str, Graph], holds_a_triple: bool
) -> None:
    """As `len()` answers it, which counts every graph of the store: pySHACL names a
    result's focus node in the data graph when it is true, else in the shapes graph."""
    assert bool(checked_oxigraph_dataset(checked, context, {})) is holds_a_triple
