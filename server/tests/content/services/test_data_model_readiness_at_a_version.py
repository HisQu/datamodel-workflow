"""Spec: I-216 (ADR-0045, D1, D2, D7, D11) through the content module's real composition.
A merged version whose example uses a property the data model lacks is not ready, however
green its own checks: the example is refused as instance data and the shape naming the
property names no term of the model. Its repair is a new version with a verdict of its own;
the old version keeps its own. Fictional terms only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.corpus import CorpusImportRequest, ImportMode
from dmw.content.public.project import (
    CompetencyQuestionContent,
    CreateItem,
    FewShotExampleContent,
    OntologyModuleContent,
    ReplaceItem,
    ShapesContent,
    SolutionsExpectedResult,
)
from dmw.content.public.services import ReadinessCaseKind
from dmw.kernel.checks import (
    BooleanAnswer,
    CheckStatus,
    CompetencyQuestionCheck,
    InferenceMode,
)
from dmw.kernel.dmw_terms import REFERENCE_VOCABULARIES_GRAPH
from dmw.kernel.ids import ItemId, ProjectId, UserId
from dmw.kernel.instance_iris import LOCAL_ENTITY_NAMESPACE
from dmw.kernel.refs import SegmentPath, SegmentRef, VersionRef
from tests.content.fictional_corpora import REGISTER_RECORDS, REGISTER_SEGMENTATION
from tests.content.term_alignment.test_reference_vocabularies import (
    _project as vocabulary_project,
)
from tests.fictional_ontologies import FICTIONAL_NAMESPACE, PREFIXES
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.public.services import DataModelReadiness
    from dmw.kernel.refs import CollectionVersionRef
    from tests.content.in_memory_records import InMemoryContentRecords

AUTHOR: Final = UserId.generate()
OWL_CLASS: Final = "http://www.w3.org/2002/07/owl#Class"
MONK: Final = PREFIXES + 'ex:Monk a owl:Class ; rdfs:label "Monk"@en .\n'
NAME: Final = 'ex:name a owl:DatatypeProperty ; rdfs:label "name"@en .\n'
NAME_SHAPES: Final = (
    PREFIXES
    + "ex:MonkShape a sh:NodeShape ; sh:targetClass ex:Monk ;\n"
    + "    sh:property [ sh:path ex:name ; sh:minCount 1 ] .\n"
)
ULRICH: Final = (
    f"@prefix entity: <{LOCAL_ENTITY_NAMESPACE}> .\n"
    + 'entity:ulrich a ex:Monk ; ex:name "Ulrich" .\n'
)
"""An individual the agent names, as admission permits (`entity:`)."""
NAME_QUERY: Final = (
    f"PREFIX ex: <{FICTIONAL_NAMESPACE}>\nSELECT ?name WHERE {{ ?monk a ex:Monk ; ex:name ?name }}"
)


@pytest.mark.asyncio
async def test_a_version_whose_example_uses_an_undeclared_property_is_not_ready_until_repaired(
    content_module: ContentModule,
) -> None:
    content = content_module
    project = ProjectId.generate()
    view = await content.project_change_sets.propose_change_set(
        project_id=project,
        title="A fictional model without the name property",
        edits=[
            CreateItem(OntologyModuleContent(kind="ontology_module", name="Core", turtle=MONK)),
            CreateItem(ShapesContent(kind="shapes", name="Monks have names", turtle=NAME_SHAPES)),
            CreateItem(
                FewShotExampleContent(
                    kind="few_shot_example",
                    name="A named monk",
                    input_text="Ulrich, a fictional monk.",
                    source=None,
                    output_turtle=PREFIXES + ULRICH,
                    notes="",
                    tags=(),
                    expected_violations=(),
                )
            ),
        ],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )
    await content.change_sets.merge_change_set(
        view.record.change_set_id, reviewed_head=view.diff.head, actor=AUTHOR, reason="Base."
    )
    core = next(item.item_id for item in view.diff.items if item.name == "Core")
    example = next(item.item_id for item in view.diff.items if item.name == "A named monk")
    view = await content.project_change_sets.propose_change_set(
        project_id=project,
        title="A question over the example",
        edits=[
            CreateItem(
                CompetencyQuestionContent(
                    kind="competency_question",
                    question="Which names does the example give?",
                    sparql=NAME_QUERY,
                    example_answer=None,
                    expected_result=SolutionsExpectedResult(
                        kind="solutions", variables=("name",), rows=(('"Ulrich"',),)
                    ),
                    test_data=str(example),
                    tags=(),
                )
            )
        ],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )
    await content.change_sets.merge_change_set(
        view.record.change_set_id, reviewed_head=view.diff.head, actor=AUTHOR, reason="Question."
    )
    broken = await content.project_content.latest_version(project)

    before = await _readiness(content, broken)

    assert before.status is CheckStatus.FAILED
    failed = {case.kind for case in before.cases if case.status is CheckStatus.FAILED}
    assert failed == {ReadinessCaseKind.POSITIVE_EXAMPLE, ReadinessCaseKind.SHAPE_TERMS}
    (refused,) = (c for c in before.cases if c.kind is ReadinessCaseKind.POSITIVE_EXAMPLE)
    # Each problem is a finding, shown by its terms' names; the summary names no IRI.
    assert any(
        f"<{FICTIONAL_NAMESPACE}name> is no property of the bound data model" in finding
        for finding in refused.findings
    )
    assert "<" not in refused.summary

    view = await content.project_change_sets.propose_change_set(
        project_id=project,
        title="Declare the name property",
        edits=[
            ReplaceItem(
                core, OntologyModuleContent(kind="ontology_module", name="Core", turtle=MONK + NAME)
            )
        ],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )
    await content.change_sets.merge_change_set(
        view.record.change_set_id, reviewed_head=view.diff.head, actor=AUTHOR, reason="Repair."
    )
    repaired = await content.project_content.latest_version(project)

    after = await _readiness(content, repaired)

    # Every case passes; only the evidence rehearsal is not exercised yet, so it is not ready.
    assert after.status is CheckStatus.NOT_CHECKED
    assert [case.kind for case in after.cases if case.status is not CheckStatus.PASSED] == [
        ReadinessCaseKind.EVIDENCE_REHEARSAL
    ]
    assert {case.kind for case in after.cases if case.witness} == {
        ReadinessCaseKind.POSITIVE_EXAMPLE,
        ReadinessCaseKind.QUESTION,
    }
    # The repair does not reach the old version: its verdict is its own (D11).
    assert (await _readiness(content, broken)).status is CheckStatus.FAILED


async def _readiness(content: ContentModule, version: CollectionVersionRef) -> DataModelReadiness:
    checks = await content.project_change_sets.model_version_checks(version)
    return await content.data_model_readiness.readiness(version, checks.model)


QUOTED: Final = "Ortwin Fabelmann, cleric of the invented diocese of Nirgendwo."
"""The head of the invented register entry `REGISTER_RECORDS[0]`."""
ORTWIN: Final = PREFIXES + (
    f"@prefix entity: <{LOCAL_ENTITY_NAMESPACE}> .\n"
    'entity:ortwin a ex:Monk ; ex:name "Ortwin Fabelmann" .\n'
)


@pytest.mark.asyncio
async def test_a_fact_quoted_from_its_passage_makes_a_version_ready_and_a_misquote_does_not(
    content_module: ContentModule,
) -> None:
    """D2, D3: the example's input is found in the passage it names, its output is admitted,
    and its question recovers the known name over what was admitted: ready. An example whose
    input the passage does not hold fails, as a submission with that evidence would."""
    content = content_module
    project = ProjectId.generate()
    passage = await _register_head(content, project)
    view = await content.project_change_sets.propose_change_set(
        project_id=project,
        title="A fictional model with a quoted example",
        edits=[
            CreateItem(
                OntologyModuleContent(kind="ontology_module", name="Core", turtle=MONK + NAME)
            ),
            CreateItem(ShapesContent(kind="shapes", name="Monks have names", turtle=NAME_SHAPES)),
            CreateItem(_example("A quoted monk", QUOTED, str(passage), ORTWIN)),
        ],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )
    await content.change_sets.merge_change_set(
        view.record.change_set_id, reviewed_head=view.diff.head, actor=AUTHOR, reason="Base."
    )
    example = next(item.item_id for item in view.diff.items if item.name == "A quoted monk")
    await _merge(
        content,
        project,
        CreateItem(
            CompetencyQuestionContent(
                kind="competency_question",
                question="Which names does the quoted example give?",
                sparql=NAME_QUERY,
                example_answer=None,
                expected_result=SolutionsExpectedResult(
                    kind="solutions", variables=("name",), rows=(('"Ortwin Fabelmann"',),)
                ),
                test_data=str(example),
                tags=(),
            )
        ),
    )

    version = await content.project_content.latest_version(project)
    ready = await _readiness(content, version)

    assert ready.status is CheckStatus.PASSED, ready.summary
    (rehearsal,) = (c for c in ready.cases if c.kind is ReadinessCaseKind.EVIDENCE_REHEARSAL)
    assert rehearsal.witness
    # A version never changes: a second look reads the kept verdict, it does not run again.
    assert await _readiness(content, version) is ready

    misquoted = "Ortwin Fabelmann, abbot of the invented diocese of Nirgendwo."
    await _merge(
        content, project, CreateItem(_example("A misquoted monk", misquoted, str(passage), ORTWIN))
    )

    after = await _readiness(content, await content.project_content.latest_version(project))

    assert after.status is CheckStatus.FAILED
    failed = [c for c in after.cases if c.status is CheckStatus.FAILED]
    assert [(c.kind, c.title) for c in failed] == [
        (ReadinessCaseKind.EVIDENCE_REHEARSAL, "A misquoted monk")
    ]
    assert failed[0].summary.startswith("Evidence: ")


@pytest.mark.asyncio
async def test_a_source_outside_the_projects_corpora_reads_as_one_that_does_not_exist(
    content_module: ContentModule,
    content_records: InMemoryContentRecords,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """S2 (review): a passage of another project's corpus is never anchored, so a reader of
    this project learns nothing of it; it reads exactly as a document that does not exist,
    and where another project's document lives is never looked up."""
    content = content_module
    project = ProjectId.generate()
    elsewhere = await _register_head(content, ProjectId.generate())
    nowhere = SegmentRef(
        document=VersionRef(item_id=ItemId.generate(), version=elsewhere.document.version),
        segment_path=elsewhere.segment_path,
    )
    await _merge(
        content,
        project,
        CreateItem(OntologyModuleContent(kind="ontology_module", name="Core", turtle=MONK + NAME)),
        CreateItem(_example("Quoted elsewhere", QUOTED, str(elsewhere), ORTWIN)),
        CreateItem(_example("Quoted nowhere", QUOTED, str(nowhere), ORTWIN)),
    )

    looked_up: list[ItemId] = []

    async def collection_of(item_id: ItemId) -> None:
        looked_up.append(item_id)

    monkeypatch.setattr(content_records.item_locations, "collection_of", collection_of)

    readiness = await _readiness(content, await content.project_content.latest_version(project))

    assert looked_up == []
    rehearsals = {
        case.title: (case.status, case.summary)
        for case in readiness.cases
        if case.kind is ReadinessCaseKind.EVIDENCE_REHEARSAL
    }
    assert rehearsals["Quoted elsewhere"] == rehearsals["Quoted nowhere"]
    assert rehearsals["Quoted nowhere"] == (
        CheckStatus.NOT_CHECKED,
        "Not tested: its source is not in this project's corpora. Import its document, "
        "or name a passage of one the project holds.",
    )


