"""The annotation pool as a source scope (vector-search.md V-1, workflow-design-proposal.md
0.4, Select similar examples): `{items: {kind: "artifact", filter: {accepted: true}}}` holds
exactly the sets the eligibility owner lists (`content.examples.accepted_annotation_sets`),
each unit the set's version with its documents' raw text; the resolver adds and drops
nothing. The owner keeps a set only with the label list version the content holds (Q-43).
Fictional data only."""

from __future__ import annotations

from types import SimpleNamespace
from typing import TYPE_CHECKING, Final, cast

import pytest

from dmw.content.public.corpus import CorpusDocument, ItemsScope, Segment
from dmw.content.public.project import ProjectItemKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import CollectionId, ItemId
from dmw.kernel.refs import CollectionVersionRef, GitObjectId, VersionRef
from dmw.threads.frozen_scopes.manifests import ManifestBuilder
from dmw.threads.frozen_scopes.resolution import ScopeResolver

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from pathlib import Path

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


DOCUMENT, SECOND_DOCUMENT, FIRST_SET, SECOND_SET = (_ref(digit) for digit in "b123")
TEXTS: Final = {DOCUMENT: TEXT, SECOND_DOCUMENT: OTHER_TEXT}


def _content() -> ContentModule:
    async def accepted_annotation_sets(
        version: CollectionVersionRef,
    ) -> AsyncIterator[SimpleNamespace]:
        assert version == CONTENT_VERSION
        yield SimpleNamespace(reference=FIRST_SET, documents=(DOCUMENT,))
        yield SimpleNamespace(reference=SECOND_SET, documents=(DOCUMENT, SECOND_DOCUMENT))

    async def open_document(reference: VersionRef) -> SimpleNamespace:
        text = TEXTS[reference]
        root = Segment("regest", None, 0, len(text), ())
        return SimpleNamespace(
            reference=reference,
            document=CorpusDocument(reference.item_id, "10300115", {}, text, root),
        )

    return cast(
        "ContentModule",
        SimpleNamespace(
            examples=SimpleNamespace(accepted_annotation_sets=accepted_annotation_sets),
            corpora=SimpleNamespace(open_document=open_document),
        ),
    )


def _resolver(tmp_path: Path) -> tuple[ScopeResolver, ManifestBuilder]:
    manifest = ManifestBuilder(tmp_path, maximum_units=100)
    bindings = cast("ThreadBindings", SimpleNamespace(content_version=str(CONTENT_VERSION)))
    return ScopeResolver(_content(), bindings, manifest), manifest


@pytest.mark.asyncio
async def test_the_scope_holds_exactly_the_sets_the_eligibility_owner_lists(
    tmp_path: Path,
) -> None:
    resolver, manifest = _resolver(tmp_path)
    scope = ItemsScope.model_validate({"items": {"kind": "artifact", "filter": {"accepted": True}}})

    units = list(manifest.units(await resolver.resolve(scope)))

    assert [(unit.unit, unit.kind) for unit in units] == [
        (str(FIRST_SET), "item"),
        (str(SECOND_SET), "item"),
    ]
    assert [unit.size_bytes for unit in units] == [
        len(TEXT.encode()),
        len(f"{TEXT}\n\n{OTHER_TEXT}".encode()),
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "items",
    [
        {"kind": "few_shot_example", "filter": {"accepted": True}},
        {"kind": "artifact", "filter": {"accepted": True, "tags": ["people"]}},
    ],
)
async def test_accepted_selects_annotation_set_artifacts_only(
    tmp_path: Path, items: dict[str, object]
) -> None:
    resolver, _ = _resolver(tmp_path)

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
    assert await examples.annotation_set_eligible(version, annotation_set, labels)
    assert not await examples.annotation_set_eligible(version, annotation_set, other)
