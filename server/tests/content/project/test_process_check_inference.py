"""Process shapes and questions always see the OWL 2 RL closure (F72): the process graph states
only each node's own class (VR-7). A model check keeps the choice its item makes, and a touched
process graph is checked for consistency even without shapes or questions. Fictional content
only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.project.check_requests import checks_for
from dmw.content.project.item_contents import CheckedGraph
from dmw.content.public.process import PromptContent
from dmw.content.public.project import (
    CompetencyQuestionContent,
    CreateItem,
    OntologyModuleContent,
)
from dmw.kernel.checks import CONSISTENCY_CHECK_ID, UNSATISFIABLE_CLASSES_CHECK_ID, InferenceMode
from dmw.kernel.ids import ProjectId, UserId
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from dmw.content import ContentModule

AUTHOR: Final = UserId.generate()
QUERY: Final = "PREFIX dmwp: <https://w3id.org/hisqu/dmw/process#>\nASK { ?w a dmwp:Workflow }"


def _question(graph: CheckedGraph) -> CompetencyQuestionContent:
    return CompetencyQuestionContent(
        kind="competency_question",
        question=f"Is there a Workflow ({graph.value})?",
        sparql=QUERY,
        example_answer=None,
        expected_result=None,
        inference=InferenceMode.NONE,
        graph=graph,
        tags=(),
    )


@pytest.mark.asyncio
async def test_a_process_question_declaring_none_still_runs_on_the_closure(
    content_module: ContentModule,
) -> None:
    content = content_module
    view = await content.project_change_sets.propose_change_set(
        project_id=ProjectId.generate(),
        title="Fictional questions",
        edits=[
            CreateItem(_question(CheckedGraph.PROCESS)),
            CreateItem(_question(CheckedGraph.MODEL)),
        ],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )
    head = view.diff.head
    context = content.project_change_sets._context  # noqa: SLF001 - the store the checks read
    store = context.open_store(view.record.collection_id)

    (process_question,) = checks_for(store, head, CheckedGraph.PROCESS).competency_question_checks
    (model_question,) = checks_for(store, head, CheckedGraph.MODEL).competency_question_checks

    assert process_question.inference is InferenceMode.OWL_2_RL
    assert model_question.inference is InferenceMode.NONE


@pytest.mark.asyncio
async def test_a_process_change_without_optional_checks_still_gets_its_consistency_checks(
    content_module: ContentModule,
) -> None:
    """BA11-02: a project with no process shapes or questions still stores the reasoner's
    consistency results for a change set that touches a process item."""
    content = content_module
    prompt = PromptContent(kind="prompt", name="Summarise", text="Read   this entry.\n")
    view = await content.project_change_sets.propose_change_set(
        project_id=ProjectId.generate(),
        title="Fictional prompt",
        edits=[CreateItem(prompt)],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )

    run = await content.project_change_sets.run_checks(view.record.change_set_id)

    assert run is not None
    assert run.process_report is not None
    assert {result.check_id for result in run.process_report.results} >= {
        f"process:{CONSISTENCY_CHECK_ID}",
        f"process:{UNSATISFIABLE_CLASSES_CHECK_ID}",
    }


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("graph", "process_checked"), [(CheckedGraph.PROCESS, True), (CheckedGraph.MODEL, False)]
)
async def test_an_ontology_module_alone_gets_the_process_checks_only_if_it_extends_them(
    content_module: ContentModule, graph: CheckedGraph, *, process_checked: bool
) -> None:
    """PG-3: a module that extends the process ontology changes what the process checks read,
    so a change set touching only that module is checked on the process graph too. A domain
    model module never reaches the process graph, so its change set gets the model's checks."""
    module = OntologyModuleContent(
        kind="ontology_module",
        name=f"Fictional {graph.value} extension",
        turtle=(
            "@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
            "<https://example.org/fictional#Review> a owl:Class .\n"
        ),
        graph=graph,
    )
    view = await content_module.project_change_sets.propose_change_set(
        project_id=ProjectId.generate(),
        title=f"Fictional {graph.value} extension",
        edits=[CreateItem(module)],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )

    run = await content_module.project_change_sets.run_checks(view.record.change_set_id)

    assert run is not None
    assert (run.process_report is not None) is process_checked
