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
from dmw.kernel.checks import CheckStatus
from dmw.kernel.ids import ProjectId, UserId
from dmw.kernel.instance_iris import LOCAL_ENTITY_NAMESPACE
from dmw.kernel.refs import SegmentPath, SegmentRef
from tests.content.fictional_corpora import REGISTER_RECORDS, REGISTER_SEGMENTATION
from tests.fictional_ontologies import FICTIONAL_NAMESPACE, PREFIXES
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.public.services import DataModelReadiness
    from dmw.kernel.refs import CollectionVersionRef

AUTHOR: Final = UserId.generate()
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
    assert f"<{FICTIONAL_NAMESPACE}name> is no property of the bound data model" in refused.summary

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


@pytest.mark.asyncio
async def test_a_fact_quoted_from_its_passage_makes_a_version_ready_and_a_misquote_does_not(
    content_module: ContentModule,
) -> None:
    """D2, D3: the example's input is found in the passage it names, its output is admitted,
    and its question recovers the known name over what was admitted: ready. An example whose
    input the passage does not hold fails, as a submission with that evidence would."""
    content = content_module
    project = ProjectId.generate()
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
    passage = SegmentRef(
        document=(await content.corpora.latest_document_version(document)).reference,
        segment_path=SegmentPath.parse("head"),
    )
    ortwin = PREFIXES + (
        f"@prefix entity: <{LOCAL_ENTITY_NAMESPACE}> .\n"
        'entity:ortwin a ex:Monk ; ex:name "Ortwin Fabelmann" .\n'
    )
    view = await content.project_change_sets.propose_change_set(
        project_id=project,
        title="A fictional model with a quoted example",
        edits=[
            CreateItem(
                OntologyModuleContent(kind="ontology_module", name="Core", turtle=MONK + NAME)
            ),
            CreateItem(ShapesContent(kind="shapes", name="Monks have names", turtle=NAME_SHAPES)),
            CreateItem(_example("A quoted monk", QUOTED, str(passage), ortwin)),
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
        content, project, CreateItem(_example("A misquoted monk", misquoted, str(passage), ortwin))
    )

    after = await _readiness(content, await content.project_content.latest_version(project))

    assert after.status is CheckStatus.FAILED
    failed = [c for c in after.cases if c.status is CheckStatus.FAILED]
    assert [(c.kind, c.title) for c in failed] == [
        (ReadinessCaseKind.EVIDENCE_REHEARSAL, "A misquoted monk")
    ]
    assert failed[0].summary.startswith("Evidence: ")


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


async def _merge(content: ContentModule, project: ProjectId, edit: CreateItem) -> None:
    view = await content.project_change_sets.propose_change_set(
        project_id=project,
        title="One more item",
        edits=[edit],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )
    await content.change_sets.merge_change_set(
        view.record.change_set_id, reviewed_head=view.diff.head, actor=AUTHOR, reason="More."
    )
