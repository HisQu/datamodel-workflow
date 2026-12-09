"""The DMW process ontology's published few-shot examples (ontology-examples, the orchestrator's
brief of 8 Dec 2026): they are what DMW's own writers write, they conform to the process shapes
the same release publishes, and the design competency questions answer as they expect on them.
Fictional data only."""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest
from rdflib import Graph

from dmw.content.process.graph.vocabulary import DMWP, PROCESS_VOCABULARY_VERSION
from dmw.content.project.check_requests import CheckedItemFile, version_checks
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.rdf.terms import n_triples_line
from dmw.data.module import build_check_engine
from dmw.kernel.checks import (
    CheckKind,
    CheckRequest,
    CheckStatus,
    FindingSeverity,
    RdfGraphSource,
)
from dmw.kernel.config import load_settings
from dmw.kernel.ids import ItemId
from tests.seed.dmw_process_ontology_examples import (
    EXAMPLES,
    HEADERS,
    SEED,
    WRITERS,
    released_parts,
)
from tests.seed.seed_files import declared_item_id

if TYPE_CHECKING:
    from collections.abc import Callable

PROCESS_SHAPES: Final = (
    Path(__file__).resolve().parents[2] / "seed/library/items/shapes/dmw-process-shapes.ttl",
    Path(__file__).resolve().parents[2] / "seed/library/items/shapes/dmw-process-cardinalities.ttl",
)
QUESTIONS: Final = SEED / "items" / "competency-questions"


def _stored(name: str) -> str:
    return str(json.loads((EXAMPLES / name).read_bytes())["output_turtle"])


@pytest.mark.parametrize("name", sorted(WRITERS))
def test_each_published_example_is_what_dmw_writes(name: str) -> None:
    """Hand-written examples drifted from the writers and failed the published shapes (8 Dec).
    A stored example states exactly the triples its writer writes for the fictional inputs,
    under a header naming the dmw-process version it follows;
    `python -m tests.seed.dmw_process_ontology_examples` writes them again."""
    text = _stored(name)
    stored, written = set(Graph().parse(data=text, format="turtle")), set(WRITERS[name]())

    assert stored - written == set()
    assert written - stored == set()
    assert text.startswith(HEADERS[name])


def _item(kind: ProjectItemKind, path: Path) -> CheckedItemFile:
    content = path.read_bytes()
    item_id = ItemId.parse(declared_item_id(content))
    return CheckedItemFile(kind=kind, item_id=item_id, reference=str(item_id), content=content)


def _shipped_file() -> tuple[RdfGraphSource, ...]:
    return (RdfGraphSource(name=PROCESS_VOCABULARY_VERSION, turtle=DMWP.turtle),)


def _released_modules() -> tuple[RdfGraphSource, ...]:
    parts = released_parts()
    return tuple(
        RdfGraphSource(name=name, turtle="\n".join(map(n_triples_line, triples)).encode())
        for name, triples in (
            ("core", parts.core),
            *((module.name, module.triples) for module in parts.modules),
        )
    )


@pytest.mark.parametrize("model", [_shipped_file, _released_modules])
@pytest.mark.asyncio
async def test_the_examples_conform_to_the_process_shapes_and_answer_the_questions(
    model: Callable[[], tuple[RdfGraphSource, ...]],
) -> None:
    """A reviewer who loads the examples with the shapes of the same release sees no violation
    under the OWL 2 RL closure, and each design competency question gets its expected answer;
    the checks are built from the item files as DMW builds a version's checks. This holds for
    the file the server ships and for the core and platform module a release of it writes."""
    checks = version_checks(
        (
            *(_item(ProjectItemKind.SHAPES, path) for path in PROCESS_SHAPES),
            *(_item(ProjectItemKind.FEW_SHOT_EXAMPLE, path) for path in EXAMPLES.glob("*.json")),
            *(
                _item(ProjectItemKind.COMPETENCY_QUESTION, path)
                for path in QUESTIONS.glob("*.json")
            ),
        )
    )
    engine = build_check_engine(load_settings(local_configuration_file=None).data.checks)
    engine.start()
    try:
        report = await engine.run_checks(
            CheckRequest(
                model=model(),
                data=checks.data,
                shapes_checks=tuple(
                    check for listed in checks.shapes_checks.values() for check in listed
                ),
                competency_question_checks=tuple(
                    check for listed in checks.question_checks.values() for check in listed
                ),
                run_consistency_checks=False,
            )
        )
    finally:
        await engine.stop()

    shapes = [result for result in report.results if result.kind is CheckKind.SHAPES]
    questions = [
        result for result in report.results if result.kind is CheckKind.COMPETENCY_QUESTION
    ]
    assert len(checks.data) == 2
    assert len(shapes) == len(PROCESS_SHAPES)
    violations = [
        (result.title, finding.message, finding.focus)
        for result in shapes
        for finding in result.findings
        if finding.severity is FindingSeverity.VIOLATION
    ]
    assert violations == []
    assert len(questions) == 11
    assert {result.title: result.status for result in questions} == {
        result.title: CheckStatus.PASSED for result in questions
    }
