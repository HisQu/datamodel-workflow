"""The cases both sides run: a graph to reason over, split as DMW's check request splits it
into model and data. Real inputs come from the server's seeds; fixtures have known answers.

The RG case is rebuilt the way PERF-3 rebuilt the RG project's model request, from the
seed's items: the project's ontology modules and DMW's terms vocabulary are the model.
Context graphs (the historians' taxonomy, the change context) are never reasoned over, in
DMW's engine or here (checks.md TA-2). The seed's `main` is the one checked in; it holds
fewer triples than the main PERF-3 measured (see the research note).
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Final

from dmw.kernel.checks import RdfGraphSource
from dmw.kernel.dmw_terms import DMW_TERMS_TURTLE, DMW_TERMS_VOCABULARY_NAME

from dmw_check_ab.fixtures import FIXTURES, Fixture, fixture_by_id

if TYPE_CHECKING:
    from collections.abc import Callable

SERVER: Final = Path(__file__).resolve().parents[3] / "server"
SEEDS: Final = SERVER / "seed"
RG_MODULES: Final = SEEDS / "rg" / "rg-derived" / "items" / "ontology-modules"
RG_TAXONOMY: Final = SEEDS / "rg" / "rg-derived" / "items" / "artifacts" / "historians-taxonomy.md"
LIBRARY_ITEMS: Final = SEEDS / "library" / "items"

RG_MODEL: Final = "rg-model"
RG_MODEL_WITH_TAXONOMY: Final = "rg-model-with-taxonomy"
LIBRARY_PROCESS_GRAPH: Final = "library-process-graph"
FIXED_ID: Final = "01a15a5d-dedb-72da-86b8-d01cdeab41f2"
"""One fictional ID for the project, collection and curators, so that every process builds the
same process graph."""

_TURTLE_FENCE: Final = re.compile(
    r"^(?P<fence>`{3,}|~{3,})[ \t]*turtle[ \t]*\r?\n(?P<turtle>.*?)^(?P=fence)[ \t]*\r?$",
    re.MULTILINE | re.DOTALL,
)
"""The fenced `turtle` block a vocabulary artifact holds (`vocabulary_turtle`'s rule)."""


@dataclass(frozen=True, slots=True)
class Case:
    case_id: str
    description: str
    model: tuple[RdfGraphSource, ...]
    data: tuple[RdfGraphSource, ...]
    fixture: Fixture | None = None
    """The known answers, for a fictional fixture."""

    @property
    def sources(self) -> tuple[RdfGraphSource, ...]:
        return (*self.model, *self.data)


def real_case_ids() -> tuple[str, ...]:
    return (RG_MODEL, RG_MODEL_WITH_TAXONOMY, LIBRARY_PROCESS_GRAPH)


def measured_case_ids() -> tuple[str, ...]:
    """The cases whose cost the report tabulates and whose DMW time is split into steps:
    the real inputs and the closure-heavy fixtures."""
    return (
        *real_case_ids(),
        *(f.fixture_id for f in FIXTURES if f.fixture_id.startswith("closure-")),
    )


def case_ids() -> tuple[str, ...]:
    return (*real_case_ids(), *(fixture.fixture_id for fixture in FIXTURES))


def build_case(case_id: str) -> Case:
    builders: dict[str, Callable[[], Case]] = {
        RG_MODEL: _rg_model,
        RG_MODEL_WITH_TAXONOMY: _rg_model_with_taxonomy,
        LIBRARY_PROCESS_GRAPH: _library_process_graph,
    }
    builder = builders.get(case_id)
    return builder() if builder is not None else fixture_case(fixture_by_id(case_id))


def fixture_case(fixture: Fixture) -> Case:
    return Case(
        case_id=fixture.fixture_id,
        description=fixture.description,
        model=(RdfGraphSource(name=fixture.fixture_id, turtle=fixture.turtle.encode()),),
        data=(),
        fixture=fixture,
    )


def _rg_model_sources() -> tuple[RdfGraphSource, ...]:
    modules = tuple(
        RdfGraphSource(name=path.name, turtle=path.read_bytes())
        for path in sorted(RG_MODULES.glob("*.ttl"))
    )
    return (*modules, RdfGraphSource(name=DMW_TERMS_VOCABULARY_NAME, turtle=DMW_TERMS_TURTLE))


def _rg_model() -> Case:
    return Case(
        RG_MODEL,
        "The RG project's model as its check request holds it: six ontology modules and "
        "DMW's terms vocabulary (the seed's main).",
        _rg_model_sources(),
        (),
    )


def _rg_model_with_taxonomy() -> Case:
    """The model with the historians' taxonomy as data: a larger, real graph. In a check run
    the taxonomy is a context graph and is not reasoned over; here it only gives the
    reasoners more to do."""
    found = _TURTLE_FENCE.search(RG_TAXONOMY.read_text(encoding="utf-8"))
    if found is None:
        message = f"{RG_TAXONOMY} holds no fenced turtle block."
        raise ValueError(message)
    return Case(
        RG_MODEL_WITH_TAXONOMY,
        "The RG model plus the historians' taxonomy as data (a stress input: in a check run "
        "the taxonomy is context and is not reasoned over).",
        _rg_model_sources(),
        (RdfGraphSource(name="historians taxonomy", turtle=found.group("turtle").encode()),),
    )


def _library_process_graph() -> Case:
    """The DMW library's items as the process graph (D-11), as the library seed test builds
    it, with DMW's process vocabulary as the model."""
    if str(SERVER) not in sys.path:
        sys.path.insert(0, str(SERVER))
    from dmw.content.process.graph.item_classes import PROCESS_ITEM_KINDS  # noqa: PLC0415
    from dmw.content.process.graph.process_graph import (  # noqa: PLC0415
        ProcessGraphInput,
        process_graph,
    )
    from dmw.content.process.graph.vocabulary import DMWP  # noqa: PLC0415
    from dmw.content.public.process import core_types  # noqa: PLC0415
    from dmw.content.public.project import ProcessItemVersion  # noqa: PLC0415
    from dmw.kernel.ids import CollectionId, ProjectId, UserId  # noqa: PLC0415
    from dmw.kernel.instance_iris import InstanceIris  # noqa: PLC0415
    from dmw.kernel.refs import CollectionVersionRef, GitObjectId  # noqa: PLC0415
    from tests.seed.annual_reports_files import loaded_items  # noqa: PLC0415

    versions = tuple(
        item.version
        for item in loaded_items(LIBRARY_ITEMS)
        if isinstance(item.version, ProcessItemVersion) and item.kind in PROCESS_ITEM_KINDS
    )
    curators = {kind: frozenset({UserId.parse(FIXED_ID)}) for kind in PROCESS_ITEM_KINDS}
    graph = process_graph(
        ProcessGraphInput(
            content_version=CollectionVersionRef(
                CollectionId.parse(FIXED_ID), GitObjectId("a" * 40)
            ),
            project_id=ProjectId.parse(FIXED_ID),
            versions=versions,
            types=core_types(),
            curators=curators,
            libraries=(),
        ),
        InstanceIris("http://dmw.test/id"),
    )
    return Case(
        LIBRARY_PROCESS_GRAPH,
        "The DMW library's items as a process graph, with DMW's process vocabulary as the model.",
        (RdfGraphSource(name="dmw-process vocabulary", turtle=DMWP.turtle),),
        (RdfGraphSource(name="process graph", turtle=graph),),
    )
