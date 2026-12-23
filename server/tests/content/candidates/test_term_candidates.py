"""Candidate proposals (curation-ui.md CU-6): the lexical matcher on every head, and keep,
merge into and drop as one commit each. Fictional ontologies, examples and questions."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.candidates.lexical import jaro_winkler, normalised
from dmw.content.process.translations import LabelListTranslation
from dmw.content.public.process import Label, LabelListContent
from dmw.content.public.project import (
    CompetencyQuestionContent,
    CreateItem,
    FewShotExampleContent,
    OntologyModuleContent,
    ReplaceItem,
)
from dmw.content.public.reviews import (
    CandidateScores,
    CandidateSource,
    CandidateSourceKind,
    CandidateState,
    FieldAction,
    FieldChoice,
    ResolutionKind,
    ResolutionRequest,
)
from dmw.content.rdf.sparql_terms import rewritten_sparql
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, UserId
from tests.fictional_ontologies import FICTIONAL_NAMESPACE, PREFIXES
from tests.support import admit_any_pins, in_a_strict_team

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.public.project import ChangeSetView
    from dmw.content.public.reviews import TermCandidate
    from dmw.kernel.ids import ItemId

ADA: Final = UserId.generate()
BO: Final = UserId.generate()
EX: Final = FICTIONAL_NAMESPACE
GERMAN_HOUSES: Final = LabelListTranslation(
    name="Häuser", description="", label_names={"abbey": "Abtei"}
)
SKOS_PREFIX: Final = "@prefix skos: <http://www.w3.org/2004/02/skos/core#> .\n"
CORE: Final = (
    PREFIXES
    + SKOS_PREFIX
    + """
ex:ReligiousHouse a owl:Class ; rdfs:label "Religious house"@en .
ex:Monastery a owl:Class ; rdfs:label "Monastery"@en ; skos:altLabel "Abtei"@de ;
    rdfs:subClassOf ex:ReligiousHouse .
ex:livesIn a owl:ObjectProperty ; rdfs:label "lives in"@en .
"""
)
ABBEY: Final = """
ex:Abbey a owl:Class ; rdfs:label "Abbey"@en, "Abtei"@de ;
    skos:altLabel "Abbatia"@la ; skos:definition "A house of monks under an abbot."@en ;
    rdfs:subClassOf ex:ReligiousHouse .
