"""The conflict check's levels for requirements §6.10's examples (reviews.md R-5), and the
pure parts it rests on. Fictional ontologies, examples and questions only."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final, cast

import pytest

from dmw.content.conflicts.findings import CheckRegression, conflict_outcome
from dmw.content.conflicts.model import (
    ConflictCheckId,
    ConflictCheckRun,
    ConflictRules,
    FindingItem,
    TermChange,
)
from dmw.content.ontology.model_graph import TermLabel
from dmw.content.persistence.conflict_checks_mongo import _document, _run
from dmw.content.public.project import (
    CompetencyQuestionContent,
    CreateItem,
    FewShotExampleContent,
    OntologyModuleContent,
    ProjectItemKind,
    ReplaceItem,
)
from dmw.content.public.reviews import ConflictLevel, FindingKind, TermChangeKind
from dmw.content.rdf.sparql_terms import sparql_terms
from dmw.kernel.ids import ChangeSetId, CollectionId, ItemId, ProjectId, UserId
from dmw.kernel.refs import CollectionVersionRef, GitObjectId, VersionRef
from tests.fictional_ontologies import FICTIONAL_NAMESPACE, PREFIXES
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.public.reviews import ConflictFinding
    from tests.content.in_memory_records import InMemoryContentRecords

AUTHOR: Final = UserId.generate()
EX: Final = FICTIONAL_NAMESPACE
CORE: Final = (
    PREFIXES
    + """
