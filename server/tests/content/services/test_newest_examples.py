"""R7 (workflow-design-proposal.md 0.8): among several accepted versions of one source, only
the newest compatible one is an example. The eligibility owner decides it for few-shot
examples and annotation sets alike: "one source" is the document (and segment) an example
was made from, "newest" its last change in the label history, as for the cut-off. An example
without a source is its own. Fictional data only."""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from typing import TYPE_CHECKING, Final, cast

import pytest

from dmw.content.domain.project_items import FewShotExampleVersion, ProjectItemEntry
from dmw.content.process.artifacts import (
    ANNOTATION_SET_SCHEMA,
    AnnotationSetFit,
    ArtifactContent,
    ArtifactMediaType,
)
from dmw.content.project.item_contents import FewShotExampleContent
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.services.project.example_eligibility import ExampleEligibility
from dmw.content.versions.item_changes import proposal_of
from dmw.content.versions.label_history import HistoryStep, ItemStep, LabelIndex
from dmw.content.versions.reasons import ChangeReason
from dmw.kernel.ids import CollectionId, ItemId
from dmw.kernel.refs import CollectionVersionRef, GitObjectId, VersionRef

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from pydantic import JsonValue

    from dmw.content.services.context import ContentContext
    from dmw.content.services.process.process_items import ProcessItemService
    from dmw.content.services.project.ontology import OntologyService
    from dmw.content.services.project.project_content import ProjectContentService
    from dmw.content.services.versions.version_labels import VersionLabelService

FIRST, SECOND, THIRD = (GitObjectId(digit * 40) for digit in "123")
CONTENT_VERSION: Final = CollectionVersionRef(collection_id=CollectionId.generate(), commit=THIRD)
DOCUMENT: Final = VersionRef(item_id=ItemId.generate(), version=GitObjectId("b" * 40))
NEWER_DOCUMENT: Final = VersionRef(item_id=DOCUMENT.item_id, version=GitObjectId("c" * 40))
LABELS: Final = VersionRef(item_id=ItemId.generate(), version=GitObjectId("d" * 40))


def _ref() -> VersionRef:
    return VersionRef(item_id=ItemId.generate(), version=GitObjectId("e" * 40))


OLDER_EXAMPLE, NEWER_EXAMPLE, SOURCELESS = _ref(), _ref(), _ref()
OLDER_SET, NEWER_SET = _ref(), _ref()


def _example(name: str, source: VersionRef | None, tag: str = "people") -> FewShotExampleContent:
    return FewShotExampleContent(
        kind="few_shot_example",
        name=name,
        input_text=f"{name}: a fictional petition from Sonstwo.",
        source=None if source is None else f"{source}#head",
        output_turtle="<urn:fictional:petition> a <urn:fictional:Petition> .",
        notes="",
        tags=(tag,),
    )


EXAMPLES: Final = {
    OLDER_EXAMPLE: _example("Older", DOCUMENT),
    NEWER_EXAMPLE: _example("Newer", NEWER_DOCUMENT),
    SOURCELESS: _example("Sourceless", None),
}
RETAGGED: Final = {
    OLDER_EXAMPLE: _example("Older", DOCUMENT, tag="people"),
    NEWER_EXAMPLE: _example("Newer", NEWER_DOCUMENT, tag="places"),
}
"""The newer version of the source no longer carries the older one's tag."""


def _set(document: VersionRef) -> ArtifactContent:
    content: JsonValue = {"document": str(document), "label_list": str(LABELS), "annotations": []}
    return ArtifactContent(
        kind="artifact",
        name="Annotations of 10300115",
        media_type=ArtifactMediaType.JSON,
        schema=ANNOTATION_SET_SCHEMA,
        derived_from=(str(document), str(LABELS)),
        content=content,
    )


SETS: Final = {OLDER_SET: _set(DOCUMENT), NEWER_SET: _set(NEWER_DOCUMENT)}


def _history() -> LabelIndex:
    """The older example and set were last changed at FIRST, the newer ones at SECOND."""
    changed = proposal_of(frozenset({ChangeReason.CONTENT_CHANGED}))
    index = LabelIndex()
    for commit, items in (
        (
            FIRST,
            (
                (ProjectItemKind.FEW_SHOT_EXAMPLE, OLDER_EXAMPLE),
                (ProjectItemKind.ARTIFACT, OLDER_SET),
            ),
        ),
        (
            SECOND,
            (
                (ProjectItemKind.FEW_SHOT_EXAMPLE, NEWER_EXAMPLE),
                (ProjectItemKind.ARTIFACT, NEWER_SET),
            ),
        ),
        (THIRD, ((ProjectItemKind.FEW_SHOT_EXAMPLE, SOURCELESS),)),
    ):
        index.apply(
            HistoryStep(
                commit=commit,
                committed_at=datetime(2026, 11, 2, tzinfo=UTC),
                change_line="A fictional change",
                items=tuple(
                    ItemStep(kind, reference.item_id, reference.version, changed)
                    for kind, reference in items
                ),
                whole=changed,
                confirmation=None,
            )
        )
    return index


