"""One current Workflow per name (workflow-names design WN-1 to WN-3; Johannes, 4 Nov 06:51:
"it needs to update workflows versions and have them be versioned items that can be derived
from the older one, we need to keep it clean and simple"). Pure but for the reads it is given.

Within one content tree, at most one current Workflow holds a name, compared as
`workflow_name_key` compares names. `plan_project_edits` runs this second expansion after
`derived_edits`, before any rule sees the edits, so every later rule checks what is really
written. No caller decides it:

- A new Workflow under a name a current Workflow of the tree holds becomes that Workflow's
  next version, on the version it has at the commit (WN-3a), where its save says so
  (`SaveIntent.CONTINUE`); one saved as new, such as a library Workflow's copy, is refused
  with `workflow_name_held` (the orchestrator's decision of 25 Nov on E3). The ID a caller
  chose for it is dropped. Its `derived_from` stops naming versions of the item it continues:
  the item's version line is that link (the orchestrator's choice 1 of 4 Nov), and it keeps
  saying where the content came from.
- A new Workflow under a name only a pinned library's Workflow holds stays a creation: the
  project's own version of it (WN-3c), recording that library version where it derives from
  nothing else. Lists then offer it in the library's place (`workflow_offers.py`).
- Refused, each with a problem naming the other Workflow: a new Workflow whose ID another edit
  of the commit pins, which can't be dropped (WN-3b); a rename onto another current
  Workflow's name, since two histories can't become one (WN-3d); and two new Workflows with
  one name (WN-3e).

A Workflow the commit removes no longer holds its name, and one it renames holds the new
name. Steps keep their names as they are (the orchestrator's choice 4).

Where trees combine, a merge, `names_merged_since` says which Workflows a change set writes
under a name another Workflow took on the target since their common base: two change sets
open at once that each add one (Sol r1 S2; the orchestrator's option 2 of 4 Nov 08:53). Its
admission refuses that merge, as a unique index refuses a second row.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from functools import cache
from typing import TYPE_CHECKING

from dmw.content.process.artifacts import ArtifactContent
from dmw.content.process.bindings import project_bindings_of
from dmw.content.process.definition_context import DefinitionProblem
from dmw.content.process.definition_files import PROCESS_CONTENT_TYPES
from dmw.content.process.definition_references import (
    ReferencePurpose,
    floating_items,
    possible_pins,
)
from dmw.content.process.definition_rules import invalid_definitions
from dmw.content.process.workflow_offers import offered_by_name, workflow_name_key
from dmw.content.process.workflows import WorkflowContent
from dmw.content.project.edit_operations import CreateItem, RemoveItem, ReplaceItem, SaveIntent
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sequence

    from pydantic import JsonValue

    from dmw.content.process.workflow_offers import ListedWorkflow
    from dmw.content.project.edit_operations import ItemEdit
    from dmw.content.project.item_contents import AnyItemContent


@dataclass(frozen=True, slots=True)
class TreeWorkflows:
    """The current Workflows a commit is written over, read only when it writes a Workflow."""

    own: Callable[[], Sequence[ListedWorkflow]]
    """The tree's own, at the commit."""
    libraries: Callable[[], Sequence[ListedWorkflow]]
    """Its pinned libraries', nearest library first, as a run resolves pins (PG-5)."""


