"""`builtin:save_annotations@1` (G2; workflow-design-proposal.md 0.4, Annotation mode step 5,
and Modelling mode's save): the reviewed annotation set as its `dmw-annotation-set/1` artifact
(the one conversion, `annotation_set_edit`), staged as a revision. With a change set given, on
that change set at the head given, or on a rerun at the head this step's own save left; a head
anyone else moved is refused. Without one, on the change set this step opened earlier in this
Run, or as a new change set. The step writes nothing itself: `ToolProposals.revise`
commits the staged revision. A rerun replaces this step's artifact, the annotation set of the
same documents, or stages nothing when it is unchanged; it never adds a second one.
Fictional data only."""

from __future__ import annotations

from types import SimpleNamespace
from typing import TYPE_CHECKING, Final, cast

import pytest

from dmw.content.public.corpus import CorpusDocument, Segment
from dmw.content.public.process import ANNOTATION_SET_SCHEMA, ArtifactContent, ValueKind
from dmw.content.public.project import FieldDiff, ItemDiff, ProjectItemKind
from dmw.content.public.versioning import FileChangeKind
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ChangeSetId, CollectionId, ItemId, ProjectId, ThreadId, TurnId
from dmw.kernel.refs import CollectionVersionRef, GitObjectId, VersionRef
from dmw.threads.preparation.step_catalogue.catalogue import (
    BUILTIN_TOOLS,
    SAVE_ANNOTATIONS,
    SAVED_ANNOTATIONS_INPUT,
    SAVED_CHANGE_SET,
)
from dmw.threads.protocol.tool_turns import ToolValue, tool_value_digest
from dmw.threads.services.tool_turns.change_set_keys import step_change_set_key
from dmw.threads.services.tool_turns.save_annotations_tool import save_annotations_outputs
from tests.threads.tool_turn_log import built_in_tool_request

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content import ContentModule

TEXT: Final = "Konrad dux. Monten.\nKonrad de ante diem."
CONTENT_VERSION: Final = CollectionVersionRef(
    collection_id=CollectionId.generate(), commit=GitObjectId("c" * 40)
)
DOCUMENT: Final = VersionRef(item_id=ItemId.generate(), version=GitObjectId("b" * 40))
OTHER_DOCUMENT: Final = VersionRef(item_id=ItemId.generate(), version=GitObjectId("e" * 40))
LABELS: Final = VersionRef(item_id=ItemId.generate(), version=GitObjectId("1" * 40))
SUBJECT: Final = f"{DOCUMENT}#head"
PROJECT: Final = ProjectId.generate()
THREAD: Final = ThreadId.generate()
CHANGE_SET: Final = ChangeSetId.generate()
GIVEN_HEAD: Final = "a" * 40
KEYED_HEAD: Final = "d" * 40
SAVED: Final = VersionRef(item_id=ItemId.generate(), version=GitObjectId("2" * 40))
OTHER_SET: Final = VersionRef(item_id=ItemId.generate(), version=GitObjectId("3" * 40))


def _set(quote: str = "Konrad", document: VersionRef = DOCUMENT) -> dict[str, JsonValue]:
    return {
        "document": str(document),
        "label_list": str(LABELS),
        "annotations": [
            {
                "segment": f"{document}#head",
                "start": 0,
                "end": len(quote),
                "quote": quote,
                "label": "person",
                "note": "",
            }
        ],
    }


def _artifact(annotations: dict[str, JsonValue]) -> dict[str, JsonValue]:
    """The artifact `annotation_set_edit` makes of `annotations` in this run."""
    return {
        "kind": "artifact",
        "name": "Annotations of 10300115",
        "description": (
            "Thread annotations anchored to the source document and label list versions."
        ),
        "media_type": "application/json",
        "schema": ANNOTATION_SET_SCHEMA,
        "derived_from": [str(CONTENT_VERSION), str(annotations["document"]), str(LABELS), SUBJECT],
        "content": annotations,
    }


