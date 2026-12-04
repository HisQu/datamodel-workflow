"""A release checks the whole, not only each part (D4, accepted by Johannes 2026-10-26),
through module B's real instance-data checker and module D's real engine: every member
against the project's newest merged model version, and the merged release for consistency.
A failing release is refused with the findings per member; a passing one stores its report.
Fictional model, register and people only."""

from __future__ import annotations

from collections import Counter
from typing import TYPE_CHECKING, Final

import pytest

from dmw.api.release_sources import ContentReleaseSources
from dmw.content.public.corpus import CorpusImportRecord, CorpusImportRequest, ImportMode
from dmw.content.public.project import CreateItem, OntologyModuleContent, ShapesContent
from dmw.data import (
    CurationDecisionKind,
    DatasetId,
    DatasetMetadata,
    InstanceDataFacts,
    MemberCheckStatus,
    RecordedEvidence,
    RecordedStatement,
    ReleaseChecks,
    ShapesOutcome,
    TermsOutcome,
)
from dmw.kernel.checks import CheckKind, CheckStatus, InferenceMode
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ProjectId, UserId
from dmw.kernel.rdf_vocabularies import RDF_TYPE
from dmw.kernel.refs import GitObjectId
from tests.content.fictional_corpora import REGISTER_SEGMENTATION
from tests.data.knowledge import fictional_facts as fictional
from tests.data.knowledge.curation_support import new_dataset, next_version
from tests.fictional_ontologies import FICTIONAL_NAMESPACE, PREFIXES
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.public.project import ItemContent
    from dmw.data import DatasetVersion, ExtractionFacts, KnowledgeData
    from dmw.kernel.refs import CollectionVersionRef, VersionRef

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

EX: Final = FICTIONAL_NAMESPACE
CURATOR: Final = UserId.generate()
TEXT: Final = "Invented register.\n1. Ada of Elsewhy, at Sonstwo.\n2. Bert, who knows Sonstwo."
MODEL: Final = OntologyModuleContent(
    kind="ontology_module",
    name="Fictional register model",
    turtle=PREFIXES
    + """
ex:Person a owl:Class ; rdfs:label "Person"@en .
ex:Monastery a owl:Class ; rdfs:label "Monastery"@en ; owl:disjointWith ex:Person .
ex:livesIn a owl:ObjectProperty ; rdfs:domain ex:Person ; rdfs:range ex:Monastery .
ex:knows a owl:ObjectProperty ; rdfs:domain ex:Person ; rdfs:range ex:Person .
ex:name a owl:DatatypeProperty ; rdfs:domain ex:Person .
""",
)
NAMES_REQUIRED: Final = ShapesContent(
    kind="shapes",
    name="Persons have names",
    turtle=PREFIXES
    + """
ex:PersonShape a sh:NodeShape ; sh:targetClass ex:Person ;
    sh:property [ sh:path ex:name ; sh:minCount 1 ; sh:message "A person needs a name." ] .
""",
    inference=InferenceMode.NONE,
)

URN_ONLY: Final = ShapesContent(
    kind="shapes",
    name="Persons keep their working-state names",
    turtle=PREFIXES
    + """
ex:UrnShape a sh:NodeShape ; sh:targetClass ex:Person ; sh:pattern "^urn:dmw:entity:" ;
    sh:message "A person must keep its working-state name." .
""",
    inference=InferenceMode.NONE,
)
"""Stands in for any shape that reads IRIs (`sh:pattern`, `sh:targetNode`)."""


