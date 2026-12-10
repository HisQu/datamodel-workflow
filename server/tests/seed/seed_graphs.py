"""Every seed's process graph input, as a project holding the seed's items has it.

The library seed test, the historical-shapes test, the wiring tests and the declaration
round trip all build the same graphs from the same seed layers; this module is their one
place.
"""

from __future__ import annotations

from pathlib import Path
from typing import Final

from dmw.content.domain.project_items import ProcessItemVersion
from dmw.content.process.datatypes.type_model import core_types
from dmw.content.process.graph.item_classes import PROCESS_ITEM_KINDS
from dmw.content.process.graph.process_graph import (
    GraphUse,
    LibraryGraphInput,
    ProcessGraphInput,
    for_use,
    process_graph,
)
from dmw.content.process.graph.resource_triples import (
    RESOURCE_KINDS,
    DescribedResource,
    described_resource,
)
from dmw.kernel.ids import CollectionId, ProjectId, UserId
from dmw.kernel.instance_iris import InstanceIris
from dmw.kernel.refs import CollectionVersionRef, GitObjectId
from dmw.threads.preparation.step_catalogue.catalogue import ThreadsStepCatalogue
from tests.seed.annual_reports_files import loaded_items

BUILTIN_TOOLS: Final = ThreadsStepCatalogue().listing().builtin_tools
"""The tools the server ships, which the process graph describes (V22)."""
SEEDS: Final = Path(__file__).resolve().parents[2] / "seed"
LIBRARY: Final = SEEDS / "library"
IRIS: Final = InstanceIris("http://dmw.test/id")
CURATOR: Final = UserId.generate()
SEED_GRAPHS: Final = {
    "library": ((LIBRARY / "items",), False),
    "processes": ((SEEDS / "processes" / "items",), True),
    "annual-reports": (
        (SEEDS / "annual-reports" / "items", SEEDS / "annual-reports" / "prepared"),
        True,
    ),
    "text-corpus": ((SEEDS / "text-corpus" / "items",), True),
    "rg": ((SEEDS / "rg" / "items", SEEDS / "rg" / "rg-derived" / "items"), True),
}
"""Each seed's item layers, and whether its project pins the library."""


def process_versions(*layers: Path) -> tuple[ProcessItemVersion, ...]:
    """The process item versions the layers hold."""
    return tuple(
        item.version
        for item in loaded_items(*layers)
        if isinstance(item.version, ProcessItemVersion) and item.kind in PROCESS_ITEM_KINDS
    )


def _resources(*layers: Path) -> tuple[DescribedResource, ...]:
    """The ontology modules, shapes, questions, examples and rules the graph describes (Q08)."""
    return tuple(
        described_resource(item.version.reference, item.kind, item.path.read_bytes())
        for item in loaded_items(*layers)
        if item.kind in RESOURCE_KINDS
    )


def graph_input(*layers: Path, pins_library: bool) -> ProcessGraphInput:
    """A seed's process graph input, as a project holding `layers` has it."""
    kinds = {kind: frozenset({CURATOR}) for kind in PROCESS_ITEM_KINDS}
    library = LibraryGraphInput(
        project_id=ProjectId.generate(),
        content_version=CollectionVersionRef(CollectionId.generate(), GitObjectId("b" * 40)),
        versions=process_versions(LIBRARY / "items"),
        curators=kinds,
        resources=_resources(LIBRARY / "items"),
    )
    return ProcessGraphInput(
        content_version=CollectionVersionRef(CollectionId.generate(), GitObjectId("a" * 40)),
        project_id=ProjectId.generate(),
        versions=process_versions(*layers),
        types=core_types(),
        curators=kinds,
        libraries=(library,) if pins_library else (),
        builtin_tools=BUILTIN_TOOLS,
        resources=_resources(*layers),
    )


def checks_graph(*layers: Path, pins_library: bool) -> bytes:
    """The graph the process checks read."""
    checked = for_use(graph_input(*layers, pins_library=pins_library), GraphUse.CHECKS)
    return process_graph(checked, IRIS)
