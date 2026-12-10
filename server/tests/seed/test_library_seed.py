"""The DMW library seed (`server/seed/library`, ADR-0021, PG-5) and the process shapes on
every seed.

The library holds only generic process items, the base process shapes and questions, and
bindings that declare it a library and name the starters a new project copies; its items
read project data only by role and pin each other exactly; its files are canonical and
pinned; its history replays the versions saved runs name. The library's process shapes
find no violation in any seed's process graph, a project's checked together with the
library it pins (process-governance.md A3, PS-1 to PS-12), so every seed can pin the
library.
"""

from __future__ import annotations

import json
from dataclasses import fields
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.domain.project_items import ProcessItemVersion
from dmw.content.process.bindings import ModuleKind, ProjectBindings
from dmw.content.process.datatypes.type_model import core_types
from dmw.content.process.definition_files import (
    DefinitionLimits,
    parse_definition,
    serialise_definition,
)
from dmw.content.process.definition_values import RoleItemSelector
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
from dmw.content.process.graph.vocabulary import DMWP, PROCESS_VOCABULARY_VERSION
from dmw.content.process.selectors import item_selectors_of
from dmw.content.process.skills import BundledArtifact, SkillContent
from dmw.content.process.step_inputs import SelectorSource
from dmw.content.process.steps import StepContent
from dmw.content.process.workflows import WorkflowContent
from dmw.content.project.check_requests import CheckedItemFile, GraphChecks, version_checks
from dmw.content.project.item_contents import CheckedGraph
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.public.process import BINDINGS_SCHEMA, ArtifactContent, FloatingItemSelector
from dmw.content.public.project import read_item_file
from dmw.data import build_check_engine
from dmw.kernel.checks import (
    CheckKind,
    CheckRequest,
    CheckStatus,
    FindingSeverity,
    RdfGraphSource,
)
from dmw.kernel.ids import CollectionId, ItemId, ProjectId, UserId
from dmw.kernel.instance_iris import InstanceIris
from dmw.kernel.json_forms.readable import readable_json_bytes
from dmw.kernel.refs import CollectionVersionRef, GitObjectId
from dmw.seeding import read_process_seed
from dmw.seeding.process_seed import git_blob_id
from dmw.threads.preparation.step_catalogue.catalogue import ThreadsStepCatalogue
from tests.content.conftest import settings_for
from tests.seed.annual_reports_files import loaded_items
from tests.seed.seed_files import declared_item_id, run_seed_tool

if TYPE_CHECKING:
    from collections.abc import Iterator

    from dmw.content.process.definition_values import ItemSelector
    from tests.seed.seed_files import SeedItem

