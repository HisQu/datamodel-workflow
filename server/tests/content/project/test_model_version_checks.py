"""The checks of a merged model version, outside any change set (FR-MODEL-4): the status of
the version the Data model page shows, its process graph's checks beside the model's.
Fictional ontology and question only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.project.check_requests import CHANGE_CONTEXT_SOURCE
from dmw.content.public.project import (
    BooleanExpectedResult,
    CheckedGraph,
    CompetencyQuestionContent,
    CreateItem,
    ExpectedViolation,
    FewShotExampleContent,
    OntologyModuleContent,
    ProjectItemKind,
    ShapesContent,
    SolutionsExpectedResult,
)
from dmw.data import EmbeddedCheckEngine
from dmw.data.checks.outcomes import cannot_run_results
from dmw.kernel.checks import CannotRunReason, CheckKind, CheckReport, CheckStatus, InferenceMode
from dmw.kernel.ids import ProjectId, UserId
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from dmw.kernel.released_ontologies import released_ontology
from tests.fictional_ontologies import FICTIONAL_NAMESPACE, PREFIXES
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.kernel.checks import CheckRequest

AUTHOR: Final = UserId.generate()
CORE: Final = PREFIXES + 'ex:Monk a owl:Class ; rdfs:label "Monk"@en .\n'
MONK_QUERY: Final = f"PREFIX ex: <{FICTIONAL_NAMESPACE}>\nSELECT ?monk WHERE {{ ?monk a ex:Monk }}"
MONK_NAME_SHAPES: Final = (
    PREFIXES
    + "ex:MonkShape a sh:NodeShape ; sh:targetClass ex:Monk ;\n"
    + "    sh:property [ sh:path ex:name ; sh:minCount 1 ] .\n"
)


@pytest.mark.asyncio
async def test_a_merged_model_version_is_checked_as_a_whole_and_named_exactly(
    content_module: ContentModule,
) -> None:
    content = content_module
    project = ProjectId.generate()
    question = CompetencyQuestionContent(
        kind="competency_question",
        question="Which monks are there?",
        sparql=MONK_QUERY,
        example_answer=None,
        expected_result=None,
        tags=(),
    )
    view = await content.project_change_sets.propose_change_set(
        project_id=project,
        title="A fictional model",
        edits=[
            CreateItem(OntologyModuleContent(kind="ontology_module", name="Core", turtle=CORE)),
            CreateItem(question),
        ],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )
    await content.change_sets.merge_change_set(
        view.record.change_set_id, reviewed_head=view.diff.head, actor=AUTHOR, reason="Base."
    )
    version = await content.project_content.latest_version(project)

    checks = await content.project_change_sets.model_version_checks(version)
    report = checks.model

    asked = next(
        item for item in view.diff.items if item.kind is ProjectItemKind.COMPETENCY_QUESTION
    )
    question_checks = [
        result for result in report.results if result.kind is CheckKind.COMPETENCY_QUESTION
    ]
    assert [VersionRef.parse(result.check_id).item_id for result in question_checks] == [
        asked.item_id
    ]
    assert any(result.kind is CheckKind.CONSISTENCY for result in report.results)
    # Its process graph is checked too, consistency first (F72), under IDs of its own.
    assert [result.check_id for result in checks.process.results][:2] == [
        "process:consistency",
        "process:unsatisfiable_classes",
    ]
    # A model version never changes: a second look reads the kept report, it does not run again.
    again = await content.project_change_sets.model_version_checks(version)
    assert again.model is report
    assert again.process.results == checks.process.results


class EngineRuns:
    """The real check engine, its runs counted; while `timing_out`, every run it is given
    reads as stopped at the time limit, a complete report under its own cache identity."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.count = 0
        self.requests: list[CheckRequest] = []
        self.timing_out = False
        original = EmbeddedCheckEngine.run_checks
        runs = self

        async def run_checks(engine: EmbeddedCheckEngine, request: CheckRequest) -> CheckReport:
            runs.count += 1
            runs.requests.append(request)
            if runs.timing_out:
                results = cannot_run_results(
                    request, CannotRunReason.TIME_LIMIT_EXCEEDED, "The run used its seconds."
                )
                return CheckReport(engine.description, 0, None, results)
            return await original(engine, request)

        monkeypatch.setattr(EmbeddedCheckEngine, "run_checks", run_checks)


