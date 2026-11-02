"""Spec: the model terms an annotation's labels stand for in the attached-data filters and their
term chooser (F88, PC-5; D2, built provisionally on 2 Nov 2026, awaiting acceptance). A label is
its list's item and key, whichever version of the list an annotation used; it stands for the
terms its key stands for in the project's latest model version, the version the chooser names
terms by. The RG ontology move kept label keys "so the reviewed annotation sets stay valid"
(P3-CS-2, P3-CS-3). What a set or a recorded result says it used stays as it was: its label list
version. A list the project no longer holds keeps the terms the annotation used. Fictional
content only."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.corpus import AttachedData, AttachedKind, AttachedState, LabelRef
from dmw.content.public.process import ArtifactContent, Label, LabelListContent
from dmw.content.public.project import CreateItem, ProjectItemKind, ReplaceItem
from dmw.kernel.ids import ItemId, ProjectId, UserId
from dmw.kernel.refs import VersionRef
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content import ContentModule

AUTHOR: Final = UserId.generate()
PROJECT: Final = ProjectId.generate()
ANNOTATED: Final = ItemId.generate()
"""The document a content set annotates."""
RECORDED: Final = ItemId.generate()
"""The document a recorded annotation result is on."""
ELSEWHERE: Final = ItemId.generate()
"""The document a result is on whose label list the project does not hold."""
LABEL_LIST: Final = ItemId.generate()
LIBRARY_LIST: Final = VersionRef.parse(f"{ItemId.generate()}@{'5' * 40}")
"""A label list the project does not hold, such as a library's."""
OLD_ROLE: Final = "http://example.invalid/old-core#ActorRole"
NEW_ROLE: Final = "http://example.invalid/fco#ActorRole"
LIBRARY_TERM: Final = "http://example.invalid/library#Person"


@dataclass
class _Recorded:
    """Knowledge data's port (`RecordedResults`): the results this test records."""

    results: list[AttachedData] = field(default_factory=list)

    async def attached_to_documents(self, project_id: ProjectId) -> Sequence[AttachedData]:
        return self.results if project_id == PROJECT else ()


@pytest.fixture
def recorded_results() -> _Recorded:
    return _Recorded()


@pytest.mark.asyncio
async def test_an_annotation_stands_for_what_its_label_key_stands_for_in_the_latest_list(
    content_module: ContentModule, recorded_results: _Recorded
) -> None:
    used = await _annotated_then_relabelled(content_module, recorded_results)

    attached = await content_module.document_attachments.attached(PROJECT)

    assert {(data.document, data.label_list, data.terms) for data in attached} == {
        (ANNOTATED, used, frozenset({NEW_ROLE})),
        (RECORDED, used, frozenset({NEW_ROLE})),
        (ELSEWHERE, LIBRARY_LIST, frozenset({LIBRARY_TERM})),
    }
    assert await _label_list_now(content_module) != used, "the list has a newer version"
    (listed,) = await content_module.document_annotations.of_document(PROJECT, ANNOTATED)
    assert listed.content == _annotation_set(used).content, "the set as it was recorded"


@pytest.mark.asyncio
async def test_the_choices_name_the_labels_of_every_list_and_the_terms_they_stand_for_now(
    content_module: ContentModule, recorded_results: _Recorded
) -> None:
    """Labels of two label lists, which the filter's choices order by their text."""
    await _annotated_then_relabelled(content_module, recorded_results)

    choices = await content_module.document_attachments.choices(PROJECT)

    assert choices.labels == {
        LabelRef(LABEL_LIST, "actor_role"): 2,
        LabelRef(LIBRARY_LIST.item_id, "person"): 1,
    }
    assert list(choices.labels) == sorted(choices.labels, key=str)
    assert choices.terms == {LIBRARY_TERM: 1, NEW_ROLE: 2}


async def _annotated_then_relabelled(
    content_module: ContentModule, recorded: _Recorded
) -> VersionRef:
    """A content set and a recorded result annotate with the label list's first version, whose
    `actor_role` stands for the old term; then the list's key stands for the new one. A third
    result used a list the project does not hold. The version they used."""
    await _merge(content_module, CreateItem(_labels(OLD_ROLE), item_id=LABEL_LIST))
    used = await _label_list_now(content_module)
    await _merge(content_module, CreateItem(_annotation_set(used)))
    await _merge(content_module, ReplaceItem(LABEL_LIST, _labels(NEW_ROLE)))
    recorded.results = [
        AttachedData(
            document=RECORDED,
            kind=AttachedKind.ANNOTATION,
            state=AttachedState.ACCEPTED,
            label_list=used,
            labels=frozenset({LabelRef(LABEL_LIST, "actor_role")}),
            terms=frozenset({OLD_ROLE}),
        ),
        AttachedData(
            document=ELSEWHERE,
            kind=AttachedKind.ANNOTATION,
            state=AttachedState.ACCEPTED,
            label_list=LIBRARY_LIST,
            labels=frozenset({LabelRef(LIBRARY_LIST.item_id, "person")}),
            terms=frozenset({LIBRARY_TERM}),
        ),
    ]
    return used


def _labels(term: str) -> LabelListContent:
    return LabelListContent(
        kind="label_list",
        name="Fictional roles",
        description="Roles of the fictional register's persons.",
        labels=(
            Label(
                key="actor_role",
                name="Actor role",
                description="A role a person acts in.",
                guidelines="Mark the role's word.",
                examples=(),
                ontology_terms=(term,),
            ),
        ),
    )


def _annotation_set(label_list: VersionRef) -> ArtifactContent:
    document = f"{ANNOTATED}@{'1' * 40}"
    return ArtifactContent.model_validate(
        {
            "kind": "artifact",
            "name": "Annotations of the petitioner",
            "media_type": "application/json",
            "schema": "dmw-annotation-set/1",
            "derived_from": [document],
            "content": {
                "document": document,
                "label_list": str(label_list),
                "annotations": [
                    {
                        "segment": f"{document}#entry.1",
                        "start": 0,
                        "end": 8,
                        "quote": "procurat",
                        "label": "actor_role",
                        "note": "",
                    }
                ],
            },
        }
    )


async def _merge(content_module: ContentModule, edit: CreateItem | ReplaceItem) -> None:
    proposed = await content_module.project_change_sets.propose_change_set(
        project_id=PROJECT,
        title="A fictional change",
        edits=[edit],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )
    await content_module.change_sets.merge_change_set(
        proposed.record.change_set_id,
        reviewed_head=proposed.diff.head,
        actor=AUTHOR,
        reason="Fictional.",
    )


async def _label_list_now(content_module: ContentModule) -> VersionRef:
    latest = await content_module.project_content.latest_version(PROJECT)
    (found,) = [
        reference
        async for reference in content_module.project_content.iter_item_references(
            latest, ProjectItemKind.LABEL_LIST
        )
    ]
    return found
