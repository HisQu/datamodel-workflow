"""Process shapes and questions always see the OWL 2 RL closure (F72): the process graph states
only each node's own class (VR-7). A model check keeps the choice its item makes. Fictional
content only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.project.check_requests import checks_for
from dmw.content.project.item_contents import CheckedGraph
from dmw.content.public.project import CompetencyQuestionContent, CreateItem
from dmw.kernel.checks import InferenceMode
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