@pytest.mark.asyncio
async def test_a_source_version_the_corpus_does_not_hold_yet_cannot_run_and_is_read_again(
    content_module: ContentModule,
) -> None:
    """S4 (review): a document version not imported yet is no settled failure; the next look
    reads it again."""
    content = content_module
    project = ProjectId.generate()
    imported = await _register_head(content, project)
    pending = SegmentRef(
        document=VersionRef.parse(f"{imported.document.item_id}@{'1' * 40}"),
        segment_path=imported.segment_path,
    )
    await _merge(
        content,
        project,
        CreateItem(OntologyModuleContent(kind="ontology_module", name="Core", turtle=MONK + NAME)),
        CreateItem(_example("Quoted from a pending version", QUOTED, str(pending), ORTWIN)),
    )
    version = await content.project_content.latest_version(project)

    first = await _readiness(content, version)

    (rehearsal,) = (c for c in first.cases if c.kind is ReadinessCaseKind.EVIDENCE_REHEARSAL)
    assert rehearsal.status is CheckStatus.CANNOT_RUN
    assert rehearsal.summary.startswith("Evidence: ")
    assert await _readiness(content, version) is not first


@pytest.mark.asyncio
async def test_an_examples_questions_over_its_admitted_output_read_the_reference_vocabularies(
    content_module: ContentModule,
) -> None:
    """S3 (review): asked again over the admitted output, an example's question reads the
    project's reference vocabularies as its own check does (TA-2)."""
    version = await vocabulary_project(content_module)
    question = CompetencyQuestionCheck(
        check_id="vocabulary@1",
        title="Does the bound vocabulary hold a class?",
        query=f"ASK {{ GRAPH <{REFERENCE_VOCABULARIES_GRAPH}> {{ ?c a <{OWL_CLASS}> }} }}",
        expected=BooleanAnswer(value=True),
        inference=InferenceMode.NONE,
    )

    admitted = await content_module.instance_data.check(
        version,
        prefixes="",
        statements=('entity:x <http://www.w3.org/2000/01/rdf-schema#label> "X" .',),
        questions=(question,),
    )

    assert admitted.report is not None
    (answer,) = (r for r in admitted.report.results if r.check_id == question.check_id)
    assert answer.status is CheckStatus.PASSED, answer.summary


