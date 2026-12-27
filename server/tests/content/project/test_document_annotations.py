"""Spec: a document's content annotation sets (F84 D-02). The page lists the sets merged on
`main` first, then those proposed in open change sets, each with its state; a set on another
version of the document counts, one on another document does not. Fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.corpus import AttachedKind, AttachedState, LabelMark, LabelRef
from dmw.content.public.process import ArtifactContent
from dmw.content.public.project import CreateItem
from dmw.content.public.services import AnnotationSetState
from dmw.kernel.ids import ItemId, ProjectId, UserId
from dmw.kernel.refs import SegmentPath, VersionRef
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.public.project import ChangeSetView

AUTHOR: Final = UserId.generate()
DOCUMENT_ID: Final = ItemId.generate()
LABEL_LIST: Final = f"{ItemId.generate()}@{'2' * 40}"


def _annotation_set(document: str, quote: str) -> ArtifactContent:
    return ArtifactContent.model_validate(
        {
            "kind": "artifact",
            "name": f"Annotations of {quote}",
            "media_type": "application/json",
            "schema": "dmw-annotation-set/1",
            "derived_from": [document],
            "content": {
                "document": document,
                "label_list": LABEL_LIST,
                "annotations": [
                    {
                        "segment": f"{document}#entry.1",
                        "start": 0,
                        "end": len(quote),
                        "quote": quote,
                        "label": "person",
                        "note": "",
                    }
                ],
            },
        }
    )


async def _propose(
    content_module: ContentModule, project_id: ProjectId, content: ArtifactContent
) -> ChangeSetView:
    return await content_module.project_change_sets.propose_change_set(
        project_id=project_id,
        title=content.name,
        edits=[CreateItem(content)],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )


@pytest.mark.asyncio
async def test_a_document_lists_its_merged_then_its_proposed_annotation_sets(
    content_module: ContentModule,
) -> None:
    project_id = ProjectId.generate()
    merged = await _propose(
        content_module, project_id, _annotation_set(f"{DOCUMENT_ID}@{'1' * 40}", "Ada")
    )
    await content_module.change_sets.merge_change_set(
        merged.record.change_set_id,
        reviewed_head=merged.diff.head,
        actor=AUTHOR,
        reason="Fictional.",
    )
    proposed = await _propose(
        content_module, project_id, _annotation_set(f"{DOCUMENT_ID}@{'9' * 40}", "Bo")
    )
    await _propose(
        content_module, project_id, _annotation_set(f"{ItemId.generate()}@{'3' * 40}", "Cy")
    )

    found = await content_module.document_annotations.of_document(project_id, DOCUMENT_ID)

    assert [(item.name, item.state, item.change_set_id) for item in found] == [
        ("Annotations of Ada", AnnotationSetState.MERGED, None),
        ("Annotations of Bo", AnnotationSetState.PROPOSED, proposed.record.change_set_id),
    ]
    assert found[1].content == _annotation_set(f"{DOCUMENT_ID}@{'9' * 40}", "Bo").content


@pytest.mark.asyncio
async def test_merged_sets_attach_accepted_annotations_and_proposed_sets_proposed_ones(
    content_module: ContentModule,
) -> None:
    """F88: what the attached-data filters count from project content. A label is named by its
    label list and key and counts only on the document its span is on; a list that can't be
    read leaves its labels without model terms."""
    project_id = ProjectId.generate()
    merged = await _propose(
        content_module, project_id, _annotation_set(f"{DOCUMENT_ID}@{'1' * 40}", "Ada")
    )
    await content_module.change_sets.merge_change_set(
        merged.record.change_set_id,
        reviewed_head=merged.diff.head,
        actor=AUTHOR,
        reason="Fictional.",
    )
    other, unlabelled = ItemId.generate(), ItemId.generate()
    batch = _annotation_set(f"{other}@{'3' * 40}", "Cy")
    assert isinstance(batch.content, dict)
    batch = batch.model_copy(
        update={"content": {**batch.content, "documents": [f"{unlabelled}@{'4' * 40}"]}}
    )
    await _propose(content_module, project_id, batch)

    attached = await content_module.document_attachments.attached(project_id)

    person = LabelRef(VersionRef.parse(LABEL_LIST).item_id, "person")
    assert {(data.document, data.state, data.labels, data.terms) for data in attached} == {
        (DOCUMENT_ID, AttachedState.ACCEPTED, frozenset({person}), frozenset()),
        (other, AttachedState.PROPOSED, frozenset({person}), frozenset()),
        (unlabelled, AttachedState.PROPOSED, frozenset(), frozenset()),
    }
    assert {data.kind for data in attached} == {AttachedKind.ANNOTATION}
    # PC-5: the terms are named at the project's latest model version.
    choices = await content_module.document_attachments.choices(project_id)
    assert choices.terms_named_at == await content_module.project_content.latest_version(project_id)


@pytest.mark.asyncio
async def test_a_project_without_content_has_no_annotation_sets(
    content_module: ContentModule,
) -> None:
    assert (
        await content_module.document_annotations.of_document(ProjectId.generate(), DOCUMENT_ID)
        == []
    )
    choices = await content_module.document_attachments.choices(ProjectId.generate())
    assert choices.terms_named_at is None


@pytest.mark.asyncio
async def test_a_label_lies_in_every_kind_of_segment_on_its_annotations_path(
    content_module: ContentModule,
) -> None:
    """F141 with Simeon's header and subentry labels (CO-12, amended 2 Nov): each label is
    attached with the kinds of segment its annotations lie in, read from their segment paths, a
    segment's parents included, so a search limited to a kind of segment keeps it there; and
    with the text it marks, for a search by a label's value."""
    project_id = ProjectId.generate()
    document = f"{DOCUMENT_ID}@{'1' * 40}"
    content = _annotation_set(document, "Ada")
    assert isinstance(content.content, dict)
    placed = {"start": 0, "end": 3, "quote": "Ada", "note": ""}
    content = content.model_copy(
        update={
            "content": {
                **content.content,
                "annotations": [
                    {**placed, "segment": f"{document}#head", "label": "person"},
                    {**placed, "segment": f"{document}#subentry.2/clause.1", "label": "place"},
                    {**placed, "segment": f"{document}#subentry.1", "label": "place"},
                ],
            }
        }
    )
    await _propose(content_module, project_id, content)

    [attached] = await content_module.document_attachments.attached(project_id)

    labels = VersionRef.parse(LABEL_LIST).item_id
    person, place = LabelRef(labels, "person"), LabelRef(labels, "place")
    assert attached.labels == {person, place}
    assert attached.label_marks == {
        LabelMark(person, SegmentPath.parse("head"), "Ada"),
        LabelMark(place, SegmentPath.parse("subentry.2/clause.1"), "Ada"),
        LabelMark(place, SegmentPath.parse("subentry.1"), "Ada"),
    }