ex:Person a owl:Class ; rdfs:label "Person"@en .
ex:Monk a owl:Class ; rdfs:label "Monk"@en ; rdfs:subClassOf ex:Person .
ex:Monastery a owl:Class ; rdfs:label "Monastery"@en .
ex:livesIn a owl:ObjectProperty ; rdfs:domain ex:Person ; rdfs:range ex:Monastery .
"""
)
MONK_QUERY: Final = (
    f"PREFIX ex: <{EX}> # monks and where they live\n"
    "SELECT ?monk ?place WHERE { ?monk a ex:Monk ; ex:livesIn ?place . "
    'FILTER(?place != "ex:NotATerm") }'
)


def _core(turtle: str) -> OntologyModuleContent:
    return OntologyModuleContent(kind="ontology_module", name="Fictional core", turtle=turtle)


async def _merged_base(content: ContentModule) -> tuple[ProjectId, ItemId]:
    """A merged model: the core, an example using ex:Monk and a question asking for monks."""
    project = ProjectId.generate()
    example = FewShotExampleContent(
        kind="few_shot_example",
        name="Monk in an abbey",
        input_text="Gerold Erdacht, monk of the fictional abbey of Sonstwo.",
        source=None,
        output_turtle=PREFIXES + "ex:gerold a ex:Monk ; ex:livesIn ex:sonstwo .",
        notes="",
        tags=("people",),
    )
    question = CompetencyQuestionContent(
        kind="competency_question",
        question="Which monks lived where?",
        sparql=MONK_QUERY,
        example_answer=None,
        expected_result=None,
        tags=(),
    )
    view = await content.project_change_sets.propose_change_set(
        project_id=project,
        title="The fictional base",
        edits=[CreateItem(_core(CORE)), CreateItem(example), CreateItem(question)],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )
    await content.change_sets.merge_change_set(
        view.record.change_set_id, reviewed_head=view.diff.head, actor=AUTHOR, reason="Base."
    )
    core = next(item for item in view.diff.items if item.kind is ProjectItemKind.ONTOLOGY_MODULE)
    return project, core.item_id


async def _conflicts_of(
    content: ContentModule, records: InMemoryContentRecords, turtle: str
) -> ConflictCheckRun:
    project, core = await _merged_base(content)
    view = await content.project_change_sets.propose_change_set(
        project_id=project,
        title="Change the core",
        edits=[ReplaceItem(item_id=core, content=_core(turtle))],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )
    run = await records.conflict_checks.latest_for(view.record.change_set_id, view.diff.head)
    assert run is not None
    return run


def _used(run: ConflictCheckRun, term: str) -> dict[ProjectItemKind, ConflictFinding]:
    return {
        finding.item.kind: finding
        for finding in run.outcome.findings
        if finding.item is not None and finding.term == term
    }


@pytest.mark.asyncio
async def test_renaming_a_class_used_by_an_example_and_a_question_is_a_conflict(
    content_module: ContentModule, content_records: InMemoryContentRecords
) -> None:
    run = await _conflicts_of(
        content_module, content_records, CORE.replace("ex:Monk", "ex:Monastic")
    )

    used = _used(run, f"{EX}Monk")
    assert set(used) == {ProjectItemKind.FEW_SHOT_EXAMPLE, ProjectItemKind.COMPETENCY_QUESTION}
    assert {finding.level for finding in used.values()} == {ConflictLevel.CONFLICT}
    assert used[ProjectItemKind.FEW_SHOT_EXAMPLE].renamed_to == f"{EX}Monastic"
    assert TermChangeKind.RENAMED in used[ProjectItemKind.FEW_SHOT_EXAMPLE].term_change_kinds
    assert run.outcome.findings[0].item is not None
    assert run.outcome.findings[0].item.kind is ProjectItemKind.FEW_SHOT_EXAMPLE
    assert run.outcome.counts[ConflictLevel.CONFLICT] == len(used)
    assert run.rules.rules_version == "default@2"


@pytest.mark.asyncio
async def test_a_changed_superclass_of_a_used_class_is_a_check(
    content_module: ContentModule, content_records: InMemoryContentRecords
) -> None:
    changed = CORE.replace(
        "rdfs:subClassOf ex:Person .", "rdfs:subClassOf ex:Agent .\nex:Agent a owl:Class ."
    )

    run = await _conflicts_of(content_module, content_records, changed)

    used = _used(run, f"{EX}Monk")
    assert set(used) == {ProjectItemKind.FEW_SHOT_EXAMPLE, ProjectItemKind.COMPETENCY_QUESTION}
    assert {finding.level for finding in used.values()} == {ConflictLevel.CHECK}
    assert run.outcome.counts[ConflictLevel.CONFLICT] == 0


@pytest.mark.asyncio
async def test_a_new_class_nobody_uses_is_info(
    content_module: ContentModule, content_records: InMemoryContentRecords
) -> None:
    run = await _conflicts_of(
        content_module, content_records, CORE + 'ex:Abbey a owl:Class ; rdfs:label "Abbey"@en .\n'
    )

    assert [(finding.kind, finding.level, finding.term) for finding in run.outcome.findings] == [
        (FindingKind.UNUSED_TERM_CHANGED, ConflictLevel.INFO, f"{EX}Abbey")
    ]


@pytest.mark.asyncio
async def test_an_update_that_only_adds_and_widens_tells_no_item_of_a_change(
    content_module: ContentModule, content_records: InMemoryContentRecords
) -> None:
    """#250: a new subclass and a new property point to used terms, and a used property's
    domain is widened; none of the used terms changed."""
    additive = CORE.replace(
        "rdfs:domain ex:Person ;",
        "rdfs:domain [ a owl:Class ; owl:unionOf ( ex:Person ex:Abbot ) ] ;",
    ) + (
        'ex:Abbot a owl:Class ; rdfs:label "Abbot"@en ; rdfs:subClassOf ex:Monk .\n'
        "ex:governs a owl:ObjectProperty ; rdfs:domain ex:Abbot ; rdfs:range ex:Monastery .\n"
    )

    run = await _conflicts_of(content_module, content_records, additive)

    assert [f for f in run.outcome.findings if f.kind is FindingKind.TERM_USED] == []
    assert {change.iri for change in run.outcome.term_changes} == {f"{EX}Abbot", f"{EX}governs"}
    assert run.outcome.counts[ConflictLevel.CONFLICT] == 0


@pytest.mark.asyncio
async def test_skos_annotations_change_the_annotated_term_not_the_skos_properties(
    content_module: ContentModule, content_records: InMemoryContentRecords
) -> None:
    annotated = (
        "@prefix skos: <http://www.w3.org/2004/02/skos/core#> .\n"
        + CORE.replace(
            'rdfs:label "Monk"@en ;',
            'rdfs:label "Monk"@en ; skos:definition "A member of a fictional order."@en ;\n'
            '    skos:example "Gerold Erdacht of Sonstwo."@en ;',
        )
        + 'ex:Abbey a owl:Class ; skos:prefLabel "Abbey"@en ; skos:definition "A house."@en .\n'
    )

    run = await _conflicts_of(content_module, content_records, annotated)

    terms = {change.iri: change.kinds for change in run.outcome.term_changes}
    assert terms == {
        f"{EX}Monk": (TermChangeKind.WORDING_CHANGED, TermChangeKind.DEFINITION_CHANGED),
        f"{EX}Abbey": (TermChangeKind.ADDED,),
    }, "skos:definition, skos:example and skos:prefLabel are no changed terms"
    assert set(_used(run, f"{EX}Monk")) == {
        ProjectItemKind.FEW_SHOT_EXAMPLE,
        ProjectItemKind.COMPETENCY_QUESTION,
    }, "the annotated term's users are still told"
    assert [finding.term for finding in run.outcome.findings if finding.item is None] == [
        f"{EX}Abbey"
    ]


@pytest.mark.asyncio
async def test_notes_on_a_used_class_tell_nothing_that_uses_it(
    content_module: ContentModule, content_records: InMemoryContentRecords
) -> None:
    noted = "@prefix skos: <http://www.w3.org/2004/02/skos/core#> .\n" + CORE.replace(
        'rdfs:label "Monk"@en ;',
        'rdfs:label "Monk"@en , "Mönch"@de ;\n'
        '    skos:scopeNote "Not a lay brother."@en , "Kein Laienbruder."@de ;',
    )
    noted_and_moved = noted.replace(
        "rdfs:subClassOf ex:Person .", "rdfs:subClassOf ex:Agent .\nex:Agent a owl:Class ."
    )

    notes_only = await _conflicts_of(content_module, content_records, noted)
    with_a_new_parent = await _conflicts_of(content_module, content_records, noted_and_moved)

    assert [(change.iri, change.kinds) for change in notes_only.outcome.term_changes] == [
        (f"{EX}Monk", (TermChangeKind.WORDING_CHANGED,))
    ], "the term is still listed as changed, so its review has a section for it"
    assert notes_only.outcome.findings == ()
    assert set(notes_only.outcome.counts.values()) <= {0}
    assert {f.level for f in _used(with_a_new_parent, f"{EX}Monk").values()} == {
        ConflictLevel.CHECK
    }, "a real change of meaning beside the notes still tells the term's users"


@pytest.mark.asyncio
async def test_a_first_model_with_an_ontology_header_adds_terms_and_conflicts_with_nothing(
    content_module: ContentModule, content_records: InMemoryContentRecords
) -> None:
    project = ProjectId.generate()
    header = f"<{EX}> a owl:Ontology ; rdfs:label 'Fictional core'@en .\n"
    view = await content_module.project_change_sets.propose_change_set(
        project_id=project,
        title="First model",
        edits=[CreateItem(content=_core(CORE + header))],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )

    run = await content_records.conflict_checks.latest_for(
        view.record.change_set_id, view.diff.head
    )

    assert run is not None
    assert {change.kinds for change in run.outcome.term_changes} == {(TermChangeKind.ADDED,)}
    assert run.outcome.counts[ConflictLevel.CONFLICT] == 0


def test_sparql_terms_are_iris_and_declared_prefixed_names_outside_strings_and_comments() -> None:
    assert sparql_terms(MONK_QUERY) == {f"{EX}Monk", f"{EX}livesIn"}
    assert sparql_terms(
        "SELECT * WHERE { ?s <http://www.w3.org/2000/01/rdf-schema#label> ?o }"
    ) == (frozenset())


def test_findings_on_items_of_every_kind_are_ordered_few_shot_examples_first() -> None:
    rules = ConflictRules(
        rules_version="1",
        term_levels=dict.fromkeys(TermChangeKind, ConflictLevel.CHECK),
        check_regressed=ConflictLevel.CHECK,
        unused_term_changed=ConflictLevel.INFO,
    )
    regressions = [
        CheckRegression(
            check_id=f"check-{kind.value}",
            item=FindingItem(
                kind=kind,
                item_id=(item_id := ItemId.generate()),
                name=f"Fictional {kind.value}",
                reference=VersionRef(item_id=item_id, version=GitObjectId.parse("1" * 40)),
            ),
        )
        for kind in reversed(ProjectItemKind)
    ]

    outcome = conflict_outcome([], [], regressions, rules=rules, maximum_listed=100)

    kinds = [finding.item.kind for finding in outcome.findings if finding.item is not None]
    assert sorted(kinds) == sorted(ProjectItemKind)
    assert kinds[0] is ProjectItemKind.FEW_SHOT_EXAMPLE


@pytest.mark.asyncio
async def test_a_changed_term_keeps_each_label_with_its_language(
    content_module: ContentModule, content_records: InMemoryContentRecords
) -> None:
    # R3-1: a review names the term in its reader's language, so the run keeps every label's.
    changed = CORE.replace(
        'ex:Monk a owl:Class ; rdfs:label "Monk"@en ;',
        'ex:Monk a owl:Class ; rdfs:label "Mönch"@de , "Monk"@en ;',
    )

    run = await _conflicts_of(content_module, content_records, changed)

    monk = next(change for change in run.outcome.term_changes if change.iri == f"{EX}Monk")
    assert set(monk.labels) == {TermLabel("Mönch", "de"), TermLabel("Monk", "en")}


def test_a_run_stored_before_labels_kept_their_language_reads_them_untagged() -> None:
    rules = ConflictRules(
        rules_version="1",
        term_levels=dict.fromkeys(TermChangeKind, ConflictLevel.CHECK),
        check_regressed=ConflictLevel.CHECK,
        unused_term_changed=ConflictLevel.INFO,
    )
    changes = [
        TermChange(
            iri=f"{EX}Monk",
            kinds=(TermChangeKind.ADDED,),
            labels=(TermLabel("Monk", "en"),),
            renamed_to=None,
        )
    ]
    run = ConflictCheckRun(
        conflict_check_id=ConflictCheckId.generate(),
        change_set_id=ChangeSetId.generate(),
        version=CollectionVersionRef(
            collection_id=CollectionId.generate(), commit=GitObjectId.parse("1" * 40)
        ),
        base_commit=GitObjectId.parse("2" * 40),
        ran_at=datetime(2026, 10, 29, tzinfo=UTC),
        rules=rules,
        outcome=conflict_outcome(changes, [], [], rules=rules, maximum_listed=100),
        base_checked=False,
    )
    document = _document(run).to_document()
    stored_changes = cast("list[dict[str, object]]", document["term_changes"])
    stored_changes[0]["labels"] = ["Monk"]

    assert _run(document).outcome.term_changes[0].labels == (TermLabel("Monk", None),)