BUILTIN_TOOLS: Final = ThreadsStepCatalogue().listing().builtin_tools
"""The tools the server ships, which the process graph describes (V22)."""
SEEDS: Final = Path(__file__).resolve().parents[2] / "seed"
LIBRARY: Final = SEEDS / "library"
RG_SEED: Final = SEEDS / "rg"
BASICS: Final = {
    "accept_results": "Accept the knowledge data",
    "edit_item": "Edit an item",
    "keep_memory": "Keep a memory",
    "review_memories": "Review memories",
}
"""The Workflows every version of the DMW library ships, by purpose (ADR-0037 D3)."""
ENTRY_POINTS: Final = {
    **BASICS,
    "draft_questions": "Draft competency questions",
    "change_process": "Improve this process",
    "import_upstream": "Import pinned upstream files",
}
"""Every Workflow the web app finds by its purpose: the basics, the one a modelling Thread
forks into at its reviewed annotations (D-05), the one "Ask the agent" starts (F37), and the
one "Check for a new version" on the Data model page starts (3 Dec)."""
SHAPES: Final = (
    LIBRARY / "items" / "shapes" / "dmw-process-shapes.ttl",
    LIBRARY / "items" / "shapes" / "dmw-process-cardinalities.ttl",
)
"""The library's `graph: process` shapes: the process shapes and the exporter's."""
QUESTIONS: Final = LIBRARY / "items" / "competency-questions"
TEST_DATA: Final = LIBRARY / "items" / "few-shot-examples"
ASKED_ON_DEMAND: Final = frozenset({"pcq-9-results-of-withdrawn-items"})
"""PG-4's question with no expected result: the re-review list every process check run counts
(process-governance.md, "Re-review"), never checked."""
CONVERTER_RULES: Final = (
    SEEDS.parents[1] / "tools" / "text-corpus" / "dmw_text_corpus" / "default_rules.json"
)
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
        # The process test data its questions are asked over (X-05).
        ProjectItemKind.FEW_SHOT_EXAMPLE,
    }
)
IRIS: Final = InstanceIris("http://dmw.test/id")
CURATOR: Final = UserId.generate()
UNLIMITED: Final = DefinitionLimits(*(10**9 for _ in fields(DefinitionLimits)))
REWRITTEN_TODAY: Final = {
    f"01a17d13-e68d-74dd-9105-{suffix}": (
        "history/16 recorded it before Workflow inputs said what they accept (760e0102f, "
        "27 Oct); today's server writes it in the new form, so no replay builds this version"
    )
    for suffix in (
        "66113a0dc4c8@a1338e48dbf8de14a38206c35da37217bb72403f",  # Edit an item
        "661253d469cb@bd49c29838f29f94163fcfd1d83922ca95386aac",  # Keep a memory
        "661365e150cf@2c6f316ed5420db180b744d831726cbd3db59444",  # Review memories
    )
}
"""Versions the history records that a replay no longer builds, each with why: a ratchet
baseline (AGENTS.md `ratchet-baselines`), which only shrinks."""


def _versions(*layers: Path) -> tuple[ProcessItemVersion, ...]:
    return tuple(
        item.version
        for item in loaded_items(*layers)
        if isinstance(item.version, ProcessItemVersion) and item.kind in PROCESS_ITEM_KINDS
    )


def _library_items() -> tuple[SeedItem, ...]:
    return loaded_items(LIBRARY / "items")


def _library_bindings(items: tuple[SeedItem, ...]) -> list[ProjectBindings]:
    return [
        ProjectBindings.model_validate(item.version.content.content)
        for item in items
        if isinstance(item.version, ProcessItemVersion)
        and isinstance(item.version.content, ArtifactContent)
        and item.version.content.schema_name == BINDINGS_SCHEMA
    ]


def _step_item_selectors(items: tuple[SeedItem, ...]) -> Iterator[tuple[str, ItemSelector]]:
    """Each item selector of a step's inputs and placeholders, after `<file>: <name>`."""
    for item in items:
        if isinstance(item.version, ProcessItemVersion) and isinstance(
            content := item.version.content, StepContent
        ):
            sources = {
                **getattr(content.definition, "placeholders", {}),
                **getattr(content.definition, "inputs", {}),
            }
            for name, source in sources.items():
                if isinstance(source, SelectorSource):
                    for named in item_selectors_of(source.selector):
                        yield f"{item.path.name}: {name}", named


def test_the_library_holds_generic_items_and_declares_itself_a_library() -> None:
    items = _library_items()
    seed = read_process_seed(LIBRARY)

    assert {item.kind for item in items} <= GENERIC_KINDS
    assert [binding.module for binding in _library_bindings(items)] == [ModuleKind.LIBRARY]
    assert seed.history, "the versions saved runs of other projects name"


