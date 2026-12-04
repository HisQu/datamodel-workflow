"""Runs `builtin:save_annotations@1` (G2; workflow-design-proposal.md 0.4, Annotation mode step
5, and Modelling mode's save): the reviewed annotation set as its `dmw-annotation-set/1`
artifact (`annotation_set_edit`, the one conversion), staged as a revision of a change set.

The change set is the one given, at the head given, or on a rerun at the head this step's own
save left (`head_left_by_step`); a head anyone else moved is refused. Without one, the change
set this step opened earlier in this Run (`step_change_set_key`), at its head; else a new one.
In a change set, this step's artifact is the annotation set of the same documents: a rerun (a
talk, a send-back) replaces it, or stages nothing when it is unchanged, and never adds a second
one.
The step writes nothing itself: `ToolProposals.revise` commits or proposes what it stages, so
it is run again safely after a stop.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.public.process import ValueKind
from dmw.content.public.project import ProjectItemKind, annotation_set_basis, fitted_name
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ChangeSetId
from dmw.kernel.refs import VersionRef
from dmw.threads.domain.turn_entries import AnnotationSet, ChangeSetResult
from dmw.threads.preparation.step_catalogue.catalogue import (
    SAVED_ANNOTATIONS_INPUT,
    SAVED_CHANGE_SET,
)
from dmw.threads.protocol.tool_turns import ToolValue, tool_value_digest
from dmw.threads.services.tool_turns.annotation_set_edits import annotation_set_edit
from dmw.threads.services.tool_turns.change_set_keys import (
    head_left_by_step,
    step_change_set_key,
)

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.content.public.process import ArtifactContent
    from dmw.content.public.project import ChangeSetView
    from dmw.kernel.ids import ProjectId, ThreadId
    from dmw.threads.domain.tool_turn_entries import ToolTurnRequestedPayload


async def save_annotations_outputs(
    content: ContentModule,
    request: ToolTurnRequestedPayload,
    *,
    project_id: ProjectId,
    thread_id: ThreadId,
) -> dict[str, ToolValue]:
    reviewed = request.run.inputs.get(SAVED_ANNOTATIONS_INPUT)
    if reviewed is None:
        raise DmwError(
            ErrorCode.OUTPUT_INVALID,
            "save_annotations reads an annotation set from its input.",
            details={"input": SAVED_ANNOTATIONS_INPUT},
        )
    annotations = AnnotationSet.stored(reviewed.value)
    built = await annotation_set_edit(
        content,
        annotations,
        content_version=request.versions_used.content_version,
        subject=request.versions_used.subject,
    )
    artifact = built.artifact
    target = await _target(content, request, project_id=project_id, thread_id=thread_id)
    staged: JsonValue
    if target is None:
        staged = {
            "title": fitted_name(f"{built.name}, from step {request.step_key or 'run'}"),
            "edits": [_create(artifact)],
        }
    else:
        change_set_id, head, view = target
        staged = {
            "change_set_id": str(change_set_id),
            "head": head,
            "edits": await _edits(content, view, annotations, artifact),
        }
    return {
        SAVED_CHANGE_SET: ToolValue(
            kind=ValueKind.CHANGE_SET, value=staged, digest=tool_value_digest(staged)
        )
    }


async def _target(
    content: ContentModule,
    request: ToolTurnRequestedPayload,
    *,
    project_id: ProjectId,
    thread_id: ThreadId,
) -> tuple[ChangeSetId, str, ChangeSetView] | None:
    """The change set to stage on, with the head the edits apply to and its view; `None` for
    a new one."""
    change_sets = content.project_change_sets
    given = request.run.inputs.get(SAVED_CHANGE_SET)
    if given is not None:
        value = ChangeSetResult.model_validate(
            {**_object(given.value), "output_kind": "change_set"}
        )
        change_set_id = ChangeSetId.parse(value.change_set_id)
        view = await change_sets.change_set_view(change_set_id)
        head = str(view.diff.head)
        left = (
            None
            if request.step_key is None
            else head_left_by_step(view.record, thread_id, request.step_key, SAVED_CHANGE_SET)
        )
        if head not in {value.head, left}:
            raise DmwError(
                ErrorCode.CONTENT_VERSION_CONFLICT,
                "The change set moved since this step was given it, and not by this step's own "
                "save; run the step that gives it again.",
                details={"change_set_id": value.change_set_id, "given_head": value.head},
            )
        return change_set_id, head, view
    if request.step_key is None:
        return None
    keyed = await change_sets.keyed_change_set(
        project_id, step_change_set_key(thread_id, request.step_key, SAVED_CHANGE_SET)
    )
    if keyed is None or not keyed.proposal_ready:
        return None  # none yet, or its first proposal is still being made: revise resumes it
    if not keyed.open_for_commits:
        raise DmwError(
            ErrorCode.OUTPUT_INVALID,
            "This step's change set was merged or scrapped, so it takes no more edits; start "
            "a new Run to save the annotations.",
            details={"change_set_id": str(keyed.change_set_id)},
        )
    view = await change_sets.change_set_view(keyed.change_set_id)
    return keyed.change_set_id, str(view.diff.head), view


async def _edits(
    content: ContentModule,
    view: ChangeSetView,
    annotations: AnnotationSet,
    artifact: ArtifactContent,
) -> list[JsonValue]:
    """Replace this step's artifact, the annotation set of the same documents, unless it is
    unchanged; create it when the change set holds none."""
    documents = {
        VersionRef.parse(document).item_id
        for document in annotations.documents or (annotations.document,)
    }
    for item in view.diff.items:
        if item.kind is not ProjectItemKind.ARTIFACT or item.new is None:
            continue
        held = await content.process_items.open_artifact(item.new)
        basis = annotation_set_basis(held)
        if basis is None or {each.item_id for each in basis.documents} != documents:
            continue
        if _json(held) == _json(artifact):
            return []
        return [{"operation": "replace", "item_id": str(item.item_id), "content": _json(artifact)}]
    return [_create(artifact)]


def _create(artifact: ArtifactContent) -> JsonValue:
    return {"operation": "create", "content": _json(artifact)}


def _json(artifact: ArtifactContent) -> JsonValue:
    dumped: JsonValue = artifact.model_dump(mode="json", by_alias=True)
    return dumped


def _object(value: JsonValue) -> dict[str, JsonValue]:
    if not isinstance(value, dict):
        raise DmwError(ErrorCode.OUTPUT_INVALID, "A change set input holds no change set.")
    return value