class _World:
    def __init__(self, content: ContentModule, knowledge: KnowledgeData) -> None:
        self.content = content
        self.knowledge = knowledge
        self.project = ProjectId.generate()
        self.datasets: list[DatasetId] = []
        knowledge.release_sources.attach(ContentReleaseSources(content))

    async def merged(self, *items: ItemContent) -> CollectionVersionRef:
        """A new model version on `main`: the project's newest."""
        view = await self.content.project_change_sets.propose_change_set(
            project_id=self.project,
            title="Fictional model change",
            edits=[CreateItem(item) for item in items],
            actor=CURATOR,
            admit_pins=admit_any_pins,
        )
        await self.content.change_sets.merge_change_set(
            view.record.change_set_id, reviewed_head=view.diff.head, actor=CURATOR, reason="Ok."
        )
        return await self.content.project_content.latest_version(self.project)

    async def document(self) -> VersionRef:
        corpus = await self.content.corpora.create_corpus(
            project_id=self.project,
            name="Fictional register",
            segmentation=REGISTER_SEGMENTATION,
            actor=CURATOR,
        )
        await self.content.corpora.import_documents(
            corpus_id=corpus.record.collection_id,
            actor=CURATOR,
            expected_version=None,
            request=CorpusImportRequest(
                (CorpusImportRecord(key="v12-1", text=TEXT),), ImportMode.REPLACE_ALL, None
            ),
        )
        listing = await self.content.corpora.list_documents(
            await self.content.corpora.latest_version(corpus.record.collection_id),
            offset=0,
            limit=1,
        )
        return listing.documents[0].reference

    async def accepted(
        self, model: CollectionVersionRef, document: VersionRef, entry: int, *triples: str
    ) -> ExtractionFacts:
        """Instance data written against `model` (K-9), accepted."""
        quote = "Ada of Elsewhy"
        start = TEXT.index(quote)
        facts = fictional.agent_facts(output_entry=entry).model_copy(
            update={
                "project_id": str(self.project),
                "document": str(document),
                "label_list": None,
                "annotations": (),
                "labels": (),
                "instance_data": InstanceDataFacts(
                    model=str(model),
                    statements=(
                        RecordedStatement(
                            triples=triples,
                            evidence=(
                                RecordedEvidence(
                                    segment=f"{document}#subentry.1",
                                    start=start,
                                    end=start + len(quote),
                                    quote=quote,
                                ),
                            ),
                            note="",
                        ),
                    ),
                ),
            }
        )
        await self.knowledge.extractions.record(facts)
        await self.knowledge.extractions.decide(
            facts.key, kind=CurationDecisionKind.ACCEPT, comment="", curator=CURATOR
        )
        return facts

    async def release(self, *members: ExtractionFacts) -> DatasetVersion:
        dataset = await new_dataset(
            self.knowledge,
            self.project,
            DatasetMetadata(
                title="Fictional persons", description="", licence="CC0-1.0", keywords=()
            ),
            CURATOR,
        )
        self.datasets.append(DatasetId.parse(dataset.dataset_id))
        return await next_version(
            self.knowledge,
            self.datasets[-1],
            members=[member.key for member in members],
            expected_latest_version=0,
            actor=CURATOR,
        )


def _refused_checks(error: DmwError) -> ReleaseChecks:
    assert error.code is ErrorCode.DATASET_CHECKS_FAILED
    return ReleaseChecks.model_validate(error.details["checks"])


def _person(name: str, *more: str) -> tuple[str, ...]:
    return (f"<urn:dmw:entity:{name}> <{RDF_TYPE.value}> <{EX}Person> .", *more)


async def test_a_member_failing_the_newer_models_shapes_is_refused_with_which_and_why(
    content_module: ContentModule, knowledge: KnowledgeData
) -> None:
    world = _World(content_module, knowledge)
    older = await world.merged(MODEL)
    document = await world.document()
    nameless = await world.accepted(older, document, 7, *_person("ada"))
    newer = await world.merged(NAMES_REQUIRED)

    with pytest.raises(DmwError) as refused:
        await world.release(nameless)

    checks = _refused_checks(refused.value)
    assert checks.content_version == str(newer)
    assert checks.status is CheckStatus.FAILED
    (member,) = checks.members
    assert (member.extraction, member.written_against) == (str(nameless.key), str(older))
    assert member.status is MemberCheckStatus.FAILED
    assert any("A person needs a name." in problem.reason for problem in member.problems)
    assert checks.consistency.status is CheckStatus.PASSED
    view = await knowledge.datasets.view(world.datasets[-1])
    assert view.versions == (), "a refused release creates no version"


async def test_a_release_whose_merged_members_contradict_each_other_is_refused(
    content_module: ContentModule, knowledge: KnowledgeData
) -> None:
    """Each member alone is consistent; together Sonstwo is a monastery (where Ada lives)
    and a person (whom Bert knows), which are disjoint classes."""
    world = _World(content_module, knowledge)
    model = await world.merged(MODEL)
    document = await world.document()
    ada = await world.accepted(
        model, document, 7, *_person("ada", f"<urn:dmw:entity:ada> <{EX}livesIn> <{EX}sonstwo> .")
    )
    bert = await world.accepted(
        model, document, 17, *_person("bert", f"<urn:dmw:entity:bert> <{EX}knows> <{EX}sonstwo> .")
    )
    alone = await world.release(ada)
    assert alone.checks is not None
    assert alone.checks.status is CheckStatus.PASSED

    with pytest.raises(DmwError) as refused:
        await world.release(ada, bert)

    checks = _refused_checks(refused.value)
    assert {member.status for member in checks.members} == {MemberCheckStatus.PASSED}
    consistency = next(
        result for result in checks.consistency.results if result.kind is CheckKind.CONSISTENCY
    )
    assert consistency.status is CheckStatus.FAILED
    (finding,) = consistency.findings
    assert (finding.rule, finding.focus) == ("cax-dw", f"<{EX}sonstwo>")
    assert consistency.rule_set is not None
    assert consistency.rule_set.name == "OWL 2 RL subset"


