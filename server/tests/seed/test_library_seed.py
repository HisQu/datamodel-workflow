"""The DMW library seed (`server/seed/library`, ADR-0021, PG-5) and the process shapes on
every seed.

The library holds only generic process items, the base process shapes and questions, and
bindings that declare it a library; its items read project data only by role and pin each
other exactly; its files are canonical and pinned; its history replays the versions
saved runs name. The library's process shapes find no violation in any seed's process
graph, a project's checked together with the library it pins (process-governance.md A3,
PS-1 to PS-12), so every seed can pin the library.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.domain.project_items import ProcessItemVersion
from dmw.content.process.bindings import ModuleKind, ProjectBindings
from dmw.content.process.graph.item_classes import PROCESS_ITEM_KINDS
from dmw.content.process.graph.process_graph import (
    LibraryGraphInput,
    ProcessGraphInput,
    process_graph,
)
from dmw.content.process.graph.vocabulary import DMWP
from dmw.content.process.selectors import item_selectors_of
from dmw.content.process.skills import BundledArtifact, SkillContent
from dmw.content.process.step_inputs import SelectorSource
from dmw.content.process.steps import StepContent
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.public.process import BINDINGS_SCHEMA, ArtifactContent, FloatingItemSelector
from dmw.data import build_check_engine
from dmw.kernel.checks import (
    CheckRequest,
    FindingSeverity,
    InferenceMode,
    RdfGraphSource,
    ShapesCheck,
)
from dmw.kernel.ids import CollectionId, ProjectId, UserId
from dmw.kernel.instance_iris import InstanceIris
from dmw.kernel.refs import CollectionVersionRef, GitObjectId
from dmw.seeding import read_process_seed
from tests.content.conftest import settings_for
from tests.seed.annual_reports_files import loaded_items

if TYPE_CHECKING:
    from tests.seed.seed_files import SeedItem

SEEDS: Final = Path(__file__).resolve().parents[2] / "seed"
LIBRARY: Final = SEEDS / "library"
SHAPES: Final = LIBRARY / "items" / "shapes" / "dmw-process-shapes.ttl"
GENERIC_KINDS: Final = frozenset(
    {
        ProjectItemKind.WORKFLOW,
        ProjectItemKind.STEP,
        ProjectItemKind.PROMPT,
        ProjectItemKind.TOOL,
        ProjectItemKind.SKILL,
        ProjectItemKind.ARTIFACT,
        ProjectItemKind.SHAPES,
        ProjectItemKind.COMPETENCY_QUESTION,
    }
)
IRIS: Final = InstanceIris("http://dmw.test/id")
CURATOR: Final = UserId.generate()


def _versions(*layers: Path) -> tuple[ProcessItemVersion, ...]:
    return tuple(
        item.version
        for item in loaded_items(*layers)
        if isinstance(item.version, ProcessItemVersion) and item.kind in PROCESS_ITEM_KINDS
    )


def _library_items() -> tuple[SeedItem, ...]:
    return loaded_items(LIBRARY / "items")


def test_the_library_holds_generic_items_and_declares_itself_a_library() -> None:
    items = _library_items()
    seed = read_process_seed(LIBRARY)

    assert {item.kind for item in items} <= GENERIC_KINDS
    bindings = [
        ProjectBindings.model_validate(item.version.content.content)
        for item in items
        if isinstance(item.version, ProcessItemVersion)
        and isinstance(item.version.content, ArtifactContent)
        and item.version.content.schema_name == BINDINGS_SCHEMA
    ]
    assert [binding.module for binding in bindings] == [ModuleKind.LIBRARY]
    assert seed.history, "the versions saved runs of other projects name"


def test_library_items_read_project_data_only_by_role() -> None:
    floating: list[str] = []
    for item in _library_items():
        if not isinstance(item.version, ProcessItemVersion):
            continue
        content = item.version.content
        if isinstance(content, StepContent):
            sources = {
                **getattr(content.definition, "placeholders", {}),
                **getattr(content.definition, "inputs", {}),
            }
            floating.extend(
                f"{item.path.name}: {name}"
                for name, source in sources.items()
                if isinstance(source, SelectorSource)
                for named in item_selectors_of(source.selector)
                if isinstance(named, FloatingItemSelector)
            )
        elif isinstance(content, SkillContent):
            floating.extend(
                f"{item.path.name}: {bundled.path}"
                for bundled in content.files
                if isinstance(bundled, BundledArtifact)
                and isinstance(bundled.artifact, FloatingItemSelector)
            )

    assert floating == []


def test_the_library_files_are_canonical_and_pinned_to_each_other() -> None:
    completed = subprocess.run(  # noqa: S603 - the interpreter running the tests, a checked-in script
        [sys.executable, str(LIBRARY / "repin.py"), "--check"],
        capture_output=True,
        text=True,
        check=False,
    )

    assert completed.returncode == 0, completed.stdout + completed.stderr


def _graph(versions: tuple[ProcessItemVersion, ...], *, pins_library: bool) -> bytes:
    kinds = {kind: frozenset({CURATOR}) for kind in PROCESS_ITEM_KINDS}
    library = LibraryGraphInput(
        project_id=ProjectId.generate(),
        content_version=CollectionVersionRef(CollectionId.generate(), GitObjectId("b" * 40)),
        versions=_versions(LIBRARY / "items"),
        curators=kinds,
    )
    return process_graph(
        ProcessGraphInput(
            content_version=CollectionVersionRef(CollectionId.generate(), GitObjectId("a" * 40)),
            project_id=ProjectId.generate(),
            versions=versions,
            curators=kinds,
            libraries=(library,) if pins_library else (),
        ),
        IRIS,
    )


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


@pytest.mark.asyncio
@pytest.mark.parametrize("seed", sorted(SEED_GRAPHS))
async def test_the_library_process_shapes_find_no_violation_in_a_seed(
    tmp_path: Path, seed: str
) -> None:
    layers, pins_library = SEED_GRAPHS[seed]
    graph = _graph(_versions(*layers), pins_library=pins_library)
    shapes = RdfGraphSource(name="DMW process shapes", turtle=SHAPES.read_bytes())
    engine = build_check_engine(settings_for(tmp_path).data.checks)
    engine.start()
    try:
        report = await engine.run_checks(
            CheckRequest(
                model=(RdfGraphSource(name="dmw-process@1", turtle=DMWP.turtle),),
                data=(RdfGraphSource(name="process graph", turtle=graph),),
                shapes_checks=(ShapesCheck("DMW process shapes", shapes, InferenceMode.NONE),),
                competency_question_checks=(),
                run_consistency_checks=False,
            )
        )
    finally:
        await engine.stop()
    (result,) = report.results
    violations = [
        f"{finding.message} {finding.focus}"
        for finding in result.findings
        if finding.severity is FindingSeverity.VIOLATION
    ]
    assert violations == []