def test_the_history_builds_every_definition_version_items_holds() -> None:
    # Spec: a fresh install builds every library version a release shipped, so a saved run
    # recorded on any earlier release imports (PG-5; README `history/`). The history builds
    # each version `items/` holds before an edit moves `items/` past it, so no version
    # leaves the seed with its edit: `dmw-seed-history` records an edit. A replay builds a
    # recorded version only if today's server writes its file back byte for byte.
    seed = read_process_seed(LIBRARY)
    recorded = {
        (item.item_id, git_blob_id(content)): content
        for history in seed.history
        for change_set in history.change_sets
        for items in (change_set.items, *(revision.items for revision in change_set.revisions))
        for item in items
        if item.file is not None and _is_definition(content := item.file.encode())
    }
    rewritten = {key for key, content in recorded.items() if _canonical(content) != content}
    built = recorded.keys() - rewritten

    unrecorded = sorted(
        item.path.relative_to(LIBRARY).as_posix()
        for item in seed.items
        if item.stored_as_written and (str(item.file.item_id), item.blob) not in built
    )

    assert unrecorded == [], "run `uv run dmw-seed-history --seed seed/library` (from server/)"
    assert {f"{item_id}@{version}" for item_id, version in rewritten} == set(REWRITTEN_TODAY)


def _is_definition(content: bytes) -> bool:
    return read_item_file(content).content.item_kind.is_process_definition


def _canonical(content: bytes) -> bytes:
    stored = parse_definition(content)
    return serialise_definition(stored.item_id, stored.content, UNLIMITED)


def test_every_version_carries_the_basics_and_nothing_of_one_domain() -> None:
    # Spec: ADR-0037 D3 and D4: the shipped library always holds "Edit an item", "Keep a
    # memory", "Review memories" and "Ingest text documents"; RG's items live in the RG
    # project itself (F63), and the DMW library's next version retires them.
    seed = read_process_seed(LIBRARY)
    rg = read_process_seed(RG_SEED, without_saved_runs=True)
    workflows = [
        item.version.content
        for item in _library_items()
        if isinstance(item.version, ProcessItemVersion)
        and isinstance(item.version.content, WorkflowContent)
    ]
    purposes = {workflow.purpose.value: workflow.name for workflow in workflows if workflow.purpose}
    retired = {retired.item_id for retired in seed.retired}

    assert purposes == ENTRY_POINTS
    assert "Ingest text documents" in {workflow.name for workflow in workflows}
    assert {str(item.file.item_id) for item in seed.items}.isdisjoint(retired)
    # "Render the regests" and render_regests left RG's seed with the framed page (test_rg_seed.py).
    assert {getattr(item.file.content, "name", None) for item in rg.items} >= {
        "Update the source",
        "convert_rg_source",
    }


def test_each_starter_is_a_library_artifact_for_a_role_its_steps_read() -> None:
    # Spec: F16, ADR-0021: a project created with the library pinned copies each starter and
    # binds the role to the copy, so "Ingest text documents" runs on its first click.
    items = _library_items()
    (bindings,) = _library_bindings(items)
    artifacts = {
        str(item.version.reference.item_id): item.version.content
        for item in items
        if isinstance(item.version, ProcessItemVersion)
        and isinstance(item.version.content, ArtifactContent)
    }
    roles_read = {
        named.role
        for _, named in _step_item_selectors(items)
        if isinstance(named, RoleItemSelector)
    }

    assert set(bindings.starters) == {"segmentation_rules"}
    assert set(bindings.starters) <= roles_read
    for target in bindings.starters.values():
        assert str(target) in artifacts
    rules = artifacts[str(bindings.starters["segmentation_rules"])]
    assert rules.schema_name == "dmw-text-segmentation/1"
    assert rules.content == json.loads(CONVERTER_RULES.read_text(encoding="utf-8"))


def test_library_items_read_project_data_only_by_role() -> None:
    items = _library_items()
    floating = [
        shown
        for shown, named in _step_item_selectors(items)
        if isinstance(named, FloatingItemSelector)
    ]
    for item in items:
        if not isinstance(item.version, ProcessItemVersion):
            continue
        content = item.version.content
        if isinstance(content, SkillContent):
            floating.extend(
                f"{item.path.name}: {bundled.path}"
                for bundled in content.files
                if isinstance(bundled, BundledArtifact)
                and isinstance(bundled.artifact, FloatingItemSelector)
            )

    assert floating == []


