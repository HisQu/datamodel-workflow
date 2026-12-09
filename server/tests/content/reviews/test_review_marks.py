"""Review units and marks (curation-ui.md CU-2, CU-5), a curator's term rename, and the
merge's release note. Fictional ontologies only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.process import OntologyTermKind
from dmw.content.public.project import (
    CreateItem,
    ItemLocation,
    OntologyModuleContent,
    ProjectItemKind,
    ReplaceItem,
)
from dmw.content.public.reviews import (
    MarkVerdict,
    ReleaseNote,
    ReviewDecisionKind,
    UnitChange,
    UnitKind,
    VersionBump,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, UserId
from tests.fictional_ontologies import FICTIONAL_NAMESPACE, PREFIXES
from tests.support import admit_any_pins, sole_curator

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.public.project import ChangeSetView
    from dmw.kernel.ids import ItemId

ADA: Final = UserId.generate()
EX: Final = FICTIONAL_NAMESPACE
CORE: Final = PREFIXES + 'ex:Monastery a owl:Class ; rdfs:label "Monastery"@en .\n'
TWO: Final = 'ex:Abbey a owl:Class ; rdfs:label "Abbey"@en .\nex:Priory a owl:Class .\n'


def _module(turtle: str) -> OntologyModuleContent:
    return OntologyModuleContent(kind="ontology_module", name="Fictional core", turtle=turtle)


async def _proposal(
    content: ContentModule, *, before: str = CORE, after: str = CORE + TWO
) -> tuple[ChangeSetView, ItemId]:
    project = ProjectId.generate()
    base = await content.project_change_sets.propose_change_set(
        project_id=project,
        title="Base",
        edits=[CreateItem(_module(before))],
        actor=ADA,
        admit_pins=admit_any_pins,
    )
    await content.change_sets.merge_change_set(
        base.record.change_set_id, reviewed_head=base.diff.head, actor=ADA, reason="Base."
    )
    core = base.diff.items[0].item_id
    view = await content.project_change_sets.propose_change_set(
        project_id=project,
        title="Two houses",
        edits=[ReplaceItem(item_id=core, content=_module(after))],
        actor=ADA,
        admit_pins=admit_any_pins,
    )
    return view, core


@pytest.mark.asyncio
async def test_the_outline_shows_the_terms_the_model_diff_changes_and_the_module_the_rest(
    content_module: ContentModule,
) -> None:
    """#250, 2 Dec: the outline's terms are the ones `term_changes` judges changed, each with
    that change and its kind; a widened domain and the header's new version change no term,
    so they stay with the module, whose unit is there even when every term has its own."""
    header = '<https://example.org/fictional-ontology> a owl:Ontology ; owl:versionInfo "{}" .\n'
    holds = "ex:holds a owl:ObjectProperty ; rdfs:domain {} .\n"
    union = "[ a owl:Class ; owl:unionOf ( ex:Monastery ex:Abbey ) ]"
    view, core = await _proposal(
        content_module,
        before=CORE + header.format("1") + holds.format("ex:Monastery"),
        after=CORE.replace('"Monastery"@en', '"Cloister"@en')
        + "ex:Abbey a owl:Class .\n"
        + header.format("2")
        + holds.format(union),
    )

    units = (await content_module.review_marks.units_and_marks(view.record.change_set_id)).units

    terms = [(u.term, u.change, u.term_kind) for u in units if u.kind is UnitKind.TERM]
    assert terms == [
        (f"{EX}Abbey", UnitChange.ADDED, OntologyTermKind.CLASS),
        (f"{EX}Monastery", UnitChange.CHANGED, OntologyTermKind.CLASS),
    ]
    [module] = [unit for unit in units if unit.kind is UnitKind.ITEM]
    assert (module.key, module.added_count, module.removed_count) == (f"item:{core}", 8, 2)


@pytest.mark.asyncio
async def test_a_term_changed_only_by_a_statement_about_another_has_its_row(
    content_module: ContentModule,
) -> None:
    """Sol review of 2 Dec (S1): a symmetric statement changes both ends, so the far end has
    its own row too, holding the statement that names it."""
    houses = CORE + "ex:Abbey a owl:Class .\n"
    view, _ = await _proposal(
        content_module, before=houses, after=houses + "ex:Monastery owl:disjointWith ex:Abbey .\n"
    )

    units = (await content_module.review_marks.units_and_marks(view.record.change_set_id)).units

    rows = {u.term: u.added_count for u in units if u.kind is UnitKind.TERM}
    assert rows == {f"{EX}Abbey": 1, f"{EX}Monastery": 1}


@pytest.mark.asyncio
async def test_a_mark_carries_over_while_its_unit_stays_the_same(
    content_module: ContentModule,
) -> None:
    view, core = await _proposal(content_module)
    change_set = view.record.change_set_id
    marks = content_module.review_marks
    units = await marks.units_and_marks(change_set)
    assert {unit.key for unit in units.units if unit.kind is UnitKind.TERM} == {
        f"term:{EX}Abbey",
        f"term:{EX}Priory",
    }
    for term in ("Abbey", "Priory"):
        await marks.mark(
            change_set,
            head=view.diff.head,
            unit_key=f"term:{EX}{term}",
            verdict=MarkVerdict.OK,
            note="",
            actor=ADA,
        )

    edited = TWO.replace("ex:Priory a owl:Class .", 'ex:Priory a owl:Class ; rdfs:label "P"@en .')
    await content_module.project_change_sets.commit_item_edits(
        change_set,
        expected_head=view.diff.head,
        edits=[ReplaceItem(item_id=core, content=_module(CORE + edited))],
        actor=ADA,
        admit_pins=admit_any_pins,
    )

    after = await marks.units_and_marks(change_set)
    current = {view.mark.unit_key: view.current for view in after.marks}
    assert current == {f"term:{EX}Abbey": True, f"term:{EX}Priory": False}


@pytest.mark.asyncio
async def test_needs_change_needs_a_note_and_a_stale_head_is_refused(
    content_module: ContentModule,
) -> None:
    view, _ = await _proposal(content_module)
    change_set = view.record.change_set_id
    with pytest.raises(DmwError) as no_note:
        await content_module.review_marks.mark(
            change_set,
            head=view.diff.head,
            unit_key=f"term:{EX}Abbey",
            verdict=MarkVerdict.NEEDS_CHANGE,
            note=" ",
            actor=ADA,
        )
    assert no_note.value.code is ErrorCode.INVALID_VALUE
    with pytest.raises(DmwError) as stale:
        await content_module.review_marks.mark(
            change_set,
            head=view.record.base_commit,
            unit_key="conversation",
            verdict=MarkVerdict.OK,
            note="",
            actor=ADA,
        )
    assert stale.value.code is ErrorCode.REVIEW_DECISION_STALE


@pytest.mark.asyncio
async def test_a_curator_renames_a_new_term_and_merges_with_a_release_note(
    content_module: ContentModule,
) -> None:
    view, core = await _proposal(content_module)
    change_set = view.record.change_set_id

    renamed = await content_module.candidates.rename_term(
        change_set,
        expected_head=view.diff.head,
        term=f"{EX}Priory",
        new_iri=f"{EX}Convent",
        actor=ADA,
    )

    module = next(item for item in renamed.diff.items if item.item_id == core)
    added = module.content.added_triples  # type: ignore[union-attr]
    assert any(line.startswith(f"<{EX}Convent> ") for line in added)
    assert not any(f"<{EX}Priory>" in line for line in added)
    with pytest.raises(DmwError):
        await content_module.candidates.rename_term(
            change_set,
            expected_head=renamed.diff.head,
            term=f"{EX}Convent",
            new_iri=f"{EX}Monastery",
            actor=ADA,
        )

    merged = await content_module.reviews.merge(
        change_set,
        reviewed_head=renamed.diff.head,
        covered_items=frozenset({ItemLocation(kind=ProjectItemKind.ONTOLOGY_MODULE, item_id=core)}),
        acknowledgement=None,
        reason="Two houses.",
        actor=ADA,
        second_reviewer_required=sole_curator,
        release=ReleaseNote(note="Adds Abbey and Convent.", version_bump=VersionBump.MINOR),
    )
    merge = next(d for d in merged.decisions if d.kind is ReviewDecisionKind.MERGE)
    assert merge.release == ReleaseNote(
        note="Adds Abbey and Convent.", version_bump=VersionBump.MINOR
    )