async def test_a_passing_release_stores_its_report_and_checks_older_members_again(
    content_module: ContentModule, knowledge: KnowledgeData
) -> None:
    world = _World(content_module, knowledge)
    older = await world.merged(MODEL)
    document = await world.document()
    named = await world.accepted(
        older, document, 7, *_person("ada", f'<urn:dmw:entity:ada> <{EX}name> "Ada" .')
    )
    newer = await world.merged(NAMES_REQUIRED)

    version = await world.release(named)

    checks = version.checks
    assert checks is not None
    assert (checks.status, checks.content_version) == (CheckStatus.PASSED, str(newer))
    (member,) = checks.members
    assert (member.status, member.written_against) == (MemberCheckStatus.PASSED, str(older))
    assert member.problems == ()
    assert [result.kind for result in checks.shapes.results] == [CheckKind.SHAPES], (
        "the newer version's one shapes item ran, once, on the merged release"
    )
    assert version.release.context.model_versions == (str(newer),)
    stored = await knowledge.datasets.version(world.datasets[-1], 1)
    assert stored == version, "the report is stored with the version"


async def test_member_shapes_judge_the_published_iris_not_the_working_state_names(
    content_module: ContentModule, knowledge: KnowledgeData
) -> None:
    """An IRI-sensitive shape (here `sh:pattern` on the person's own IRI) passes on the
    submitted `urn:dmw:entity:` names; the release publishes stable IRIs, so it runs on
    those and refuses, rather than reporting a pass the frozen RDF would not earn."""
    world = _World(content_module, knowledge)
    model = await world.merged(MODEL, URN_ONLY)
    document = await world.document()
    triples = _person("ada")
    submitted = await content_module.instance_data.check(
        model, prefixes="", statements=["\n".join(triples)]
    )
    assert submitted.problems == (), "the working-state names pass at submission"
    member = await world.accepted(model, document, 7, *triples)

    with pytest.raises(DmwError) as refused:
        await world.release(member)

    (checked,) = _refused_checks(refused.value).members
    assert checked.status is MemberCheckStatus.FAILED
    assert any("must keep its working-state name" in p.reason for p in checked.problems)
    assert any("/entities/ada" in p.reason for p in checked.problems), "the published IRI"


def _someone_knows(person: str) -> ShapesContent:
    """`sh:targetNode` on one published individual: someone in the release must know it."""
    return ShapesContent(
        kind="shapes",
        name="Ada is known",
        turtle=PREFIXES
        + f"""
ex:KnownShape a sh:NodeShape ; sh:targetNode <{person}> ;
    sh:property [ sh:path [ sh:inversePath ex:knows ] ; sh:minCount 1 ;
        sh:message "Someone must know this person." ] .
""",
        inference=InferenceMode.NONE,
    )


async def test_a_targeted_individuals_required_data_may_come_from_another_member(
    content_module: ContentModule, knowledge: KnowledgeData
) -> None:
    """The release is checked as a whole: Ada's member says nothing of who knows her; Bert's
    member does. Shapes per member refused this valid release (Sol review, round 2)."""
    world = _World(content_module, knowledge)
    model = await world.merged(MODEL)
    document = await world.document()
    ada = await world.accepted(
        model, document, 7, *_person("ada", f'<urn:dmw:entity:ada> <{EX}name> "Ada" .')
    )
    source = ada.source
    ada_iri = knowledge.iris.extracted_entity(source.thread_id, source.entry_number, "ada").value
    bert = await world.accepted(
        model,
        document,
        17,
        *_person(
            "bert",
            f'<urn:dmw:entity:bert> <{EX}name> "Bert" .',
            f"<urn:dmw:entity:bert> <{EX}knows> <{ada_iri}> .",
        ),
    )
    await world.merged(_someone_knows(ada_iri))

    version = await world.release(ada, bert)

    assert version.checks is not None
    assert version.checks.status is CheckStatus.PASSED
    assert version.checks.shapes.results[0].status is CheckStatus.PASSED


