"""One current Workflow per name (workflow-names design WN-1 to WN-3; Johannes, 4 Nov 06:51: "it
needs to update workflows versions and have them be versioned items that can be derived from
the older one"). The expansion is pure: given the commit's edits and the Workflows the tree and
its pinned libraries hold, the edits the commit really writes."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.artifacts import ArtifactContent
from dmw.content.process.bindings import BINDINGS_SCHEMA, ProjectBindings
from dmw.content.process.workflow_offers import ListedWorkflow
from dmw.content.process.workflows import WorkflowContent
from dmw.content.project.edit_operations import CreateItem, RemoveItem, ReplaceItem
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.project.named_versions import TreeWorkflows, named_edits
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ItemId, ProjectId
from dmw.kernel.refs import GitObjectId, ThreadEntryRef, VersionRef

if TYPE_CHECKING:
    from collections.abc import Sequence

STEP: Final = VersionRef(ItemId.generate(), GitObjectId.parse("a" * 40))
LIBRARY: Final = ProjectId.generate()


def _workflow(
    name: str, *, steps: Sequence[str] = (str(STEP),), derived_from: object = None
) -> WorkflowContent:
    return WorkflowContent.model_validate(
        {
            "kind": "workflow",
            "name": name,
            "description": "A fictional Workflow.",
            "structure": {"kind": "sequence"},
            "exports": {},
            "steps": [
                {
                    "key": "first",
                    "step": steps[0],
                    "role": "main",
                    "start": "automatic",
                    "input_bindings": {},
                },
                *(
                    {"key": f"nested{index}", "workflow": nested, "role": "main"}
                    for index, nested in enumerate(steps[1:])
                ),
            ],
            "derived_from": derived_from,
        }
    )


def _held(name: str, library: ProjectId | None = None) -> ListedWorkflow:
    return ListedWorkflow(
        reference=VersionRef(ItemId.generate(), GitObjectId.parse("b" * 40)),
        name=name,
        library=library,
    )


def _tree(
    own: Sequence[ListedWorkflow] = (), libraries: Sequence[ListedWorkflow] = ()
) -> TreeWorkflows:
    return TreeWorkflows(own=lambda: own, libraries=lambda: libraries)


def _problems(error: pytest.ExceptionInfo[DmwError]) -> list[tuple[str, str]]:
    assert error.value.code is ErrorCode.DEFINITION_INVALID
    problems = error.value.details["problems"]
    assert isinstance(problems, list)
    found: list[tuple[str, str]] = []
    for problem in problems:
        assert isinstance(problem, dict)
        found.append((str(problem["path"]), str(problem["message"])))
    return found


def test_a_new_workflow_under_a_held_name_is_that_workflows_next_version() -> None:
    """Spec: WN-3a. A `CreateItem` of a Workflow whose name a current Workflow of the tree
    holds becomes `ReplaceItem(that item, content, based_on=its version at the commit)`; a
    client-chosen ID nothing pins is dropped. Names compare without case or runs of spaces.
    Steps are not versioned by name (the orchestrator's choice 4): their edits pass as they
    are."""
    held = _held("Annotate a document")
    content = _workflow("annotate a   Document")
    step_removal = RemoveItem(ProjectItemKind.STEP, ItemId.generate())

    edits = named_edits([step_removal, CreateItem(content, ItemId.generate())], _tree(own=[held]))

    assert edits == (
        step_removal,
        ReplaceItem(held.reference.item_id, content, based_on=held.reference.version),
    )


def test_the_next_version_does_not_name_the_item_it_continues_as_its_source() -> None:
    """Spec: the orchestrator's choice 1 (4 Nov): the item's version line is the link, so the
    next version's `derived_from` names no version of itself; it keeps naming where its
    content came from, such as a Thread entry."""
    held = _held("Annotate a document")
    entry = ThreadEntryRef.parse(f"{ItemId.generate()}#4")
    content = _workflow("Annotate a document", derived_from=[str(held.reference), str(entry)])

    (edit,) = named_edits([CreateItem(content)], _tree(own=[held]))

    assert isinstance(edit, ReplaceItem)
    assert isinstance(edit.content, WorkflowContent)
    assert edit.content.derivation_sources == (str(entry),)


def test_a_new_workflow_under_a_pinned_librarys_name_is_the_projects_own_version_of_it() -> None:
    """Spec: WN-3c. A project can't write the library: the creation stays one, of the
    project's own version, with the library version added to its `derived_from` where it
    derives from nothing else; one Save as Workflow made keeps the Thread entry it was saved
    at as its only source. Both are recorded as changing that library version, which their
    review compares them with (ADR-0037 D7)."""
    reviewing, modelling = _held("Review annotations", LIBRARY), _held("Model the domain", LIBRARY)
    item_id = ItemId.generate()
    saved = _workflow("Model the domain", derived_from=f"{ItemId.generate()}#7")

    edits = named_edits(
        [CreateItem(_workflow("Review annotations"), item_id), CreateItem(saved)],
        _tree(libraries=[reviewing, modelling]),
    )

    assert edits == (
        CreateItem(
            _workflow("Review annotations", derived_from=[str(reviewing.reference)]),
            item_id,
            library_source=reviewing.reference,
        ),
        CreateItem(saved, library_source=modelling.reference),
    )


def test_a_derivations_copy_keeps_the_library_version_it_derives() -> None:
    """Spec: ADR-0037 D7 and the Sol review of 25 Nov (r2): a copy of an older library version,
    under the name the library's current version holds, stays the change of the version it was
    derived from, never of the current one."""
    current = _held("Review annotations", LIBRARY)
    older = VersionRef(current.reference.item_id, GitObjectId("e" * 40))
    copy = CreateItem(
        _workflow("Review annotations", derived_from=[str(older)]),
        ItemId.generate(),
        library_source=older,
    )

    assert named_edits([copy], _tree(libraries=[current])) == (copy,)


def test_a_workflow_the_commit_removes_no_longer_holds_its_name() -> None:
    """Spec: WN-1, at most one *current* Workflow holds a name: one this commit removes is not
    current once it applies, so a new one under its name stays new, while one under a name
    the tree keeps continues its holder."""
    removed, kept = _held("Annotate a document"), _held("Review annotations")
    removal = RemoveItem(ProjectItemKind.WORKFLOW, removed.reference.item_id)
    creation = CreateItem(_workflow("Annotate a document"))
    reviewing = _workflow("Review annotations")

    edits = named_edits([removal, creation, CreateItem(reviewing)], _tree(own=[removed, kept]))

    assert edits == (
        removal,
        creation,
        ReplaceItem(kept.reference.item_id, reviewing, based_on=kept.reference.version),
    )


def test_a_held_name_whose_new_workflow_another_edit_pins_is_refused_naming_the_holder() -> None:
    """Spec: WN-3b. A new parent Workflow nests the new one by its client-chosen ID, so the ID
    can't be dropped: the commit fails with a problem naming the existing Workflow."""
    held = _held("Annotate a document")
    child_id = ItemId.generate()
    child = _workflow("Annotate a document")
    child_version = VersionRef(child_id, GitObjectId.parse("c" * 40))
    parent = _workflow("Annotate and review", steps=[str(STEP), str(child_version)])

    with pytest.raises(DmwError) as error:
        named_edits([CreateItem(child, child_id), CreateItem(parent)], _tree(own=[held]))

    assert _problems(error) == [
        (
            "edits.0.content.name",
            "A Workflow named “Annotate a document” exists: edit it, or choose another name.",
        )
    ]


def test_a_creation_under_a_workflows_own_id_is_left_to_the_planners_id_refusal() -> None:
    """Spec: a created item needs a new item ID, which `plan_item_edits` refuses with
    INVALID_VALUE before any write (Sol R3-1: a derivation never overwrites an unrelated item).
    A creation that names a held Workflow's own ID is that ID's problem, not a name's: it is
    neither turned into a next version nor refused as a name."""
    held = _held("Other process")
    reused = CreateItem(_workflow("Other process"), held.reference.item_id)
    parent = CreateItem(_workflow("Annotate and review", steps=[str(STEP), str(held.reference)]))

    assert named_edits([reused], _tree(own=[held])) == (reused,)
    assert named_edits([reused, parent], _tree(own=[held])) == (reused, parent)


def _bindings(bindings: ProjectBindings) -> ArtifactContent:
    return ArtifactContent.model_validate(
        {
            "kind": "artifact",
            "name": "Bindings",
            "media_type": "application/json",
            "schema": BINDINGS_SCHEMA,
            "derived_from": [],
            "content": bindings.model_dump(mode="json"),
        }
    )


def test_bindings_that_run_a_new_workflow_under_a_held_name_run_the_holder() -> None:
    """Spec: WN-3a with Sol r1 S1: a derivation switches the bindings to its copy (ADR-0037
    D2); once the copy is the holder's next version, the bindings run the holder, the item the
    commit really writes, and nothing is refused. A role binding the new ID is a pin the ID
    can't be dropped from (WN-3b), read from what the edits say, not a text's shape (C1-01)."""
    held, bindings_id = _held("Annotate a document"), ItemId.generate()
    new_id = ItemId.generate()
    content = _workflow("Annotate a document")
    running = ProjectBindings(workflows=(str(new_id),))

    edits = named_edits(
        [CreateItem(content, new_id), ReplaceItem(bindings_id, _bindings(running))],
        _tree(own=[held]),
    )

    holder = held.reference.item_id
    assert edits == (
        ReplaceItem(holder, content, based_on=held.reference.version),
        ReplaceItem(bindings_id, _bindings(ProjectBindings(workflows=(str(holder),)))),
    )
    with pytest.raises(DmwError) as error:
        named_edits(
            [
                CreateItem(content, new_id),
                ReplaceItem(bindings_id, _bindings(ProjectBindings(roles={"flow": str(new_id)}))),
            ],
            _tree(own=[held]),
        )
    assert [path for path, _ in _problems(error)] == ["edits.0.content.name"]


def test_a_rename_onto_another_current_workflows_name_is_refused_naming_it() -> None:
    """Spec: WN-3d and the orchestrator's choice 2: two histories can't become one. The next
    version of a Workflow under its own name, in another spelling of it, is no rename."""
    renamed, other = _held("Annotate a document"), _held("Review annotations")
    respelled = ReplaceItem(renamed.reference.item_id, _workflow("ANNOTATE a document"))
    assert named_edits([respelled], _tree(own=[renamed, other])) == (respelled,)

    with pytest.raises(DmwError) as error:
        named_edits(
            [ReplaceItem(renamed.reference.item_id, _workflow("review  annotations"))],
            _tree(own=[renamed, other]),
        )

    assert _problems(error) == [
        (
            "edits.0.content.name",
            "A Workflow named “Review annotations” exists: choose another name.",
        )
    ]


def test_two_new_workflows_with_one_name_are_refused_naming_both() -> None:
    """Spec: WN-3e and the orchestrator's choice 3."""
    with pytest.raises(DmwError) as error:
        named_edits(
            [
                CreateItem(_workflow("Annotate a document")),
                CreateItem(_workflow("annotate a document")),
            ],
            _tree(),
        )

    message = "More than one new Workflow is named “Annotate a document”: give each its own name."
    assert _problems(error) == [
        ("edits.0.content.name", message),
        ("edits.1.content.name", message),
    ]


def test_problems_name_the_edit_a_derivation_expanded_from() -> None:
    """Spec: `derived_edits` puts the Workflows a derivation moves after the caller's edits;
    a problem with one is at the derivation's own edit (`origins`)."""
    with pytest.raises(DmwError) as error:
        named_edits(
            [CreateItem(_workflow("A")), CreateItem(_workflow("B")), CreateItem(_workflow("a"))],
            _tree(),
            origins=(0, 1, 1),
        )

    assert [path for path, _ in _problems(error)] == [
        "edits.0.content.name",
        "edits.1.content.name",
    ]