def _resources(*layers: Path) -> tuple[DescribedResource, ...]:
    """The ontology modules, shapes, questions, examples and rules the graph describes (Q08)."""
    return tuple(
        described_resource(item.version.reference, item.kind, item.path.read_bytes())
        for item in loaded_items(*layers)
        if item.kind in RESOURCE_KINDS
    )


def _graph(*layers: Path, pins_library: bool) -> bytes:
    """The graph the process checks read."""
    checked = for_use(graph_input(*layers, pins_library=pins_library), GraphUse.CHECKS)
    return process_graph(checked, IRIS)


def graph_input(*layers: Path, pins_library: bool) -> ProcessGraphInput:
    """A seed's process graph input, as a project holding `layers` has it."""
    kinds = {kind: frozenset({CURATOR}) for kind in PROCESS_ITEM_KINDS}
    library = LibraryGraphInput(
        project_id=ProjectId.generate(),
        content_version=CollectionVersionRef(CollectionId.generate(), GitObjectId("b" * 40)),
        versions=_versions(LIBRARY / "items"),
        curators=kinds,
        resources=_resources(LIBRARY / "items"),
    )
    return ProcessGraphInput(
        content_version=CollectionVersionRef(CollectionId.generate(), GitObjectId("a" * 40)),
        project_id=ProjectId.generate(),
        versions=_versions(*layers),
        types=core_types(),
        curators=kinds,
        libraries=(library,) if pins_library else (),
        builtin_tools=BUILTIN_TOOLS,
        resources=_resources(*layers),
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


def _process_checks() -> GraphChecks:
    """The library's process shapes, questions and test data, as DMW builds a version's checks
    (`version_checks`): a question takes the test data it names along (X-05). Check IDs are
    the file names."""
    files = (
        *((ProjectItemKind.SHAPES, path) for path in SHAPES),
        *((ProjectItemKind.COMPETENCY_QUESTION, path) for path in QUESTIONS.glob("*.json")),
        *((ProjectItemKind.FEW_SHOT_EXAMPLE, path) for path in TEST_DATA.glob("*.json")),
    )
    return version_checks(
        CheckedItemFile(
            kind=kind,
            item_id=ItemId.parse(declared_item_id(path.read_bytes())),
            reference=path.stem,
            content=path.read_bytes(),
        )
        for kind, path in files
    ).graph_checks(CheckedGraph.PROCESS)


@pytest.mark.asyncio
@pytest.mark.parametrize("seed", sorted(SEED_GRAPHS))
async def test_the_library_process_checks_pass_on_every_seed(tmp_path: Path, seed: str) -> None:
    # Spec: PG-3, PG-4: the base shapes and the exporter's pass on each seed's process graph,
    # on its OWL 2 RL closure (F72); each question with test data gives its expected answer on
    # that data, which conforms to the same shapes (X-05), whichever project asks; H-01: a
    # question asked on demand, with no expected answer, runs and is not checked.
    layers, pins_library = SEED_GRAPHS[seed]
    graph = _graph(*layers, pins_library=pins_library)
    checks = _process_checks()
    engine = build_check_engine(settings_for(tmp_path).data.checks)
    engine.start()
    try:
        report = await engine.run_checks(
            CheckRequest(
                model=(RdfGraphSource(name=PROCESS_VOCABULARY_VERSION, turtle=DMWP.turtle),),
                data=(RdfGraphSource(name="process graph", turtle=graph),),
                shapes_checks=checks.shapes_checks,
                competency_question_checks=checks.competency_question_checks,
                run_consistency_checks=False,
                test_data_checks=checks.test_data_checks,
            )
        )
    finally:
        await engine.stop()
    violations = [
        f"{result.check_id}: {finding.message} {finding.focus}"
        for result in report.results
        for finding in result.findings
        if finding.severity is FindingSeverity.VIOLATION
    ]
    failed = [
        f"{result.check_id}: {result.summary}"
        for result in report.results
        if result.status is not CheckStatus.PASSED and result.check_id not in ASKED_ON_DEMAND
    ]
    asked = {
        result.check_id: result.status
        for result in report.results
        if result.check_id in ASKED_ON_DEMAND
    }
    assert violations == []
    assert failed == []
    assert asked == dict.fromkeys(ASKED_ON_DEMAND, CheckStatus.NOT_CHECKED)
    assert [result.check_id for result in report.results if result.kind is CheckKind.TEST_DATA] == [
        "process-test-data"
    ]


@pytest.mark.asyncio
async def test_the_re_review_report_lists_a_result_of_a_withdrawn_item_in_the_test_data(
    tmp_path: Path,
) -> None:
    # Spec: PG-4 "Re-review": PCQ-9 stays a report that every process check run counts on the
    # project's own graph, so the library's question names no test data. Asked as a test over
    # that test data, its text lists the gazetteer made from the withdrawn draft, with the reason.
    (report,) = ASKED_ON_DEMAND
    (test_data,) = TEST_DATA.glob("process-test-data.json")
    question = json.loads((QUESTIONS / f"{report}.json").read_bytes())
    question["test_data"] = declared_item_id(test_data.read_bytes())
    item = "<https://dmw.example.org/items/01a2c4a0-5e1d-7a00-8000-0000000000{}>"
    question["expected_result"] = {
        "kind": "solutions",
        "rows": [
            [
                item.format("06"),
                item.format("0b"),
                '"Its spellings came from an unchecked transcription."',
            ]
        ],
        "variables": ["result", "withdrawn", "reason"],
    }
    checks = version_checks(
        (
            CheckedItemFile(
                kind=ProjectItemKind.COMPETENCY_QUESTION,
                item_id=ItemId.parse(question["item_id"]),
                reference=report,
                content=readable_json_bytes(question),
            ),
            CheckedItemFile(
                kind=ProjectItemKind.FEW_SHOT_EXAMPLE,
                item_id=ItemId.parse(question["test_data"]),
                reference=test_data.stem,
                content=test_data.read_bytes(),
            ),
        )
    ).graph_checks(CheckedGraph.PROCESS)
    engine = build_check_engine(settings_for(tmp_path).data.checks)
    engine.start()
    try:
        report_run = await engine.run_checks(
            CheckRequest(
                model=(RdfGraphSource(name=PROCESS_VOCABULARY_VERSION, turtle=DMWP.turtle),),
                data=(),
                shapes_checks=(),
                competency_question_checks=checks.competency_question_checks,
                run_consistency_checks=False,
                test_data_checks=checks.test_data_checks,
            )
        )
    finally:
        await engine.stop()

    assert {result.check_id: result.status for result in report_run.results} == {
        report: CheckStatus.PASSED,
        test_data.stem: CheckStatus.PASSED,
    }


def test_select_eligible_examples_passes_the_named_pool_on_and_filters_nothing(
    tmp_path: Path,
) -> None:
    """Spec: workflow-design-proposal.md 0.4 `eligible`; DMW's orchestrator, 2 Nov: which
    examples are eligible is decided once, where each source scope resolves (ExampleEligibility,
    V-7: tests/threads/frozen_scopes/test_retired_examples.py shows what it drops). The tool
    passes every unit of the pool its parameter names on, in order, as one item reference each,
    and nothing of the other pools."""
    digest = "sha256:" + "0" * 64
    modelling = [{"unit": ref, "text": "x", "text_sha256": digest} for ref in ("b@2", "a@1")]
    abox = [{"unit": "c@3", "text": "x", "text_sha256": digest}]
    request = {
        "inputs": {"modelling_examples": modelling, "abox_examples": abox},
        "parameters": {"pool": "modelling"},
    }

    written = run_seed_tool("select-eligible-examples.mjs", request, tmp_path, LIBRARY / "items")

    assert written == {
        "candidates": [
            {"ref": "b@2", "score": 0, "refers_to": "item"},
            {"ref": "a@1", "score": 0, "refers_to": "item"},
        ]
    }
