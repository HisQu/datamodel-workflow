"""A project's content through change sets (FR-VERSION-4, 7; FR-MODEL-1 to 5): proposing
checks the whole model at once, reformatting commits nothing, the diff is by triples, and
the combined version merges as one."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.project import (
    AtLeastOneSolutionExpectedResult,
    CompetencyQuestionContent,
    CreateItem,
    ListedTripleDiff,
    NothingToChange,
    OntologyModuleContent,
    ProjectItemKind,
    RdfItemVersion,
    ReplaceItem,
    ShapesContent,
)
from dmw.content.public.reviews import TermChangeKind
from dmw.content.public.versioning import ChangeSetState
from dmw.kernel.checks import CheckKind, CheckStatus, InferenceMode
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ItemId, ProjectId, UserId
from tests.fictional_ontologies import (
    CORE_TURTLE,
    CORE_TURTLE_REFORMATTED,
    EXAMPLES_TURTLE,
    FICTIONAL_NAMESPACE,
    PERSON_NAME_SHAPES_TURTLE,
    PERSONS_QUERY,
)
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.public.project import ChangeSetView, ItemDiff
    from tests.content.in_memory_records import InMemoryContentRecords

PROPOSER: Final = UserId.generate()
CURATOR: Final = UserId.generate()

pytestmark = pytest.mark.asyncio


def _module(name: str, turtle: str) -> OntologyModuleContent:
    return OntologyModuleContent(kind="ontology_module", name=name, turtle=turtle)


async def _proposed(content_module: ContentModule) -> ChangeSetView:
    return await content_module.project_change_sets.propose_change_set(
        project_id=ProjectId.generate(),
        title="Add the fictional model",
        edits=[
            CreateItem(_module("Fictional core", CORE_TURTLE)),
            CreateItem(_module("Fictional examples", EXAMPLES_TURTLE)),
            CreateItem(
                ShapesContent(
                    kind="shapes",
                    name="Persons have names",
                    turtle=PERSON_NAME_SHAPES_TURTLE,
                    inference=InferenceMode.OWL_2_RL,
                )
            ),
            CreateItem(
                CompetencyQuestionContent(
                    kind="competency_question",
                    question="Which persons are there?",
                    sparql=PERSONS_QUERY,
                    example_answer="Gerold, a fictional monk.",
                    expected_result=AtLeastOneSolutionExpectedResult(kind="at_least_one_solution"),
                    tags=("people", "people", " persons "),
                )
            ),
        ],
        actor=PROPOSER,
        admit_pins=admit_any_pins,
    )


def _item(view: ChangeSetView, name: str) -> ItemDiff:
    (item,) = (item for item in view.diff.items if item.name == name)
    return item


async def test_proposal_is_diffed_by_triples_and_checked_as_one_model(
    content_module: ContentModule,
) -> None:
    view = await _proposed(content_module)

    assert {item.kind for item in view.diff.items} == {
        ProjectItemKind.ONTOLOGY_MODULE,
        ProjectItemKind.SHAPES,
        ProjectItemKind.COMPETENCY_QUESTION,
    }
    core = _item(view, "Fictional core").content
    assert isinstance(core, ListedTripleDiff)
    assert (core.added_count, core.removed_count) == (15, 0)
    assert f"{FICTIONAL_NAMESPACE}livesIn" in core.touched_terms
    assert view.check_run is not None
    assert view.check_run.version.commit == view.diff.head
    statuses = {result.kind: result.status for result in view.check_run.report.results}
    # The shapes see the closure, in which the examples' monk is a person without a name.
    assert statuses == {
        CheckKind.SHAPES: CheckStatus.FAILED,
        CheckKind.COMPETENCY_QUESTION: CheckStatus.PASSED,
        CheckKind.CONSISTENCY: CheckStatus.PASSED,
        CheckKind.UNSATISFIABLE_CLASSES: CheckStatus.PASSED,
    }


async def test_reformatted_module_commits_nothing_and_runs_no_new_check(
    content_module: ContentModule,
) -> None:
    view = await _proposed(content_module)
    core = _item(view, "Fictional core")

    after = await content_module.project_change_sets.commit_item_edits(
        view.record.change_set_id,
        expected_head=view.diff.head,
        edits=[ReplaceItem(core.item_id, _module("Fictional core", CORE_TURTLE_REFORMATTED))],
        actor=PROPOSER,
        admit_pins=admit_any_pins,
    )

    assert after.diff.head == view.diff.head
    assert after.check_run == view.check_run


async def test_a_proposal_that_changes_nothing_opens_no_change_set(
    content_module: ContentModule, content_records: InMemoryContentRecords
) -> None:
    # The same graph written differently is stored as the same canonical file: nothing to
    # change, so no change set waits for a review with nothing in it. A real change opens one.
    view = await _proposed(content_module)
    await content_module.change_sets.merge_change_set(
        view.record.change_set_id, reviewed_head=view.diff.head, actor=CURATOR, reason="Fits."
    )
    core = _item(view, "Fictional core").item_id
    latest = await content_module.project_content.latest_version(view.project_id)
    opened = set(content_records.change_sets.records)

    unchanged = await content_module.project_change_sets.propose(
        project_id=view.project_id,
        title="Reformat the fictional core",
        edits=[ReplaceItem(core, _module("Fictional core", CORE_TURTLE_REFORMATTED))],
        actor=PROPOSER,
        admit_pins=admit_any_pins,
    )

    assert unchanged == NothingToChange(version=latest)
    assert set(content_records.change_sets.records) == opened
    changed = await content_module.project_change_sets.propose(
        project_id=view.project_id,
        title="Name the fictional persons",
        edits=[
            ReplaceItem(
                core, _module("Fictional core", CORE_TURTLE + "ex:name a owl:DatatypeProperty .\n")
            )
        ],
        actor=PROPOSER,
        admit_pins=admit_any_pins,
    )
    assert not isinstance(changed, NothingToChange)
    assert changed.record.change_set_id not in opened


async def test_real_change_is_committed_checked_and_shown_precisely(
    content_module: ContentModule,
) -> None:
    view = await _proposed(content_module)
    core = _item(view, "Fictional core")
    named = CORE_TURTLE + "ex:name a owl:DatatypeProperty .\n"

    after = await content_module.project_change_sets.commit_item_edits(
        view.record.change_set_id,
        expected_head=view.diff.head,
        edits=[ReplaceItem(core.item_id, _module("Fictional core", named))],
        actor=PROPOSER,
        admit_pins=admit_any_pins,
    )

    assert after.diff.head != view.diff.head
    assert after.check_run is not None
    assert after.check_run.version.commit == after.diff.head
    after_core = _item(after, "Fictional core").content
    assert isinstance(after_core, ListedTripleDiff)
    assert after_core.added_count == 16


async def test_an_ontology_modules_diff_says_which_terms_changed_by_label(
    content_module: ContentModule,
) -> None:
    """A review says first which terms a module's change adds, changes or removes, by label
    (#250, 2 Dec): a changed restriction is one changed term, not its triples."""
    first = await _proposed(content_module)
    await content_module.change_sets.merge_change_set(
        first.record.change_set_id, reviewed_head=first.diff.head, actor=CURATOR, reason="Fits."
    )
    changed = (
        CORE_TURTLE.replace(
            "owl:someValuesFrom ex:Monastery", "owl:allValuesFrom ex:Monastery"
        ).replace('ex:Person a owl:Class ; rdfs:label "Person"@en .\n', "")
        + 'ex:Hermit a owl:Class ; rdfs:label "Hermit"@en ; rdfs:subClassOf ex:Monk .\n'
    )

    after = await content_module.project_change_sets.propose_change_set(
        project_id=first.project_id,
        title="Change the fictional core",
        edits=[
            ReplaceItem(_item(first, "Fictional core").item_id, _module("Fictional core", changed))
        ],
        actor=PROPOSER,
        admit_pins=admit_any_pins,
    )

    after_core = _item(after, "Fictional core").content
    assert isinstance(after_core, ListedTripleDiff)
    by_label = {
        change.labels[0].text if change.labels else change.iri: change.kinds
        for change in after_core.term_changes
    }
    assert by_label["Hermit"] == (TermChangeKind.ADDED,)
    assert by_label["Person"] == (TermChangeKind.REMOVED,)
    assert TermChangeKind.SIGNATURE_CHANGED in by_label["Monk"]
    assert "Monastery" not in by_label, "it is only pointed to by the changed restriction"


async def test_merged_change_set_still_shows_what_it_changed(
    content_module: ContentModule,
) -> None:
    view = await _proposed(content_module)

    merged = await content_module.change_sets.merge_change_set(
        view.record.change_set_id, reviewed_head=view.diff.head, actor=CURATOR, reason="Fits."
    )
    after = await content_module.project_change_sets.change_set_view(view.record.change_set_id)

    assert merged.state is ChangeSetState.MERGED
    assert [item.name for item in after.diff.items] == [item.name for item in view.diff.items]
    assert after.check_run == view.check_run
    reference = _item(after, "Fictional core").new
    assert reference is not None
    opened = await content_module.project_content.open_item(reference)
    assert isinstance(opened, RdfItemVersion)
    assert opened.turtle.startswith("# dmw-ontology-module/1\n")
    latest = await content_module.project_content.latest_version(view.project_id)
    listing = await content_module.project_content.list_items(latest, offset=0, limit=10)
    assert listing.total_item_count == 4


async def test_editing_an_item_the_change_set_does_not_have_is_not_found(
    content_module: ContentModule,
) -> None:
    view = await _proposed(content_module)

    with pytest.raises(DmwError) as raised:
        await content_module.project_change_sets.commit_item_edits(
            view.record.change_set_id,
            expected_head=view.diff.head,
            edits=[ReplaceItem(ItemId.generate(), _module("Ghost", CORE_TURTLE))],
            actor=PROPOSER,
            admit_pins=admit_any_pins,
        )

    assert raised.value.code is ErrorCode.RESOURCE_NOT_FOUND
    assert raised.value.details["resource_kind"] == "item"


async def test_invalid_proposal_leaves_no_change_set_behind(
    content_module: ContentModule, content_records: InMemoryContentRecords
) -> None:
    with pytest.raises(DmwError) as raised:
        await content_module.project_change_sets.propose_change_set(
            project_id=ProjectId.generate(),
            title="Broken",
            edits=[CreateItem(_module("Broken", "ex:A ex:p ."))],
            actor=PROPOSER,
            admit_pins=admit_any_pins,
        )

    assert raised.value.code is ErrorCode.RDF_SYNTAX_INVALID
    assert content_records.change_sets.records == {}


async def test_an_item_id_another_project_holds_is_refused(
    content_module: ContentModule, content_records: InMemoryContentRecords
) -> None:
    """D-3: a bare reference finds its project by the item ID alone. Two seeds that shared
    an ID made one project's references resolve in the other (found loading both examples
    into one server, 2026-10-19)."""
    item_id = ItemId.generate()
    first = await content_module.project_change_sets.propose_change_set(
        project_id=ProjectId.generate(),
        title="Add the fictional core",
        edits=[CreateItem(_module("Fictional core", CORE_TURTLE), item_id=item_id)],
        actor=PROPOSER,
        admit_pins=admit_any_pins,
    )

    with pytest.raises(DmwError) as raised:
        await content_module.project_change_sets.propose_change_set(
            project_id=ProjectId.generate(),
            title="The same item ID in another project",
            edits=[CreateItem(_module("Fictional core", CORE_TURTLE), item_id=item_id)],
            actor=PROPOSER,
            admit_pins=admit_any_pins,
        )

    assert raised.value.code is ErrorCode.RESOURCE_ALREADY_EXISTS
    assert raised.value.details["item_id"] == str(item_id)
    assert set(content_records.change_sets.records) == {first.record.change_set_id}