ex:Priory a owl:Class ; rdfs:label "Priory"@en ; rdfs:subClassOf ex:Abbey .
"""
QUERY: Final = f"PREFIX ex: <{EX}>\nSELECT ?a WHERE {{ ?a a ex:Abbey }}"


def _module(turtle: str, name: str = "Fictional core") -> OntologyModuleContent:
    return OntologyModuleContent(kind="ontology_module", name=name, turtle=turtle)


async def _proposal(content: ContentModule) -> tuple[ChangeSetView, ItemId, ItemId]:
    """A merged core and an empty second module; Bo adds Abbey, Priory, an example, a
    question and a label list that use Abbey."""
    project = ProjectId.generate()
    base = await content.project_change_sets.propose_change_set(
        project_id=project,
        title="The fictional base",
        edits=[
            CreateItem(_module(CORE)),
            CreateItem(_module(PREFIXES + "ex:extra a owl:Ontology .", "Fictional extra")),
        ],
        actor=ADA,
        admit_pins=admit_any_pins,
    )
    await content.change_sets.merge_change_set(
        base.record.change_set_id, reviewed_head=base.diff.head, actor=ADA, reason="Base."
    )
    core, extra = (item.item_id for item in base.diff.items)
    if next(i for i in base.diff.items if i.item_id == core).name != "Fictional core":
        core, extra = extra, core
    example = FewShotExampleContent(
        kind="few_shot_example",
        name="An abbey",
        input_text="The fictional abbey of Sonstwo.",
        source=None,
        output_turtle=PREFIXES + "ex:sonstwo a ex:Abbey .",
        notes="",
        tags=(),
    )
    question = CompetencyQuestionContent(
        kind="competency_question",
        question="Which abbeys are there?",
        sparql=QUERY,
        example_answer=None,
        expected_result=None,
        tags=(),
    )
    labels = LabelListContent(
        kind="label_list",
        name="Houses",
        description="",
        labels=(
            Label(
                key="abbey",
                name="Abbey",
                description="",
                guidelines="",
                examples=(),
                ontology_terms=(f"{EX}Abbey",),
            ),
        ),
        translations={"de": GERMAN_HOUSES},
    )
    view = await content.project_change_sets.propose_change_set(
        project_id=project,
        title="Abbeys",
        edits=[
            ReplaceItem(item_id=core, content=_module(CORE + ABBEY)),
            CreateItem(example),
            CreateItem(question),
            CreateItem(labels),
        ],
        actor=BO,
        admit_pins=admit_any_pins,
    )
    return view, core, extra


async def _candidate(content: ContentModule, view: ChangeSetView, target: str) -> TermCandidate:
    listing = await content.candidates.list_candidates(view.record.change_set_id)
    return next(
        v.candidate
        for v in listing.candidates
        if v.candidate.term == f"{EX}Abbey" and v.candidate.target == target
    )


def test_jaro_winkler_and_normalising_are_as_v1() -> None:
    assert jaro_winkler("martha", "marhta") == pytest.approx(0.9611, abs=1e-4)
    assert jaro_winkler("", "") == 0.0
    assert normalised("Religious_House-") == "religious house"


def test_sparql_rewriting_keeps_strings_and_comments() -> None:
    query = f'PREFIX ex: <{EX}>\nSELECT * {{ ?a a ex:Abbey ; ex:p "ex:Abbey" }} # ex:Abbey'
    rewritten, count = rewritten_sparql(query, f"{EX}Abbey", f"{EX}Monastery")
    assert count == 1
    assert "?a a ex:Monastery" in rewritten
    assert '"ex:Abbey"' in rewritten
    assert rewritten.endswith("# ex:Abbey")


@pytest.mark.asyncio
async def test_the_matcher_proposes_a_look_alike_with_its_evidence(
    content_module: ContentModule,
) -> None:
    view, _, _ = await _proposal(content_module)

    candidate = await _candidate(content_module, view, f"{EX}Monastery")

    assert candidate.state is CandidateState.OPEN
    assert candidate.scores.lexical == 1.0
    assert candidate.sources[0].kind is CandidateSourceKind.BUILTIN_LEXICAL
    texts = [evidence.text for evidence in candidate.evidence]
    assert any("'Abtei'@de equals altLabel 'Abtei'@de of Monastery" in text for text in texts)
    assert any(text == "same parent: Religious house" for text in texts)
    listing = await content_module.candidates.list_candidates(view.record.change_set_id)
    abbey = next(v for v in listing.candidates if v.candidate == candidate)
    assert abbey.needs_resolution
    assert {field.predicate for field in abbey.fields if field.differs} >= {
        "http://www.w3.org/2000/01/rdf-schema#label"
    }
    review = await content_module.reviews.review_view(
        view.record.change_set_id,
        caller_covered=frozenset(),
        second_reviewer_required=in_a_strict_team,
    )
    assert review.open_findings.open_candidate_count >= 1


@pytest.mark.asyncio
async def test_merge_into_rewrites_every_use_in_the_change_set_in_one_commit(
    content_module: ContentModule,
) -> None:
    view, core, _ = await _proposal(content_module)
    candidate = await _candidate(content_module, view, f"{EX}Monastery")

    resolved, after = await content_module.candidates.resolve(
        candidate.candidate_id,
        expected_head=view.diff.head,
        request=ResolutionRequest(
            kind=ResolutionKind.MERGE_INTO,
            field_choices=(
                FieldChoice("http://www.w3.org/2000/01/rdf-schema#label", FieldAction.ADD),
            ),
            reason="Same thing.",
        ),
        actor=ADA,
    )

    assert resolved.state is CandidateState.RESOLVED
    assert resolved.resolution is not None
    assert resolved.resolution.result_head == after.diff.head
    report = resolved.resolution.report
    assert {item.kind for item in report.items} == {
        "ontology_module",
        "few_shot_example",
        "competency_question",
        "label_list",
    }
    assert any("A house of monks" in line for line in report.dropped_triples)
    module = next(item for item in after.diff.items if item.item_id == core)
    added = "\n".join(module.content.added_triples)  # type: ignore[union-attr]
    assert f"<{EX}Abbey>" not in added
    assert (
        f"<{EX}Priory> <http://www.w3.org/2000/01/rdf-schema#subClassOf> <{EX}Monastery>" in added
    )
    assert '"Abbey"@en' in added
    assert "altLabel" in added
    labels = next(item for item in after.diff.items if item.kind == "label_list")
    assert labels.new is not None
    rewritten = await content_module.process_items.open_label_list(labels.new)
    assert rewritten.labels[0].ontology_terms == (f"{EX}Monastery",)
    assert rewritten.translations == {"de": GERMAN_HOUSES}, "a rewrite keeps the translations"
    model = await content_module.candidates.list_candidates(view.record.change_set_id)
    assert all(
        v.candidate.state is not CandidateState.OPEN
        for v in model.candidates
        if v.candidate.term == f"{EX}Abbey"
    )


@pytest.mark.asyncio
async def test_drop_is_refused_while_a_question_asks_about_the_term(
    content_module: ContentModule,
) -> None:
    view, _, _ = await _proposal(content_module)
    candidate = await _candidate(content_module, view, f"{EX}Monastery")

    with pytest.raises(DmwError) as raised:
        await content_module.candidates.resolve(
            candidate.candidate_id,
            expected_head=view.diff.head,
            request=ResolutionRequest(kind=ResolutionKind.DROP_NEW),
            actor=ADA,
        )

    assert raised.value.code is ErrorCode.INVALID_VALUE


@pytest.mark.asyncio
async def test_keep_new_as_a_narrower_term_in_another_module(
    content_module: ContentModule,
) -> None:
    view, core, extra = await _proposal(content_module)
    candidate = await _candidate(content_module, view, f"{EX}Monastery")

    resolved, after = await content_module.candidates.resolve(
        candidate.candidate_id,
        expected_head=view.diff.head,
        request=ResolutionRequest(kind=ResolutionKind.KEEP_NEW, narrower=True, module=extra),
        actor=ADA,
    )

    assert resolved.state is CandidateState.RESOLVED
    moved = next(item for item in after.diff.items if item.item_id == extra)
    added = "\n".join(moved.content.added_triples)  # type: ignore[union-attr]
    assert f"<{EX}Abbey> <http://www.w3.org/2000/01/rdf-schema#subClassOf> <{EX}Monastery>" in added
    assert '"Abbey"@en' in added
    core_item = next(item for item in after.diff.items if item.item_id == core)
    core_added = core_item.content.added_triples  # type: ignore[union-attr]
    assert not [line for line in core_added if line.startswith(f"<{EX}Abbey> ")]


@pytest.mark.asyncio
async def test_merging_across_kinds_and_stale_heads_are_refused(
    content_module: ContentModule,
) -> None:
    view, _, _ = await _proposal(content_module)

    with pytest.raises(DmwError) as incompatible:
        await content_module.candidates.propose(
            view.record.change_set_id,
            head=view.diff.head,
            term=f"{EX}Abbey",
            target=f"{EX}livesIn",
            scores=CandidateScores(total=0.9, semantic=0.9),
            evidence=(),
            source=CandidateSource(kind=CandidateSourceKind.PERSON, person=ADA),
            actor=ADA,
        )
    assert incompatible.value.code is ErrorCode.INVALID_VALUE

    candidate = await _candidate(content_module, view, f"{EX}Monastery")
    with pytest.raises(DmwError) as stale:
        await content_module.candidates.resolve(
            candidate.candidate_id,
            expected_head=view.record.base_commit,
            request=ResolutionRequest(kind=ResolutionKind.KEEP_NEW),
            actor=ADA,
        )
    assert stale.value.code is ErrorCode.CONTENT_VERSION_CONFLICT