def named_edits(
    edits: Sequence[ItemEdit], tree: TreeWorkflows, *, origins: Sequence[int] | None = None
) -> tuple[ItemEdit, ...]:
    """`edits` with each new Workflow under a held name made the holder's next version;
    raises `DEFINITION_INVALID` with every problem, or, for one saved as new under a name the
    tree's own Workflow holds, with rule `workflow_name_held`. `origins`: the caller's edit
    each edit came from, which a problem names (`derived_edits` puts the Workflows a derivation
    moves after the caller's edits); by default, each its own."""
    if not any(_writes_workflow(edit) for edit in edits):
        return tuple(edits)
    paths = [f"edits.{origin}.content.name" for origin in (origins or range(len(edits)))]
    held = {workflow.reference.item_id: workflow for workflow in tree.own()}
    after = _held_after(held, edits)
    problems = [*_renames_onto_held(edits, held, after, paths), *_shared_new_names(edits, paths)]
    if problems:
        raise invalid_definitions(problems)
    own = offered_by_name(after.values())
    libraries = cache(lambda: offered_by_name(tree.libraries()))
    pinned = cache(lambda: _pinned_ids(edits))
    continued: dict[ItemId, ItemId] = {}
    """The dropped ID of each new Workflow that continues a holder, to the holder's."""

    def named(index: int, edit: ItemEdit) -> ItemEdit | DefinitionProblem:
        if not isinstance(edit, CreateItem) or not isinstance(edit.content, WorkflowContent):
            return edit
        if edit.item_id is not None and edit.item_id in held:
            return edit  # An ID the tree holds: `plan_item_edits` refuses it as one.
        content = edit.content
        key = workflow_name_key(content.name)
        holder = own.get(key)
        if holder is None:
            library = libraries().get(key)
            if library is None or edit.library_source is not None:
                return edit  # A derivation's copy keeps the exact version it derives.
            # The project's own version of it, recorded so (`library_edits.py`), recording the
            # library version where it derives from nothing else.
            recorded = content.model_copy(update={"derived_from": (str(library.reference),)})
            return replace(
                edit,
                content=content if content.derivation_sources else recorded,
                library_source=library.reference,
            )
        if edit.item_id is not None and any(
            edit.item_id in ids for other, ids in enumerate(pinned()) if other != index
        ):
            return DefinitionProblem(
                paths[index],
                f"A Workflow named “{holder.name}” exists: edit it, or choose another name.",
            )
        if edit.item_id is not None:
            continued[edit.item_id] = holder.reference.item_id
        return _next_version(holder, content)

    refused = [
        (index, own[key])
        for index, edit in enumerate(edits)
        if isinstance(edit, CreateItem)
        and isinstance(edit.content, WorkflowContent)
        and edit.intent is SaveIntent.NEW
        and (key := workflow_name_key(edit.content.name)) in own
    ]
    if refused:
        raise names_held([(paths[index], holder) for index, holder in refused])
    expanded = [named(index, edit) for index, edit in enumerate(edits)]
    problems = [problem for problem in expanded if isinstance(problem, DefinitionProblem)]
    if problems:
        raise invalid_definitions(problems)
    return tuple(
        _running_the_holders(edit, continued)
        for edit in expanded
        if not isinstance(edit, DefinitionProblem)
    )


@dataclass(frozen=True, slots=True)
class NameMergedSince:
    """A Workflow a change set writes under a name `holder` took on the target since."""

    written: ListedWorkflow
    holder: ListedWorkflow


def names_merged_since(
    *,
    common: Sequence[ListedWorkflow],
    opened: Sequence[ListedWorkflow],
    head: Sequence[ListedWorkflow],
    target: Sequence[ListedWorkflow],
) -> tuple[NameMergedSince, ...]:
    """Each Workflow the change set at `head` adds or renames since `common`, the trees' common
    base, whose name another Workflow of `target` took since `opened`, the commit the change set
    was proposed on: taking in `main` since (`update_from_main`) doesn't make a name taken
    meanwhile its own. A name the tree held when the change set was proposed is none: a replay
    keeps a recorded state's second Workflow under it (WN-3f)."""

    def since(
        workflows: Sequence[ListedWorkflow], before: Sequence[ListedWorkflow]
    ) -> list[ListedWorkflow]:
        held = {workflow.reference.item_id: workflow_name_key(workflow.name) for workflow in before}
        return [
            workflow
            for workflow in workflows
            if held.get(workflow.reference.item_id) != workflow_name_key(workflow.name)
        ]

    taken = since(target, opened)
    return tuple(
        NameMergedSince(written, holder)
        for written in since(head, common)
        for holder in taken
        if holder.reference.item_id != written.reference.item_id
        and workflow_name_key(holder.name) == workflow_name_key(written.name)
    )


def names_held(refused: Sequence[tuple[str, ListedWorkflow]]) -> DmwError:
    """The refusal of new Workflows saved as new under names the tree's own Workflows hold, each
    with the path of its name: `definition_invalid` with rule `workflow_name_held`, each problem
    at the name, and the first holder's name and version, so a form names it in the reader's
    language."""
    _, first = refused[0]
    return DmwError(
        ErrorCode.DEFINITION_INVALID,
        f"This project already has a Workflow named “{first.name}”: give the new one "
        "another name, or edit that Workflow.",
        details={
            "rule": "workflow_name_held",
            "name": first.name,
            "workflow": str(first.reference),
            "problems": [
                {
                    "path": path,
                    "message": f"A Workflow named “{holder.name}” exists: choose another name.",
                }
                for path, holder in refused
            ],
        },
    )


def _writes_workflow(edit: ItemEdit) -> bool:
    match edit:
        case CreateItem(content=WorkflowContent()) | ReplaceItem(content=WorkflowContent()):
            return True
        case _:
            return False


def _held_after(
    held: Mapping[ItemId, ListedWorkflow], edits: Sequence[ItemEdit]
) -> dict[ItemId, ListedWorkflow]:
    """The tree's Workflows once the commit's removals and renames apply."""
    after = dict(held)
    for edit in edits:
        match edit:
            case RemoveItem(kind=ProjectItemKind.WORKFLOW, item_id=item_id):
                after.pop(item_id, None)
            case ReplaceItem(item_id=item_id, content=WorkflowContent(name=name)) if (
                item_id in after
            ):
                after[item_id] = replace(after[item_id], name=name)
            case _:
                pass
    return after