def _owner(
    monkeypatch: pytest.MonkeyPatch,
    examples: dict[VersionRef, FewShotExampleContent] = EXAMPLES,
) -> ExampleEligibility:
    async def compatible(*_: object) -> bool:
        return True  # the other rules let every one count; only R7's is tested here

    monkeypatch.setattr(ExampleEligibility, "eligible", compatible)

    async def label_list_fits(*_: object) -> AnnotationSetFit:
        return AnnotationSetFit.FITS

    monkeypatch.setattr(ExampleEligibility, "label_list_fit", label_list_fits)

    async def iter_items(version: CollectionVersionRef) -> AsyncIterator[ProjectItemEntry]:
        assert version == CONTENT_VERSION
        for reference in examples:
            yield ProjectItemEntry(
                ProjectItemKind.FEW_SHOT_EXAMPLE, reference.item_id, "Example", reference
            )

    async def open_item(reference: VersionRef) -> FewShotExampleVersion:
        return FewShotExampleVersion(reference=reference, content=examples[reference])

    async def iter_item_references(
        version: CollectionVersionRef, kind: ProjectItemKind
    ) -> AsyncIterator[VersionRef]:
        assert (version, kind) == (CONTENT_VERSION, ProjectItemKind.ARTIFACT)
        for reference in SETS:
            yield reference

    async def open_artifact(reference: VersionRef) -> ArtifactContent:
        return SETS[reference]

    async def is_reviewed(reference: VersionRef, kind: ProjectItemKind) -> bool:
        return reference in SETS and kind is ProjectItemKind.ARTIFACT  # both sets are merged

    async def index(collection_id: CollectionId) -> LabelIndex:
        assert collection_id == CONTENT_VERSION.collection_id
        return _history()

    return ExampleEligibility(
        cast("ContentContext", None),
        cast("OntologyService", None),
        cast("VersionLabelService", SimpleNamespace(index=index)),
        project_content=cast(
            "ProjectContentService",
            SimpleNamespace(
                iter_items=iter_items,
                open_item=open_item,
                iter_item_references=iter_item_references,
            ),
        ),
        process_items=cast(
            "ProcessItemService",
            SimpleNamespace(open_artifact=open_artifact, is_reviewed=is_reviewed),
        ),
    )


@pytest.mark.asyncio
async def test_only_the_newest_example_of_a_source_counts(monkeypatch: pytest.MonkeyPatch) -> None:
    examples = await _owner(monkeypatch).eligible_examples(CONTENT_VERSION, frozenset({"people"}))

    assert examples == [NEWER_EXAMPLE, SOURCELESS]


@pytest.mark.asyncio
async def test_tags_narrow_the_newest_versions_and_never_bring_back_an_older_one(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Spec: vector-search.md: tags narrow the eligible set, they do not rank it; Sol r1 S1
    of R7: the older version's tag must not make it count again."""
    owner = _owner(monkeypatch, RETAGGED)

    assert await owner.eligible_examples(CONTENT_VERSION, frozenset({"people"})) == []
    assert await owner.eligible_examples(CONTENT_VERSION, frozenset({"places"})) == [NEWER_EXAMPLE]


@pytest.mark.asyncio
async def test_only_the_newest_annotation_set_of_a_source_counts(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    owner = _owner(monkeypatch)

    pool = [reference async for reference in owner.accepted_annotation_sets(CONTENT_VERSION)]

    assert pool == [NEWER_SET]


@pytest.mark.asyncio
async def test_a_run_may_pick_only_the_newest_set_of_a_source_and_sees_why_not_the_older(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """#230 (Sol r1 finding 4): the picker reads the pool's own rule. Of two sets that fit,
    made from one source, only the newest fits; the older is listed as superseded, so no two
    pickable choices show the same entry."""
    owner = _owner(monkeypatch)

    choices = await owner.annotation_set_choices(CONTENT_VERSION, frozenset())

    assert [(choice.reference, choice.fit) for choice in choices] == [
        (NEWER_SET, AnnotationSetFit.FITS),
        (OLDER_SET, AnnotationSetFit.SUPERSEDED),
    ]