def _content(
    *,
    held: dict[VersionRef, dict[str, JsonValue]] | None = None,
    keyed: SimpleNamespace | None = None,
    head: str = GIVEN_HEAD,
    last_commit: SimpleNamespace | None = None,
) -> tuple[ContentModule, list[str]]:
    """Content whose change set holds `held` artifacts at `head`, its last keyed commit
    `last_commit`; `keyed`, the record of the change set this step opened earlier in this
    Run, if any. Also the client keys looked up."""
    looked_up: list[str] = []
    artifacts = held or {}

    async def open_document(reference: VersionRef) -> SimpleNamespace:
        root = Segment("regest", None, 0, len(TEXT), (Segment("head", None, 0, 11, ()),))
        return SimpleNamespace(
            reference=reference,
            document=CorpusDocument(reference.item_id, "10300115", {}, TEXT, root),
        )

    async def change_set_view(change_set_id: ChangeSetId) -> SimpleNamespace:
        assert change_set_id == CHANGE_SET
        items = tuple(
            ItemDiff(
                kind=ProjectItemKind.ARTIFACT,
                item_id=reference.item_id,
                change=FileChangeKind.ADDED,
                name="Annotations",
                old=None,
                new=reference,
                content=FieldDiff(changed_fields=()),
            )
            for reference in artifacts
        )
        return SimpleNamespace(
            diff=SimpleNamespace(head=GitObjectId(head), items=items),
            record=SimpleNamespace(last_keyed_commit=last_commit),
        )

    async def open_artifact(reference: VersionRef) -> ArtifactContent:
        return ArtifactContent.model_validate(artifacts[reference])

    async def keyed_change_set(project_id: ProjectId, client_key: str) -> SimpleNamespace | None:
        assert project_id == PROJECT
        looked_up.append(client_key)
        return keyed

    content = SimpleNamespace(
        corpora=SimpleNamespace(open_document=open_document),
        project_change_sets=SimpleNamespace(
            change_set_view=change_set_view, keyed_change_set=keyed_change_set
        ),
        process_items=SimpleNamespace(open_artifact=open_artifact),
    )
    return cast("ContentModule", content), looked_up


async def _staged(
    content: ContentModule, annotations: dict[str, JsonValue], *, given: bool
) -> JsonValue:
    inputs: dict[str, ToolValue] = {
        SAVED_ANNOTATIONS_INPUT: ToolValue(
            kind=ValueKind.ANNOTATIONS, value=annotations, digest=tool_value_digest(annotations)
        )
    }
    if given:
        change_set: JsonValue = {
            "change_set_id": str(CHANGE_SET),
            "head": GIVEN_HEAD,
            "collection": "project_content",
        }
        inputs[SAVED_CHANGE_SET] = ToolValue(
            kind=ValueKind.CHANGE_SET, value=change_set, digest=tool_value_digest(change_set)
        )
    request = built_in_tool_request(TurnId.generate(), step_key="save", based_on_entry=4)
    request = request.model_copy(
        update={
            "run": request.run.model_copy(update={"inputs": inputs}),
            "versions_used": request.versions_used.model_copy(
                update={"content_version": str(CONTENT_VERSION), "subject": SUBJECT}
            ),
        }
    )
    outputs = await save_annotations_outputs(content, request, project_id=PROJECT, thread_id=THREAD)
    assert set(outputs) == {SAVED_CHANGE_SET}
    assert outputs[SAVED_CHANGE_SET].kind is ValueKind.CHANGE_SET
    return outputs[SAVED_CHANGE_SET].value


def test_the_catalogue_offers_the_save_step() -> None:
    """Spec: G2: inputs the reviewed annotations and an optional change set; one output,
    the change set holding the set."""
    interface = BUILTIN_TOOLS[SAVE_ANNOTATIONS]

    assert str(SAVE_ANNOTATIONS) == "builtin:save_annotations@1"
    assert interface.inputs[SAVED_ANNOTATIONS_INPUT].accepts == (ValueKind.ANNOTATIONS,)
    assert interface.inputs[SAVED_ANNOTATIONS_INPUT].required
    assert interface.inputs[SAVED_CHANGE_SET].accepts == (ValueKind.CHANGE_SET,)
    assert not interface.inputs[SAVED_CHANGE_SET].required
    assert dict(interface.outputs) == {SAVED_CHANGE_SET: ValueKind.CHANGE_SET}


@pytest.mark.asyncio
async def test_without_a_change_set_the_first_run_stages_a_new_one() -> None:
    content, looked_up = _content()

    staged = await _staged(content, _set(), given=False)

    assert looked_up == [step_change_set_key(THREAD, "save", SAVED_CHANGE_SET)]
    assert staged == {
        "title": "Annotations of 10300115, from step save",
        "edits": [{"operation": "create", "content": _artifact(_set())}],
    }