def _renames_onto_held(
    edits: Sequence[ItemEdit],
    held: Mapping[ItemId, ListedWorkflow],
    after: Mapping[ItemId, ListedWorkflow],
    paths: Sequence[str],
) -> list[DefinitionProblem]:
    """A rename of one of the tree's Workflows onto a name another of them holds once the
    commit applies (WN-3d)."""
    problems: list[DefinitionProblem] = []
    for index, edit in enumerate(edits):
        if not isinstance(edit, ReplaceItem) or not isinstance(edit.content, WorkflowContent):
            continue
        before = held.get(edit.item_id)
        key = workflow_name_key(edit.content.name)
        if before is None or workflow_name_key(before.name) == key:
            continue
        others = [
            workflow
            for item_id, workflow in after.items()
            if item_id != edit.item_id and workflow_name_key(workflow.name) == key
        ]
        if others:
            problems.append(
                DefinitionProblem(
                    paths[index],
                    f"A Workflow named “{others[0].name}” exists: choose another name.",
                )
            )
    return problems


def _shared_new_names(edits: Sequence[ItemEdit], paths: Sequence[str]) -> list[DefinitionProblem]:
    """Every new Workflow whose name another new one of the commit has (WN-3e)."""
    named: dict[str, list[tuple[int, str]]] = {}
    for index, edit in enumerate(edits):
        if isinstance(edit, CreateItem) and isinstance(edit.content, WorkflowContent):
            named.setdefault(workflow_name_key(edit.content.name), []).append(
                (index, edit.content.name)
            )
    return [
        DefinitionProblem(
            paths[index],
            f"More than one new Workflow is named “{same[0][1]}”: give each its own name.",
        )
        for same in named.values()
        if len(same) > 1
        for index, _ in same
    ]


def _next_version(holder: ListedWorkflow, content: WorkflowContent) -> ReplaceItem:
    """`content` as the holder's next version, on the version it has at the commit, naming no
    version of the holder as where it came from."""
    item_id = holder.reference.item_id
    sources = content.derivation_sources
    kept = tuple(
        source
        for source in sources
        if "@" not in source or VersionRef.parse(source).item_id != item_id
    )
    if kept != sources:
        content = content.model_copy(update={"derived_from": kept or None})
    return ReplaceItem(item_id, content, based_on=holder.reference.version)


def _running_the_holders(edit: ItemEdit, continued: Mapping[ItemId, ItemId]) -> ItemEdit:
    """`edit` with each Workflow its bindings run (`workflows`) that a new one continues named
    by the holder: the item the commit really writes. A derivation switches the bindings to its
    copy (ADR-0037 D2); once that copy is the holder's next version, the bindings keep running
    the holder (Sol r1 S1)."""
    if not continued or not isinstance(edit, CreateItem | ReplaceItem):
        return edit
    artifact = edit.content
    bindings = project_bindings_of(artifact) if isinstance(artifact, ArtifactContent) else None
    written = artifact.content if isinstance(artifact, ArtifactContent) else None
    if bindings is None or not isinstance(written, dict):
        return edit
    ran: list[JsonValue] = [
        str(continued.get(ItemId.parse(workflow), workflow)) for workflow in bindings.workflows
    ]
    if ran == list(bindings.workflows):
        return edit
    return replace(
        edit, content=artifact.model_copy(update={"content": {**written, "workflows": ran}})
    )


def _pinned_ids(edits: Sequence[ItemEdit]) -> tuple[frozenset[ItemId], ...]:
    """The item IDs each edit pins, which a new Workflow's ID can't be dropped from: a
    definition's exact and floating references, read as its format says (C1-01), and the items a
    bindings artifact binds to roles and starters. The Workflows the bindings run are not among
    them: those name the holder once the new Workflow continues it (`_running_the_holders`)."""
    return tuple(
        _named_ids(edit.content) if isinstance(edit, CreateItem | ReplaceItem) else frozenset()
        for edit in edits
    )


def _named_ids(content: AnyItemContent) -> frozenset[ItemId]:
    if not isinstance(content, PROCESS_CONTENT_TYPES):
        return frozenset()
    exact = (
        VersionRef.parse(reference).item_id
        for _path, reference in possible_pins(content, purpose=ReferencePurpose.EVERY)
    )
    floating = (ItemId.parse(text) for text in floating_items(content))
    bindings = project_bindings_of(content) if isinstance(content, ArtifactContent) else None
    bound = () if bindings is None else (*bindings.roles.values(), *bindings.starters.values())
    return frozenset((*exact, *floating, *(ItemId.parse(text) for text in bound)))