@pytest.mark.asyncio
async def test_the_merge_of_a_checked_head_reads_the_heads_reports(
    content_module: ContentModule, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Spec (#281, F2): a version whose data model's check inputs equal another's reads that
    # report and does not run it again: the merge commit of a change set's head, which the
    # change set's own check read before the merge. The process graph's check runs again: its
    # change context names the version it checks (`change_context`), so no two commits
    # share it.
    content = content_module
    runs = EngineRuns(monkeypatch)
    project = ProjectId.generate()
    first = await content.project_change_sets.propose_change_set(
        project_id=project,
        title="A fictional model",
        edits=[CreateItem(OntologyModuleContent(kind="ontology_module", name="Core", turtle=CORE))],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )
    await content.change_sets.merge_change_set(
        first.record.change_set_id, reviewed_head=first.diff.head, actor=AUTHOR, reason="Base."
    )
    view = await content.project_change_sets.propose_change_set(
        project_id=project,
        title="A question",
        edits=[CreateItem(_question("Which monks are there?", MONK_QUERY))],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )
    collection = (await content.project_content.latest_version(project)).collection_id
    head = CollectionVersionRef(collection_id=collection, commit=view.diff.head)
    assert view.check_run is not None
    await content.change_sets.merge_change_set(
        view.record.change_set_id, reviewed_head=view.diff.head, actor=AUTHOR, reason="Asked."
    )
    merged = await content.project_content.latest_version(project)
    assert merged.commit != head.commit  # a commit of its own, with the head's content
    before = runs.count

    at_merge = await content.project_change_sets.model_version_checks(merged)

    (ran_again,) = runs.requests[before:]  # one run: the process graph's
    assert CHANGE_CONTEXT_SOURCE in {source.name for source in ran_again.data}
    assert at_merge.model.results == view.check_run.report.results
    at_head = await content.project_change_sets.model_version_checks(head)
    assert at_merge.process.results == at_head.process.results


@pytest.mark.asyncio
async def test_a_version_that_met_the_time_limit_is_kept_for_views_and_rerun_by_others(
    content_module: ContentModule, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Spec (#281, F5 and its review): the Data model page's view reads a version's report
    # that met the time limit instead of meeting the limit again; a gate, the check tool or
    # any other caller (`view` false) runs the version again, and gets its real verdict.
    content = content_module
    runs = EngineRuns(monkeypatch)
    project = ProjectId.generate()
    proposed = await content.project_change_sets.propose_change_set(
        project_id=project,
        title="A fictional model",
        edits=[CreateItem(OntologyModuleContent(kind="ontology_module", name="Core", turtle=CORE))],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )
    await content.change_sets.merge_change_set(
        proposed.record.change_set_id, reviewed_head=proposed.diff.head, actor=AUTHOR, reason="."
    )
    version = await content.project_content.latest_version(project)
    runs.timing_out = True
    timed_out = await content.project_change_sets.model_version_checks(version, view=True)
    assert timed_out.model.status is CheckStatus.CANNOT_RUN
    runs.timing_out = False
    before = runs.count

    viewed = await content.project_change_sets.model_version_checks(version, view=True)
    assert runs.count == before
    assert viewed.model.results == timed_out.model.results
    checked = await content.project_change_sets.model_version_checks(version)

    assert runs.count > before
    assert checked.model.status is CheckStatus.PASSED


@pytest.mark.asyncio
async def test_every_question_and_test_data_of_a_version_is_checked_by_name(
    content_module: ContentModule,
) -> None:
    # Spec: H-01: every question is a check, and passes only by its expected answer; X-05:
    # an example with expected violations is test data, checked alone, never with the other
    # examples, and a question may be asked over it.
    content = content_module
    project = ProjectId.generate()
    nameless = FewShotExampleContent(
        kind="few_shot_example",
        name="A monk without a name",
        input_text="A fictional monk whose name the entry leaves out.",
        source=None,
        output_turtle=PREFIXES + "ex:gerold a ex:Monk .",
        notes="",
        tags=(),
        expected_violations=(
            ExpectedViolation(
                focus=f"<{FICTIONAL_NAMESPACE}gerold>", rule="sh:MinCountConstraintComponent"
            ),
        ),
    )
    view = await content.project_change_sets.propose_change_set(
        project_id=project,
        title="A fictional model with test data",
        edits=[
            CreateItem(OntologyModuleContent(kind="ontology_module", name="Core", turtle=CORE)),
            CreateItem(
                ShapesContent(kind="shapes", name="Monks have names", turtle=MONK_NAME_SHAPES)
            ),
            CreateItem(
                FewShotExampleContent(
                    kind="few_shot_example",
                    name="A named monk",
                    input_text="Ulrich, a fictional monk.",
                    source=None,
                    output_turtle=PREFIXES + 'ex:ulrich a ex:Monk ; ex:name "Ulrich" .',
                    notes="",
                    tags=(),
                )
            ),
            CreateItem(nameless),
        ],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )
    await content.change_sets.merge_change_set(
        view.record.change_set_id, reviewed_head=view.diff.head, actor=AUTHOR, reason="Base."
    )
    example_id = next(item.item_id for item in view.diff.items if item.name == nameless.name)
    view = await content.project_change_sets.propose_change_set(
        project_id=project,
        title="Questions",
        edits=[
            CreateItem(_question("Which monks are there?", None)),
            CreateItem(
                _question(
                    "Which monks does the test data name?",
                    MONK_QUERY,
                    test_data=str(example_id),
                    expected=SolutionsExpectedResult(
                        kind="solutions",
                        variables=("monk",),
                        rows=((f"<{FICTIONAL_NAMESPACE}gerold>",),),
                    ),
                )
            ),
        ],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )
    await content.change_sets.merge_change_set(
        view.record.change_set_id, reviewed_head=view.diff.head, actor=AUTHOR, reason="Questions."
    )

    report = (
        await content.project_change_sets.model_version_checks(
            await content.project_content.latest_version(project)
        )
    ).model

    by_title = {result.title: result for result in report.results if result.title is not None}
    assert by_title["Monks have names"].status is CheckStatus.PASSED
    assert by_title["A monk without a name"].status is CheckStatus.PASSED
    assert by_title["Which monks are there?"].status is CheckStatus.NOT_CHECKED
    assert by_title["Which monks does the test data name?"].status is CheckStatus.PASSED


def _question(
    question: str,
    sparql: str | None,
    *,
    test_data: str | None = None,
    expected: SolutionsExpectedResult | None = None,
) -> CompetencyQuestionContent:
    return CompetencyQuestionContent(
        kind="competency_question",
        question=question,
        sparql=sparql,
        example_answer=None,
        expected_result=expected,
        test_data=test_data,
        tags=(),
    )


async def _question_passes(
    content: ContentModule, module: OntologyModuleContent, ask: str, *, expected: bool
) -> bool:
    """Whether a model question that ASKs `ask` gives `expected` at the merged version that adds
    `module` and the question."""
    project = ProjectId.generate()
    question = CompetencyQuestionContent(
        kind="competency_question",
        question="Does the model hold it?",
        sparql=ask,
        example_answer=None,
        expected_result=BooleanExpectedResult(kind="boolean", value=expected),
        inference=InferenceMode.NONE,
        tags=(),
    )
    view = await content.project_change_sets.propose_change_set(
        project_id=project,
        title="A fictional model",
        edits=[CreateItem(module), CreateItem(question)],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )
    await content.change_sets.merge_change_set(
        view.record.change_set_id, reviewed_head=view.diff.head, actor=AUTHOR, reason="Base."
    )
    version = await content.project_content.latest_version(project)
    checks = await content.project_change_sets.model_version_checks(version)
    (result,) = [r for r in checks.model.results if r.kind is CheckKind.COMPETENCY_QUESTION]
    return result.status == "pass"


@pytest.mark.asyncio
async def test_a_process_ontology_module_is_no_part_of_the_domain_models_checks(
    content_module: ContentModule,
) -> None:
    """Sol r1: a `graph: process` module extends the DMW process ontology; the model's checks
    never see it, as the domain view doesn't (PG-3)."""
    module = OntologyModuleContent(
        kind="ontology_module",
        name="Fictional process extension",
        turtle=PREFIXES + "ex:ProcessOnly a owl:Class .\n",
        graph=CheckedGraph.PROCESS,
    )
    ask = f"PREFIX ex: <{FICTIONAL_NAMESPACE}>\nASK {{ ex:ProcessOnly ?p ?o }}"
    assert await _question_passes(content_module, module, ask, expected=False)


TERMS_NODE: Final = "<https://w3id.org/hisqu/dmw/terms>"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "spelling",
    [TERMS_NODE, "dmw:terms"],
    ids=["full-iri", "prefixed"],
)
async def test_a_draft_of_the_dmw_terms_is_checked_without_the_shipped_release(
    content_module: ContentModule, spelling: str
) -> None:
    """Sol r1 and r2, J-15 a: a project developing DMW's terms vocabulary checks its draft,
    however its Turtle spells the ontology's node; the release the server ships would
    otherwise restore what the draft dropped."""
    released = released_ontology("dmw-terms").turtle.decode()
    german = 'rdfs:label "new term"@en , "neuer Begriff"@de ;'
    assert german in released
    assert released.count(TERMS_NODE) > 1
    turtle = "@prefix dmw: <https://w3id.org/hisqu/dmw/> .\n" + released.replace(
        german, 'rdfs:label "new term"@en ;'
    ).replace(TERMS_NODE, spelling)
    draft = OntologyModuleContent(
        kind="ontology_module", name="Fictional DMW terms draft", turtle=turtle
    )
    ask = (
        "PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>\n"
        'ASK { <https://w3id.org/hisqu/dmw/terms#NewTerm> rdfs:label "neuer Begriff"@de }'
    )
    assert await _question_passes(content_module, draft, ask, expected=False)
