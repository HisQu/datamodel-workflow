"""A merge is blocked by the shapes violations its change introduces, never by those its base
already holds (reviews.md R-3; Johannes, 29 Oct: "it needs to do a SHACL revision, either or
a revision on the modelling itself"), for the model's shapes and the process graph's; and the
editor's check says the same before anything is saved (B6, FR-MODEL-2). Fictional content."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.bindings import ModuleKind
from dmw.content.public.process import ArtifactContent, PromptContent
from dmw.content.public.project import (
    CheckedGraph,
    CreateItem,
    FewShotExampleContent,
    ItemLocation,
    OntologyModuleContent,
    ProjectItemKind,
    ReplaceItem,
    ShapesContent,
)
from dmw.content.public.reviews import AcknowledgementRequest, ReviewDecisionKind
from dmw.content.public.versioning import ChangeSetState
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId, ProjectId, UserId
from tests.content.process.test_project_libraries import bindings_artifact
from tests.fictional_ontologies import FICTIONAL_NAMESPACE, PREFIXES
from tests.support import admit_any_pins, in_a_team_by_default

if TYPE_CHECKING:
    from collections.abc import Sequence

    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.content.public.project import ChangeSetView, ItemEdit
    from dmw.content.public.reviews import MergeBlocks, ReviewView
    from tests.content.in_memory_records import InMemoryContentRecords

AUTHOR: Final = UserId.generate()
CURATOR: Final = UserId.generate()
DESCRIBED: Final = (
    "@prefix dmwp: <https://w3id.org/hisqu/dmw/process#> .\n"
    "@prefix schema: <https://schema.org/> .\n"
    "@prefix sh: <http://www.w3.org/ns/shacl#> .\n"
    f"@prefix ex: <{FICTIONAL_NAMESPACE}> .\n"
    "ex:Described a sh:NodeShape ; sh:targetSubjectsOf dmwp:contentDigest ;\n"
    "    sh:property [ sh:path schema:description ; sh:minCount 1 ;\n"
    '        sh:message "Every fictional process item version has a description." ] .\n'
)
MONKS_HAVE_NAMES: Final = (
    PREFIXES
    + "ex:MonkShape a sh:NodeShape ; sh:targetClass ex:Monk ;\n"
    + "    sh:property [ sh:path ex:name ; sh:minCount 1 ] .\n"
)


def _prompt(name: str, description: str | None) -> PromptContent:
    return PromptContent(
        kind="prompt", name=name, text=f"Fictional text of {name}.", description=description
    )


def _example(name: str, turtle: str) -> FewShotExampleContent:
    return FewShotExampleContent(
        kind="few_shot_example",
        name=name,
        input_text=f"{name}, from a fictional entry.",
        source=None,
        output_turtle=PREFIXES + turtle,
        notes="",
        tags=(),
    )


async def _merged(
    content: ContentModule, edits: Sequence[ItemEdit]
) -> tuple[ProjectId, dict[str, ItemId]]:
    """A project whose `main` holds `edits`, merged without review: its existing content."""
    project = ProjectId.generate()
    view = await content.project_change_sets.propose_change_set(
        project_id=project,
        title="Fictional base",
        edits=edits,
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )
    await content.change_sets.merge_change_set(
        view.record.change_set_id, reviewed_head=view.diff.head, actor=AUTHOR, reason="Base."
    )
    return project, {item.name: item.item_id for item in view.diff.items}


async def _propose(
    content: ContentModule, project: ProjectId, edits: Sequence[ItemEdit]
) -> tuple[ChangeSetView, ReviewView]:
    view = await content.project_change_sets.propose_change_set(
        project_id=project,
        title="A fictional change",
        edits=edits,
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )
    return view, await content.reviews.review_view(
        view.record.change_set_id,
        caller_covered=frozenset(),
        second_reviewer_required=in_a_team_by_default,
    )


async def _merge(content: ContentModule, view: ChangeSetView, review: ReviewView) -> None:
    check_run, conflict_check = review.change_set.check_run, review.conflict_check
    await content.reviews.merge(
        view.record.change_set_id,
        reviewed_head=view.diff.head,
        covered_items=frozenset(
            ItemLocation(kind=item.kind, item_id=item.item_id) for item in view.diff.items
        ),
        acknowledgement=AcknowledgementRequest(
            check_run_id=check_run.check_run_id if check_run is not None else None,
            conflict_check_id=conflict_check.conflict_check_id
            if conflict_check is not None
            else None,
            note="The old violations are known.",
        ),
        reason="Approved.",
        actor=CURATOR,
        second_reviewer_required=in_a_team_by_default,
    )


def _blocks(review: ReviewView) -> MergeBlocks:
    assert review.merge_blocks is not None
    return review.merge_blocks


async def _process_project(content: ContentModule) -> tuple[ProjectId, dict[str, ItemId]]:
    """One prompt without a description already (a violation it holds), one with one."""
    return await _merged(
        content,
        [
            CreateItem(
                ShapesContent(
                    kind="shapes", name="Descriptions", turtle=DESCRIBED, graph=CheckedGraph.PROCESS
                )
            ),
            CreateItem(_prompt("Undescribed", None)),
            CreateItem(_prompt("Described", "Says what the fictional prompt is for.")),
        ],
    )


@pytest.mark.asyncio
async def test_a_project_with_violations_it_already_holds_still_merges_a_clean_change(
    content_module: ContentModule,
) -> None:
    project, items = await _process_project(content_module)
    # Even rewriting the undescribed prompt keeps its old violation an old one.
    view, review = await _propose(
        content_module,
        project,
        [
            CreateItem(_prompt("Also described", "Another fictional prompt with a purpose.")),
            ReplaceItem(
                item_id=items["Undescribed"],
                content=_prompt("Undescribed", None).model_copy(update={"text": "New text."}),
            ),
        ],
    )

    blocks = _blocks(review)
    assert not blocks.any
    assert [violation.finding.rule for violation in blocks.shape_violations.pre_existing] == [
        "sh:MinCountConstraintComponent"
    ]
    assert review.open_findings.failing_check_ids  # still acknowledged, as before (R-3)
    await _merge(content_module, view, review)
    merged = await content_module.reviews.review_view(
        view.record.change_set_id,
        caller_covered=frozenset(),
        second_reviewer_required=in_a_team_by_default,
    )
    assert merged.change_set.record.state is ChangeSetState.MERGED


@pytest.mark.asyncio
async def test_a_lossy_save_that_drops_a_description_is_blocked_and_goes_back(
    content_module: ContentModule,
) -> None:
    # B6: the editor saved the item without the description it had.
    project, items = await _process_project(content_module)
    view, review = await _propose(
        content_module,
        project,
        [ReplaceItem(item_id=items["Described"], content=_prompt("Described", None))],
    )

    violations = _blocks(review).shape_violations
    assert _blocks(review).any
    assert len(violations.introduced) == 1
    assert violations.introduced[0].finding.message == (
        "Every fictional process item version has a description."
    )
    assert len(violations.pre_existing) == 1
    with pytest.raises(DmwError) as refused:
        await _merge(content_module, view, review)
    assert refused.value.code is ErrorCode.MERGE_BLOCKED_BY_SHAPE_VIOLATIONS
    assert refused.value.details["introduced_count"] == 1

    # The way back is a send-back (F95's loop); the change set keeps showing what blocked it.
    sent_back = await content_module.reviews.decide(
        view.record.change_set_id,
        kind=ReviewDecisionKind.REQUEST_CHANGES,
        reviewed_head=view.diff.head,
        covered_items=frozenset(
            {ItemLocation(kind=ProjectItemKind.PROMPT, item_id=items["Described"])}
        ),
        comment=violations.introduced[0].finding.message,
        actor=CURATOR,
        second_reviewer_required=in_a_team_by_default,
    )
    assert sent_back.change_set.record.state is ChangeSetState.SENT_BACK
    assert _blocks(sent_back).any


@pytest.mark.asyncio
async def test_the_editors_check_reads_the_reviews_shapes_and_rule(
    content_module: ContentModule,
) -> None:
    project, items = await _process_project(content_module)
    check = content_module.process_items.draft_shape_violations
    lossy = _prompt("Described", None).model_dump(mode="json")
    kept = _prompt("Described", "Says what the fictional prompt is for, still.").model_dump(
        mode="json"
    )

    blocked = await check(project, items["Described"], lossy)
    accepted = await check(project, items["Described"], kept)

    assert blocked is not None
    assert [violation.finding.rule for violation in blocked.introduced] == [
        "sh:MinCountConstraintComponent"
    ]
    assert accepted is not None
    assert not accepted.blocks
    assert len(accepted.pre_existing) == 1  # the undescribed prompt on main


@pytest.mark.asyncio
async def test_the_models_shapes_block_only_the_violations_the_change_brings(
    content_module: ContentModule,
) -> None:
    core = PREFIXES + 'ex:Monk a owl:Class ; rdfs:label "Monk"@en .\n'
    project, _ = await _merged(
        content_module,
        [
            CreateItem(OntologyModuleContent(kind="ontology_module", name="Core", turtle=core)),
            CreateItem(
                ShapesContent(kind="shapes", name="Monks have names", turtle=MONKS_HAVE_NAMES)
            ),
            CreateItem(_example("A nameless monk", "ex:gerold a ex:Monk .")),
        ],
    )

    _, named = await _propose(
        content_module,
        project,
        [CreateItem(_example("A named monk", 'ex:ulrich a ex:Monk ; ex:name "Ulrich" .'))],
    )
    _, nameless = await _propose(
        content_module,
        project,
        [CreateItem(_example("Another nameless monk", "ex:anno a ex:Monk ."))],
    )

    assert not _blocks(named).any
    assert len(_blocks(named).shape_violations.pre_existing) == 1
    assert [
        violation.finding.focus for violation in _blocks(nameless).shape_violations.introduced
    ] == [f"<{FICTIONAL_NAMESPACE}anno>"]


@pytest.mark.asyncio
async def test_a_reader_that_never_shows_merge_blocks_costs_no_base_check(
    content_module: ContentModule, content_records: InMemoryContentRecords
) -> None:
    # Seeding's replays read every review; comparing their heads with a base they never
    # show slowed the DMW library's load at every start by about 40 %.
    project, items = await _process_project(content_module)
    view = await content_module.project_change_sets.propose_change_set(
        project_id=project,
        title="A fictional change",
        edits=[ReplaceItem(item_id=items["Described"], content=_prompt("Described", None))],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )
    change_set = view.record.change_set_id

    unread = await content_module.reviews.review_view(
        change_set,
        caller_covered=frozenset(),
        merge_blocks=False,
        second_reviewer_required=in_a_team_by_default,
    )

    assert unread.merge_blocks is None
    assert await content_records.check_runs.latest_for(change_set, view.diff.base) is None
    read = await content_module.reviews.review_view(
        change_set, caller_covered=frozenset(), second_reviewer_required=in_a_team_by_default
    )
    assert _blocks(read).any


@pytest.mark.asyncio
async def test_the_editor_gives_no_shapes_verdict_on_a_change_of_pins(
    content_module: ContentModule,
) -> None:
    # Sol R1 S2, R2 S2: the checks read main's pins, so a draft that changes them would be
    # judged with the libraries it replaces: a new bindings artifact, or the bindings item
    # rewritten to another schema. The editor then says nothing about shapes; the review
    # checks the saved pins.
    bindings: dict[str, JsonValue] = {
        "kind": "artifact",
        "name": "Project bindings",
        "description": "The fictional project's libraries.",
        "media_type": "application/json",
        "schema": "dmw-bindings/1",
        "derived_from": [],
        "content": {"libraries": {}},
    }
    project, items = await _merged(
        content_module,
        [
            CreateItem(
                ShapesContent(
                    kind="shapes", name="Descriptions", turtle=DESCRIBED, graph=CheckedGraph.PROCESS
                )
            ),
            CreateItem(ArtifactContent.model_validate(bindings)),
        ],
    )
    check = content_module.process_items.draft_shape_violations
    other_schema: dict[str, JsonValue] = {**bindings, "schema": "fictional-notes/1", "content": {}}

    assert await check(project, ItemId.generate(), bindings) is None
    assert await check(project, items["Project bindings"], other_schema) is None
    assert await check(project, items["Project bindings"], bindings) is not None


ONE_MODULE: Final = (
    "@prefix dmwp: <https://w3id.org/hisqu/dmw/process#> .\n"
    "@prefix sh: <http://www.w3.org/ns/shacl#> .\n"
    f"@prefix ex: <{FICTIONAL_NAMESPACE}> .\n"
    "ex:OneModule a sh:NodeShape ; sh:targetClass dmwp:Item ;\n"
    "    sh:property [ sh:path dmwp:inModule ; sh:maxCount 1 ;\n"
    '        sh:message "A fictional item is in one module." ] .\n'
)


@pytest.mark.asyncio
async def test_a_library_item_edited_in_a_project_is_checked_as_the_copy_saving_derives(
    content_module: ContentModule,
) -> None:
    # WD-1+3 taste round T-2: a library's item edited in a project is saved as a copy, a new
    # item (ADR-0037). The editor's check judged it under the library item's ID, so the
    # unchanged item seemed to sit in two modules and every library Workflow opened in a
    # project said it could not be merged.
    library, items = await _merged(
        content_module,
        [
            CreateItem(bindings_artifact(ModuleKind.LIBRARY)),
            CreateItem(
                ShapesContent(
                    kind="shapes", name="One module", turtle=ONE_MODULE, graph=CheckedGraph.PROCESS
                )
            ),
            CreateItem(_prompt("Shared", "A fictional library prompt.")),
        ],
    )
    pins = {str(library): str(await content_module.project_content.latest_version(library))}
    project, _ = await _merged(
        content_module, [CreateItem(bindings_artifact(ModuleKind.PROJECT, libraries=pins))]
    )

    found = await content_module.process_items.draft_shape_violations(
        project,
        items["Shared"],
        _prompt("Shared", "Edited in the project.").model_dump(mode="json"),
    )

    assert found is not None
    assert not found.introduced
