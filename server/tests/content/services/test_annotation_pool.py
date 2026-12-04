"""The annotation pool is the eligibility owner's (vector-search.md V-1, workflow-design-proposal.md
0.4, Select similar examples): the `dmw-annotation-set/1` artifacts merged into `main` at the
content version that count, each with the documents it annotates. A draft never counts, nor an
artifact of another schema, nor a set the label-list rule refuses, so no later step has
anything to filter. Fictional data only."""

from __future__ import annotations

from types import SimpleNamespace
from typing import TYPE_CHECKING, Final, cast

import pytest

from dmw.content.process.artifacts import (
    ANNOTATION_SET_SCHEMA,
    AnnotationSetFit,
    ArtifactContent,
    ArtifactMediaType,
)
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.services.project.example_eligibility import ExampleEligibility
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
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

CONTENT_VERSION: Final = CollectionVersionRef(
    collection_id=CollectionId.generate(), commit=GitObjectId("c" * 40)
)


def _ref(digit: str) -> VersionRef:
    return VersionRef(item_id=ItemId.generate(), version=GitObjectId(digit * 40))


DOCUMENT: Final = _ref("b")
OTHER_VERSION: Final = VersionRef(item_id=DOCUMENT.item_id, version=GitObjectId("a" * 40))
UNRELATED: Final = _ref("f")
LABELS: Final = _ref("1")
OLD_LABELS: Final = VersionRef(item_id=LABELS.item_id, version=GitObjectId("9" * 40))
ACCEPTED, OLD_LABEL_LIST, DRAFT, GUIDELINE, EARLIER, ELSEWHERE = (_ref(d) for d in "234567")
ANNOTATIONS: Final[list[JsonValue]] = [{"label": "Person", "quote": "Fictional Petent"}]


def _set(labels: VersionRef, document: VersionRef = DOCUMENT) -> ArtifactContent:
    content: JsonValue = {
        "document": str(document),
        "label_list": str(labels),
        "annotations": ANNOTATIONS,
    }
    return ArtifactContent(
        kind="artifact",
        name="Annotations of 10300115",
        media_type=ArtifactMediaType.JSON,
        schema=ANNOTATION_SET_SCHEMA,
        derived_from=(str(document), str(labels)),
        content=content,
    )


ARTIFACTS: Final = {
    ACCEPTED: _set(LABELS),
    OLD_LABEL_LIST: _set(OLD_LABELS),
    DRAFT: _set(LABELS),
    GUIDELINE: ArtifactContent(
        kind="artifact",
        name="Annotation guideline",
        media_type=ArtifactMediaType.MARKDOWN,
        schema="markdown",
        derived_from=(),
        content="# Guideline",
    ),
}


ON_A_RUNS_DOCUMENTS: Final = {
    **ARTIFACTS,
    EARLIER: _set(LABELS, OTHER_VERSION),
    ELSEWHERE: _set(LABELS, UNRELATED),
}


def _owner(artifacts: dict[VersionRef, ArtifactContent] = ARTIFACTS) -> ExampleEligibility:
    async def iter_item_references(
        version: CollectionVersionRef, kind: ProjectItemKind
    ) -> AsyncIterator[VersionRef]:
        assert (version, kind) == (CONTENT_VERSION, ProjectItemKind.ARTIFACT)
        for reference in artifacts:
            yield reference

    async def open_artifact(reference: VersionRef) -> ArtifactContent:
        return artifacts[reference]

    async def is_reviewed(reference: VersionRef, kind: ProjectItemKind) -> bool:
        assert kind is ProjectItemKind.ARTIFACT
        return reference != DRAFT

    return ExampleEligibility(
        cast("ContentContext", None),
        cast("OntologyService", None),
        cast("VersionLabelService", None),
        project_content=cast(
            "ProjectContentService", SimpleNamespace(iter_item_references=iter_item_references)
        ),
        process_items=cast(
            "ProcessItemService",
            SimpleNamespace(open_artifact=open_artifact, is_reviewed=is_reviewed),
        ),
    )


@pytest.mark.asyncio
async def test_the_pool_holds_the_merged_sets_the_label_list_rule_keeps(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    asked: list[VersionRef] = []

    async def label_list_rule(
        _owner: ExampleEligibility,
        version: CollectionVersionRef,
        annotation_set: VersionRef,
        label_list: VersionRef,
    ) -> AnnotationSetFit:
        assert version == CONTENT_VERSION
        asked.append(annotation_set)
        return AnnotationSetFit.FITS if label_list == LABELS else AnnotationSetFit.OTHER_LABEL_LIST

    monkeypatch.setattr(ExampleEligibility, "label_list_fit", label_list_rule)

    pool = [accepted async for accepted in _owner().accepted_annotation_sets(CONTENT_VERSION)]

    assert pool == [ACCEPTED]
    assert asked == [ACCEPTED, OLD_LABEL_LIST]


def _label_list_rule(monkeypatch: pytest.MonkeyPatch) -> None:
    async def rule(
        _owner: ExampleEligibility,
        _version: CollectionVersionRef,
        _annotation_set: VersionRef,
        label_list: VersionRef,
    ) -> AnnotationSetFit:
        return AnnotationSetFit.FITS if label_list == LABELS else AnnotationSetFit.OTHER_LABEL_LIST

    monkeypatch.setattr(ExampleEligibility, "label_list_fit", rule)


@pytest.mark.asyncio
async def test_a_run_is_offered_the_sets_on_its_documents_fitting_first_each_with_its_fit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """#230: an annotations input lists the sets on the Run's documents with module B's fit;
    the one that fits first, then the rest with why each is refused; a set on another document
    is not offered at all."""
    _label_list_rule(monkeypatch)

    choices = await _owner(ON_A_RUNS_DOCUMENTS).annotation_set_choices(
        CONTENT_VERSION, frozenset({DOCUMENT})
    )

    assert [(choice.reference, choice.fit) for choice in choices] == [
        (ACCEPTED, AnnotationSetFit.FITS),
        (OLD_LABEL_LIST, AnnotationSetFit.OTHER_LABEL_LIST),
        (DRAFT, AnnotationSetFit.NOT_ACCEPTED),
        (EARLIER, AnnotationSetFit.OTHER_DOCUMENTS),
    ]
    assert choices[0].basis.annotations == len(ANNOTATIONS)


@pytest.mark.asyncio
async def test_a_picked_set_is_read_as_its_annotations_only_where_it_fits(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """#230: the run reads a fitting set's annotations in its place; a set that does not fit is
    refused with its fit, one the content version lacks as not found."""
    _label_list_rule(monkeypatch)
    owner = _owner(ON_A_RUNS_DOCUMENTS)
    subject = frozenset({DOCUMENT})

    assert await owner.annotation_set_value(CONTENT_VERSION, ACCEPTED, subject) == ANNOTATIONS

    with pytest.raises(DmwError) as refused:
        await owner.annotation_set_value(CONTENT_VERSION, EARLIER, subject)
    assert refused.value.code is ErrorCode.INVALID_VALUE
    assert refused.value.details["fit"] == AnnotationSetFit.OTHER_DOCUMENTS.value

    with pytest.raises(DmwError) as missing:
        await owner.annotation_set_value(CONTENT_VERSION, _ref("8"), subject)
    assert missing.value.code is ErrorCode.RESOURCE_NOT_FOUND
