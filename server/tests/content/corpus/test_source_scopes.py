"""Source scopes over a corpus version (vector-search.md V-1): every form, reference
order, a stable digest, and the size limit. Fictional register entries only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest
from pydantic import TypeAdapter, ValidationError

from dmw.content.public.corpus import CorpusImportRequest, ImportMode, SourceScope
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ProjectId, UserId
from dmw.kernel.refs import CollectionVersionRef
from tests.content.fictional_corpora import REGISTER_RECORDS, REGISTER_SEGMENTATION
from tests.content.project.test_document_annotations_bounded import settings as settings  # noqa: PLC0414 - pytest fixture
from tests.content.project.test_project_change_sets import _proposed

if TYPE_CHECKING:
    from dmw.content import ContentModule

ACTOR: Final = UserId.generate()
SCOPES: Final[TypeAdapter[SourceScope]] = TypeAdapter(SourceScope)


async def _register(content_module: ContentModule) -> CollectionVersionRef:
    corpus = await content_module.corpora.create_corpus(
        project_id=ProjectId.generate(),
        name="Fictional register",
        segmentation=REGISTER_SEGMENTATION,
        actor=ACTOR,
    )
    result = await content_module.corpora.import_documents(
        corpus_id=corpus.record.collection_id,
        request=CorpusImportRequest(
            records=REGISTER_RECORDS, mode=ImportMode.REPLACE_ALL, segmentation=None
        ),
        expected_version=None,
        actor=ACTOR,
    )
    return result.version


@pytest.mark.asyncio
async def test_small_pages_hide_no_keys_or_items(content_module: ContentModule) -> None:
    """Spec: SOT-10a: a two-entry page hides neither later keys nor project items."""
    version = await _register(content_module)
    found = await content_module.corpora.find_document_by_key(version, "1/3")
    assert found is not None
    assert found.document.key == "1/3"
    assert await content_module.corpora.find_document_by_key(version, "missing") is None
    proposal = await _proposed(content_module)
    version = CollectionVersionRef(
        collection_id=proposal.record.collection_id, commit=proposal.diff.head
    )
    entries = [entry async for entry in content_module.project_content.iter_items(version)]
    first = await content_module.project_content.list_items(version, offset=0, limit=2)
    second = await content_module.project_content.list_items(version, offset=2, limit=2)
    assert entries == [*first.items, *second.items]


async def _units(
    content_module: ContentModule, version: CollectionVersionRef, scope: object
) -> list[tuple[str, str | None]]:
    resolved = await content_module.source_scopes.resolve(
        version, SCOPES.validate_python(scope), maximum_units=100
    )
    return [(unit.document_key, unit.segment_path) for unit in resolved.units]


@pytest.mark.asyncio
async def test_every_form_resolves_in_reference_order(content_module: ContentModule) -> None:
    version = await _register(content_module)
    everything = [("1/1", None), ("1/2", None), ("1/3", None)]
    assert await _units(content_module, version, {"corpus": "bound"}) == everything
    assert await _units(content_module, version, {"documents": ["1/3", "1/1"]}) == [
        ("1/1", None),
        ("1/3", None),
    ]
    assert await _units(content_module, version, {"metadata": {"volume": "1"}}) == everything[:2]
    subentries = {"segments": {"type": "subentry", "within": {"corpus": "bound"}}}
    assert await _units(content_module, version, subentries) == [
        ("1/1", "subentry.1"),
        ("1/1", "subentry.2"),
        ("1/2", "subentry.1"),
    ]
    assert await _units(
        content_module,
        version,
        {
            "except": [
                subentries,
                {"segments": {"type": "subentry", "within": {"documents": ["1/1"]}}},
            ]
        },
    ) == [("1/2", "subentry.1")]
    assert await _units(
        content_module,
        version,
        {
            "union": [
                {"documents": ["1/3"]},
                {"intersection": [{"corpus": "bound"}, {"documents": ["1/2"]}]},
            ]
        },
    ) == [("1/2", None), ("1/3", None)]


@pytest.mark.asyncio
async def test_named_segments_resolve_and_a_missing_one_is_refused(
    content_module: ContentModule,
) -> None:
    version = await _register(content_module)
    first = (
        await content_module.source_scopes.resolve(
            version, SCOPES.validate_python({"documents": ["1/1"]}), maximum_units=10
        )
    ).units[0]
    named = {"segment_refs": [f"{first.reference}#subentry.2", f"{first.reference}#head"]}
    assert await _units(content_module, version, named) == [("1/1", "head"), ("1/1", "subentry.2")]
    with pytest.raises(DmwError) as missing:
        await _units(content_module, version, {"segment_refs": [f"{first.reference}#subentry.9"]})
    assert missing.value.code is ErrorCode.RESOURCE_NOT_FOUND
    with pytest.raises(DmwError) as unknown:
        await _units(content_module, version, {"documents": ["9/9"]})
    assert unknown.value.code is ErrorCode.RESOURCE_NOT_FOUND


@pytest.mark.asyncio
async def test_the_digest_is_stable_and_the_size_is_bounded(content_module: ContentModule) -> None:
    version = await _register(content_module)
    scope = SCOPES.validate_python({"corpus": "bound"})
    first = await content_module.source_scopes.resolve(version, scope, maximum_units=10)
    again = await content_module.source_scopes.resolve(version, scope, maximum_units=10)
    assert first.digest == again.digest
    assert first.digest.startswith("sha256-jcs:")
    with pytest.raises(DmwError) as too_many:
        await content_module.source_scopes.resolve(version, scope, maximum_units=2)
    assert too_many.value.code is ErrorCode.CONTENT_LIMIT_EXCEEDED


def test_unknown_forms_are_refused() -> None:
    with pytest.raises(ValidationError):
        SCOPES.validate_python({"unknown_scope": {"kind": "few_shot_example"}})
    with pytest.raises(ValidationError):
        SCOPES.validate_python({"corpus": "bound", "documents": ["1/1"]})