@pytest.mark.asyncio
async def test_a_given_change_set_gets_the_set_at_the_head_it_was_given() -> None:
    content, _ = _content(held={OTHER_SET: _artifact(_set(document=OTHER_DOCUMENT))})

    staged = await _staged(content, _set(), given=True)

    assert staged == {
        "change_set_id": str(CHANGE_SET),
        "head": GIVEN_HEAD,
        "edits": [{"operation": "create", "content": _artifact(_set())}],
    }


@pytest.mark.asyncio
async def test_a_second_run_replaces_this_steps_set_or_stages_nothing() -> None:
    """Spec: the Workflows lead, 3 Nov: a rerun (talk, send-back) meets the change set that
    already holds this step's annotation set; it replaces it, or makes no edit when it is
    unchanged, never a second artifact. It is still given the change set at the head before
    its first save, and stages on the head that save left (Sol r1 S1)."""
    first_save = _commit(f"tool-step:{THREAD}:save:change_set@{TurnId.generate()}")
    content, _ = _content(held={SAVED: _artifact(_set())}, head=KEYED_HEAD, last_commit=first_save)

    changed = await _staged(content, _set(quote="Konrad dux."), given=True)
    unchanged = await _staged(content, _set(), given=True)

    assert changed == {
        "change_set_id": str(CHANGE_SET),
        "head": KEYED_HEAD,
        "edits": [
            {
                "operation": "replace",
                "item_id": str(SAVED.item_id),
                "content": _artifact(_set(quote="Konrad dux.")),
            }
        ],
    }
    assert unchanged == {"change_set_id": str(CHANGE_SET), "head": KEYED_HEAD, "edits": []}


def _commit(key: str, head: str = KEYED_HEAD) -> SimpleNamespace:
    """A change set's last keyed commit: its key and the head it left."""
    return SimpleNamespace(client_key=key, head=GitObjectId(head))


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "last_commit",
    [
        pytest.param(None, id="unkeyed"),
        pytest.param(
            _commit(f"tool-step:{THREAD}:review:change_set@{TurnId.generate()}"), id="another-step"
        ),
        pytest.param(
            _commit(f"tool-step:{THREAD}:save:change_set@{TurnId.generate()}", GIVEN_HEAD),
            id="written-after-this-step",
        ),
    ],
)
async def test_a_given_change_set_someone_else_moved_is_refused(
    last_commit: SimpleNamespace | None,
) -> None:
    """Spec: G-C1, a moved head is refused: the change set is no longer at the head the
    step was given, nor at one this step's own save left, so its edits would not be the
    ones a review saw."""
    content, _ = _content(head=KEYED_HEAD, last_commit=last_commit)

    with pytest.raises(DmwError) as refused:
        await _staged(content, _set(), given=True)

    assert refused.value.code is ErrorCode.CONTENT_VERSION_CONFLICT


@pytest.mark.asyncio
async def test_a_second_run_without_a_change_set_revises_the_one_this_step_opened() -> None:
    """Spec: the Workflows lead, 3 Nov: the root's rerun commits on the change set the step
    opened earlier in this Run, as one new revision, not a second change set."""
    sent_back = SimpleNamespace(
        change_set_id=CHANGE_SET, open_for_commits=True, proposal_ready=True
    )
    content, _ = _content(held={SAVED: _artifact(_set())}, keyed=sent_back, head=KEYED_HEAD)

    staged = await _staged(content, _set(quote="Konrad dux."), given=False)

    assert staged == {
        "change_set_id": str(CHANGE_SET),
        "head": KEYED_HEAD,
        "edits": [
            {
                "operation": "replace",
                "item_id": str(SAVED.item_id),
                "content": _artifact(_set(quote="Konrad dux.")),
            }
        ],
    }


@pytest.mark.asyncio
async def test_a_rerun_after_this_steps_change_set_closed_is_refused() -> None:
    """Spec: a merged or scrapped change set takes no commits; the step says so instead of
    opening a second change set for the same Run and step."""
    merged = SimpleNamespace(change_set_id=CHANGE_SET, open_for_commits=False, proposal_ready=True)
    content, _ = _content(held={SAVED: _artifact(_set())}, keyed=merged)

    with pytest.raises(DmwError) as refused:
        await _staged(content, _set(quote="Konrad dux."), given=False)

    assert refused.value.code is ErrorCode.OUTPUT_INVALID