async def _register_head(content: ContentModule, project: ProjectId) -> SegmentRef:
    """The head of the invented register entry, imported into a corpus of `project`."""
    corpus = await content.corpora.create_corpus(
        project_id=project,
        name="Fictional register",
        segmentation=REGISTER_SEGMENTATION,
        actor=AUTHOR,
    )
    imported = await content.corpora.import_documents(
        corpus_id=corpus.record.collection_id,
        request=CorpusImportRequest(
            records=(REGISTER_RECORDS[0],), mode=ImportMode.UPSERT, segmentation=None
        ),
        expected_version=None,
        actor=AUTHOR,
    )
    (document,) = imported.added_item_ids
    return SegmentRef(
        document=(await content.corpora.latest_document_version(document)).reference,
        segment_path=SegmentPath.parse("head"),
    )


def _example(name: str, quote: str, source: str, output: str) -> FewShotExampleContent:
    return FewShotExampleContent(
        kind="few_shot_example",
        name=name,
        input_text=quote,
        source=source,
        output_turtle=output,
        notes="",
        tags=(),
        expected_violations=(),
    )


async def _merge(content: ContentModule, project: ProjectId, *edits: CreateItem) -> None:
    view = await content.project_change_sets.propose_change_set(
        project_id=project,
        title="More items",
        edits=list(edits),
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )
    await content.change_sets.merge_change_set(
        view.record.change_set_id, reviewed_head=view.diff.head, actor=AUTHOR, reason="More."
    )