async def test_a_truly_missing_property_is_refused_and_names_the_member(
    content_module: ContentModule, knowledge: KnowledgeData
) -> None:
    world = _World(content_module, knowledge)
    model = await world.merged(MODEL)
    document = await world.document()
    ada = await world.accepted(
        model, document, 7, *_person("ada", f'<urn:dmw:entity:ada> <{EX}name> "Ada" .')
    )
    source = ada.source
    ada_iri = knowledge.iris.extracted_entity(source.thread_id, source.entry_number, "ada").value
    await world.merged(_someone_knows(ada_iri))

    with pytest.raises(DmwError) as refused:
        await world.release(ada)

    checks = _refused_checks(refused.value)
    (member,) = checks.members
    assert (member.extraction, member.status) == (str(ada.key), MemberCheckStatus.FAILED)
    (problem,) = member.problems
    assert "Someone must know this person." in problem.reason
    assert ada_iri in problem.reason
    assert checks.shapes.results[0].finding_count == 1
    assert checks.attribution_complete, "every finding is listed, so the outcome is established"
    assert (member.terms, member.shapes) == (TermsOutcome.PASSED, ShapesOutcome.FAILED)


async def test_members_the_capped_listing_cannot_judge_are_not_determined_never_passed(
    content_module: ContentModule, knowledge: KnowledgeData
) -> None:
    """The Sol review's case (round 3): 400 members each lack the required name; the engine
    counts 400 violations and lists 100. The 100 attributed members fail; the other 300 are
    `not_determined`, not "pass", and not assumed to fail. Their terms pass."""
    world = _World(content_module, knowledge)
    model = await world.merged(MODEL)
    document = await world.document()
    members = [
        await world.accepted(model, document, 7 + 10 * index, *_person(f"person{index}"))
        for index in range(400)
    ]
    await world.merged(NAMES_REQUIRED)

    with pytest.raises(DmwError) as refused:
        await world.release(*members)

    checks = _refused_checks(refused.value)
    (result,) = checks.shapes.results
    assert (result.finding_count, len(result.findings)) == (400, 100)
    assert not checks.attribution_complete
    outcomes = Counter((m.status, m.terms, m.shapes) for m in checks.members)
    assert outcomes == {
        (MemberCheckStatus.FAILED, TermsOutcome.PASSED, ShapesOutcome.FAILED): 100,
        (
            MemberCheckStatus.NOT_DETERMINED,
            TermsOutcome.PASSED,
            ShapesOutcome.NOT_DETERMINED,
        ): 300,
    }
    assert all(not m.problems for m in checks.members if m.shapes is ShapesOutcome.NOT_DETERMINED)
    assert checks.status is CheckStatus.FAILED


async def test_a_chosen_merged_model_version_is_what_the_release_is_checked_against(
    content_module: ContentModule, knowledge: KnowledgeData
) -> None:
    """K-12: the release dialog may pick an older merged model version; a commit that is
    not on `main` is refused before anything is checked."""
    world = _World(content_module, knowledge)
    older = await world.merged(MODEL)
    document = await world.document()
    nameless = await world.accepted(older, document, 7, *_person("ada"))
    await world.merged(NAMES_REQUIRED)
    dataset = await new_dataset(
        knowledge,
        world.project,
        DatasetMetadata(title="Fictional persons", description="", licence="CC0-1.0", keywords=()),
        CURATOR,
    )
    identifier = DatasetId.parse(dataset.dataset_id)
    with pytest.raises(DmwError) as unknown:
        await next_version(
            knowledge,
            identifier,
            members=[nameless.key],
            expected_latest_version=0,
            actor=CURATOR,
            model_version=GitObjectId.parse("1" * 40),
        )
    assert unknown.value.code is ErrorCode.RESOURCE_NOT_FOUND
    assert unknown.value.details["resource_kind"] == "project_content_version"

    version = await next_version(
        knowledge,
        identifier,
        members=[nameless.key],
        expected_latest_version=0,
        actor=CURATOR,
        model_version=older.commit,
    )
    assert version.checks is not None
    assert (version.checks.status, version.checks.content_version) == (
        CheckStatus.PASSED,
        str(older),
    )
    assert version.release.context.model_versions == (str(older),)
