"""Reads agents use instead of whole items: ontology term search and slices, and the entry
lookup after an import (mcp-endpoint.md, What each tool needs from the modules). Corpus
search: test_corpus_search.py."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.corpus import CorpusImportRequest, ImportMode
from dmw.content.public.process import OntologyTermKind
from dmw.content.public.project import CreateItem, OntologyModuleContent
from dmw.content.versioning.pygit2_store import Pygit2VersionStore
from dmw.kernel.ids import ProjectId, UserId
from dmw.kernel.refs import CollectionVersionRef
from tests.content.fictional_corpora import REGISTER_RECORDS, REGISTER_SEGMENTATION
from tests.fictional_ontologies import CORE_TURTLE, EXAMPLES_TURTLE, FICTIONAL_NAMESPACE
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from dmw.content import ContentModule

ACTOR: Final = UserId.generate()
EX: Final = FICTIONAL_NAMESPACE

pytestmark = pytest.mark.asyncio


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
    await content_module.search_preparation.until_prepared()
    return result.version


async def _model(content_module: ContentModule) -> CollectionVersionRef:
    view = await content_module.project_change_sets.propose_change_set(
        project_id=ProjectId.generate(),
        title="Add the fictional model",
        edits=[
            CreateItem(
                OntologyModuleContent(kind="ontology_module", name="Core", turtle=CORE_TURTLE)
            ),
            CreateItem(
                OntologyModuleContent(
                    kind="ontology_module", name="Examples", turtle=EXAMPLES_TURTLE
                )
            ),
        ],
        actor=ACTOR,
        admit_pins=admit_any_pins,
    )
    return CollectionVersionRef(collection_id=view.record.collection_id, commit=view.diff.head)


async def test_term_search_ranks_label_matches_and_filters_kinds(
    content_module: ContentModule,
) -> None:
    version = await _model(content_module)
    ontology = content_module.ontology

    found = await ontology.search_terms(version, "mon", term_kinds=None, triggers=(), limit=10)
    classes = await ontology.search_terms(
        version,
        "lives",
        term_kinds=frozenset({OntologyTermKind.CLASS}),
        triggers=(),
        limit=10,
    )

    assert [hit.term.iri for hit in found.hits] == [f"{EX}Monastery", f"{EX}Monk"]
    monk = found.hits[1].term
    assert monk.parents == (f"{EX}Person",)
    assert [label.text for label in monk.labels] == ["Monk"]
    assert classes.hits == ()


async def test_slice_grows_by_depth_and_keeps_restrictions_whole(
    content_module: ContentModule,
) -> None:
    version = await _model(content_module)
    ontology = content_module.ontology

    flat = await ontology.slice(version, [f"{EX}Monk"], depth=0, modules=None)
    wider = await ontology.slice(version, [f"{EX}Monk", f"{EX}Nobody"], depth=1, modules=None)

    assert flat.content.included_iris == (f"{EX}Monk",)
    assert "owl:someValuesFrom ex:Monastery" in flat.content.turtle
    assert flat.content.triple_count == 7  # type, label, two parents, three restriction triples
    assert set(wider.content.included_iris) == {f"{EX}Monk", f"{EX}Person", f"{EX}Nobody"}
    assert wider.content.missing_iris == (f"{EX}Nobody",)
    assert len(flat.modules_read) == 2


async def test_import_prepares_entry_lookup_before_the_first_exact_request(
    content_module: ContentModule, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Spec C7: exact lookup after import must not initialize a whole-corpus title index.
    version = await _register(content_module)

    def no_body(*_args: object) -> None:
        pytest.fail("The first exact selection after import must read no document bodies.")

    monkeypatch.setattr(Pygit2VersionStore, "read_blob", no_body)
    result = await content_module.corpora.search_entries(version, "1/2", offset=0, limit=1)
    assert [entry.key for entry in result.documents] == ["1/2"]
