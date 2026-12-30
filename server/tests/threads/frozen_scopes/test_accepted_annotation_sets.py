"""The annotation pool as a source scope (vector-search.md V-1, workflow-design-proposal.md
0.4, Select similar examples): `{items: {kind: "artifact", filter: {accepted: true}}}` holds
exactly the sets the eligibility owner lists (`content.examples.accepted_annotation_sets`);
the resolver adds and drops nothing. Each unit's text is its documents' raw text, read by the
one unit-text owner (`item_text`), so the text a tool reads later matches the frozen digest
(Sol r2 S3). The owner keeps a set only with the label list version the content holds
(Q-43). Fictional data only."""

from __future__ import annotations

from types import SimpleNamespace
from typing import TYPE_CHECKING, Final, cast

import pytest

from dmw.content.public.corpus import CorpusDocument, ItemsScope, Segment
from dmw.content.public.process import ANNOTATION_SET_SCHEMA, ArtifactContent, ArtifactMediaType
from dmw.content.public.project import AnnotationSetFit, ProjectItemKind
from dmw.kernel.digests import sha256_digest
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import CollectionId, ItemId
from dmw.kernel.refs import CollectionVersionRef, GitObjectId, VersionRef
from dmw.threads.frozen_scopes.manifests import ManifestBuilder
from dmw.threads.frozen_scopes.resolution import ScopeResolver, item_text

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Iterator
    from pathlib import Path

    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.threads.domain.settings import ThreadBindings
    from tests.threads.support import World

TEXT: Final = "Konrad dux. Monten.\nKonrad de ante diem."
OTHER_TEXT: Final = "Hinricus de Sonstwo."
CONTENT_VERSION: Final = CollectionVersionRef(
    collection_id=CollectionId.generate(), commit=GitObjectId("c" * 40)
)


def _ref(digit: str) -> VersionRef:
    return VersionRef(item_id=ItemId.generate(), version=GitObjectId(digit * 40))


DOCUMENT, SECOND_DOCUMENT, LABELS, FIRST_SET, SECOND_SET = (_ref(digit) for digit in "b4123")
TEXTS: Final = {DOCUMENT: TEXT, SECOND_DOCUMENT: OTHER_TEXT}


def _set(*documents: VersionRef) -> ArtifactContent:
    content: JsonValue = {
        "document": str(documents[0]),
        "documents": [str(document) for document in documents],
        "label_list": str(LABELS),
        "annotations": [],
    }
    return ArtifactContent(
        kind="artifact",
        name="Annotations of 10300115",
        media_type=ArtifactMediaType.JSON,
        schema=ANNOTATION_SET_SCHEMA,
        derived_from=(str(LABELS),),
        content=content,
    )


DOCUMENTS: Final = {FIRST_SET: (DOCUMENT,), SECOND_SET: (DOCUMENT, SECOND_DOCUMENT)}
ARTIFACTS: Final = {reference: _set(*documents) for reference, documents in DOCUMENTS.items()}


def _content() -> ContentModule:
    async def accepted_annotation_sets(version: CollectionVersionRef) -> AsyncIterator[VersionRef]:
        assert version == CONTENT_VERSION
        for reference in ARTIFACTS:
            yield reference

    async def open_item(reference: VersionRef) -> SimpleNamespace:
        return SimpleNamespace(reference=reference, kind=ProjectItemKind.ARTIFACT)

    async def open_artifact(reference: VersionRef) -> ArtifactContent:
        return ARTIFACTS[reference]

    def opened(reference: VersionRef) -> SimpleNamespace:
        text = TEXTS[reference]
        root = Segment("regest", None, 0, len(text), ())
        return SimpleNamespace(
            reference=reference,
            document=CorpusDocument(reference.item_id, "10300115", {}, text, root),
        )

    async def documents_of_set(reference: VersionRef) -> tuple[SimpleNamespace, ...]:
        return tuple(opened(document) for document in DOCUMENTS[reference])

    return cast(
        "ContentModule",
        SimpleNamespace(
            examples=SimpleNamespace(accepted_annotation_sets=accepted_annotation_sets),
            project_content=SimpleNamespace(open_item=open_item),
            process_items=SimpleNamespace(open_artifact=open_artifact),
            document_annotations=SimpleNamespace(documents_of_set=documents_of_set),
        ),
    )


@pytest.fixture
def manifest(tmp_path: Path) -> Iterator[ManifestBuilder]:
    builder = ManifestBuilder(tmp_path, maximum_units=100)
    yield builder
    builder.close()


def _resolver(manifest: ManifestBuilder, content: ContentModule) -> ScopeResolver:
    bindings = cast("ThreadBindings", SimpleNamespace(content_version=str(CONTENT_VERSION)))
    return ScopeResolver(content, bindings, manifest)


@pytest.mark.asyncio
async def test_the_scope_holds_exactly_the_sets_the_eligibility_owner_lists(
    manifest: ManifestBuilder,
) -> None:
    content = _content()
    resolver = _resolver(manifest, content)
    scope = ItemsScope.model_validate({"items": {"kind": "artifact", "filter": {"accepted": True}}})

    units = list(manifest.units(await resolver.resolve(scope)))

    assert [(unit.unit, unit.kind) for unit in units] == [
        (str(FIRST_SET), "item"),
        (str(SECOND_SET), "item"),
    ]
    texts = [await item_text(content, VersionRef.parse(unit.unit)) for unit in units]
    assert texts == [TEXT, f"{TEXT}\n\n{OTHER_TEXT}"]
    assert [unit.text_sha256 for unit in units] == [sha256_digest(text.encode()) for text in texts]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "items",
    [
        {"kind": "few_shot_example", "filter": {"accepted": True}},
        {"kind": "artifact", "filter": {"accepted": True, "tags": ["people"]}},
    ],
)
async def test_accepted_selects_annotation_set_artifacts_only(
    manifest: ManifestBuilder, items: dict[str, object]
) -> None:
    resolver = _resolver(manifest, _content())

    with pytest.raises(DmwError) as refused:
        await resolver.resolve(ItemsScope.model_validate({"items": items}))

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
    fits = await examples.label_list_fit(version, annotation_set, labels)
    assert fits is AnnotationSetFit.FITS
    refused = await examples.label_list_fit(version, annotation_set, other)
    assert refused is AnnotationSetFit.OTHER_LABEL_LIST
