"""The annotation pool as a source scope (vector-search.md V-1, workflow-design-proposal.md
0.4, Select similar examples): `{items: {kind: "artifact", filter: {accepted: true}}}` lists
the `dmw-annotation-set/1` artifacts merged into `main` at the bound content version, each
unit the set's version with its raw entry as text. Only the eligibility owner
(`content.examples`) drops a set, so a set it drops never reaches the candidates; a draft is
never accepted. The owner keeps a set only with the label list version the content holds
(Q-43). Fictional data only."""

from __future__ import annotations

from types import SimpleNamespace
from typing import TYPE_CHECKING, Final, cast

import pytest

from dmw.content.public.corpus import CorpusDocument, ItemsScope, Segment
from dmw.content.public.process import ANNOTATION_SET_SCHEMA, ArtifactContent, ArtifactMediaType
from dmw.content.public.project import ProjectItemKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import CollectionId, ItemId
from dmw.kernel.refs import CollectionVersionRef, GitObjectId, VersionRef
from dmw.threads.frozen_scopes.manifests import ManifestBuilder
from dmw.threads.frozen_scopes.resolution import ScopeResolver

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from pathlib import Path

    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.threads.domain.settings import ThreadBindings
    from tests.threads.support import World

TEXT: Final = "Konrad dux. Monten.\nKonrad de ante diem."
CONTENT_VERSION: Final = CollectionVersionRef(
    collection_id=CollectionId.generate(), commit=GitObjectId("c" * 40)
)
DOCUMENT: Final = VersionRef(item_id=ItemId.generate(), version=GitObjectId("b" * 40))
LABELS: Final = VersionRef(item_id=ItemId.generate(), version=GitObjectId("1" * 40))
OLD_LABELS: Final = VersionRef(item_id=LABELS.item_id, version=GitObjectId("9" * 40))


def _ref(digit: str) -> VersionRef:
    return VersionRef(item_id=ItemId.generate(), version=GitObjectId(digit * 40))


ACCEPTED: Final = _ref("2")
OLD_LABEL_LIST: Final = _ref("3")
DRAFT: Final = _ref("4")
GUIDELINE: Final = _ref("5")


def _set(labels: VersionRef) -> ArtifactContent:
    content: JsonValue = {
        "document": str(DOCUMENT),
        "label_list": str(labels),
        "annotations": [
            {
                "segment": f"{DOCUMENT}#head",
                "start": 0,
                "end": 6,
                "quote": "Konrad",
                "label": "person",
                "note": "",
            }
        ],
    }
    return ArtifactContent(
        kind="artifact",
        name="Annotations of 10300115",
        media_type=ArtifactMediaType.JSON,
        schema=ANNOTATION_SET_SCHEMA,
        derived_from=(str(DOCUMENT), str(labels)),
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


def _content(dropped: list[VersionRef]) -> ContentModule:
    head = Segment("head", None, 0, TEXT.index("\n"), ())
    root = Segment("regest", None, 0, len(TEXT), (head,))
    document = CorpusDocument(DOCUMENT.item_id, "10300115", {}, TEXT, root)

    async def iter_item_references(
        version: CollectionVersionRef, kind: ProjectItemKind
    ) -> AsyncIterator[VersionRef]:
        assert (version, kind) == (CONTENT_VERSION, ProjectItemKind.ARTIFACT)
        for reference in ARTIFACTS:
            yield reference

    async def open_artifact(reference: VersionRef) -> ArtifactContent:
        return ARTIFACTS[reference]

    async def is_reviewed(reference: VersionRef, kind: ProjectItemKind) -> bool:
        assert kind is ProjectItemKind.ARTIFACT
        return reference != DRAFT

    async def annotation_set_eligible(
        version: CollectionVersionRef, annotation_set: VersionRef, label_list: VersionRef
    ) -> bool:
        assert version == CONTENT_VERSION
        if label_list != LABELS:
            dropped.append(annotation_set)
            return False
        return True

    async def open_document(reference: VersionRef) -> SimpleNamespace:
        assert reference == DOCUMENT
        return SimpleNamespace(reference=reference, document=document)

    return cast(
        "ContentModule",
        SimpleNamespace(
            project_content=SimpleNamespace(iter_item_references=iter_item_references),
            process_items=SimpleNamespace(open_artifact=open_artifact, is_reviewed=is_reviewed),
            examples=SimpleNamespace(annotation_set_eligible=annotation_set_eligible),
            corpora=SimpleNamespace(open_document=open_document),
        ),
    )


def _resolver(tmp_path: Path, content: ContentModule) -> tuple[ScopeResolver, ManifestBuilder]:
    manifest = ManifestBuilder(tmp_path, maximum_units=100)
    bindings = cast("ThreadBindings", SimpleNamespace(content_version=str(CONTENT_VERSION)))
    return ScopeResolver(content, bindings, manifest), manifest


@pytest.mark.asyncio
async def test_the_pool_is_the_merged_annotation_sets_the_eligibility_owner_keeps(
    tmp_path: Path,
) -> None:
    dropped: list[VersionRef] = []
    resolver, manifest = _resolver(tmp_path, _content(dropped))
    scope = ItemsScope.model_validate({"items": {"kind": "artifact", "filter": {"accepted": True}}})

    table = await resolver.resolve(scope)

    units = list(manifest.units(table))
    assert [(unit.unit, unit.kind) for unit in units] == [(str(ACCEPTED), "item")]
    assert dropped == [OLD_LABEL_LIST]


@pytest.mark.asyncio
async def test_accepted_selects_annotation_set_artifacts_only(tmp_path: Path) -> None:
    resolver, _ = _resolver(tmp_path, _content([]))
    scope = ItemsScope.model_validate(
        {"items": {"kind": "few_shot_example", "filter": {"accepted": True}}}
    )

    with pytest.raises(DmwError) as refused:
        await resolver.resolve(scope)

    assert refused.value.code is ErrorCode.DEFINITION_INVALID


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_an_annotation_set_counts_only_with_the_label_list_version_held(
    world: World,
) -> None:
    """Spec: vector-search.md, eligible examples: "accepted annotation sets of the bound label
    list … exact versions (Q-43)"; R7: the same cut-off as other examples (none here)."""
    version = CollectionVersionRef.parse(world.bindings.content_version)
    listing = await world.content.project_content.list_items(version, offset=0, limit=100)
    labels = next(
        item.reference for item in listing.items if item.kind is ProjectItemKind.LABEL_LIST
    )
    other = VersionRef(item_id=labels.item_id, version=GitObjectId("e" * 40))
    annotation_set = _ref("6")

    examples = world.content.examples
    assert await examples.annotation_set_eligible(version, annotation_set, labels)
    assert not await examples.annotation_set_eligible(version, annotation_set, other)
