from __future__ import annotations

from types import SimpleNamespace

import pytest
from MongoDBAPI.annotated import AnnotatedRegestCreate

from datamodel_workflow import branch_storage


@pytest.mark.asyncio
@pytest.mark.parametrize("persisted", [True, False])
async def test_annotation_conflict_requires_a_persisted_revision(monkeypatch, persisted):
    failure = ValueError("private vendor validation detail")

    class Annotations:
        async def add_annotated_regest(self, _data):
            raise failure

        async def get_by_regest_id_and_version(self, regest_id, version):
            assert (regest_id, version) == ("10100081", "1.0.0")
            return object() if persisted else None

    monkeypatch.setattr(branch_storage, "_repository", lambda _context: SimpleNamespace(
        annotations=Annotations(),
    ))
    data = AnnotatedRegestCreate(regest_id="10100081", version="1.0.0",
                                header_entities=[], subentry_entities=[])
    expected = branch_storage.AnnotationAlreadyExists if persisted else ValueError
    with pytest.raises(expected) as caught:
        await branch_storage.add_annotated_regest(
            branch_storage.build_branch_context("main"), data,
        )
    if not persisted:
        assert caught.value is failure


def test_collection_names_are_branch_scoped():
    assert (
        branch_storage.collection_name_for_branch("annotations", "main")
        == "annotations__main"
    )
    assert (
        branch_storage.collection_name_for_branch("ontologies", "review_1")
        == "ontologies__review_1"
    )


def test_validate_branch_slug_rejects_unsafe_values():
    with pytest.raises(branch_storage.BranchValidationError):
        branch_storage.validate_branch_slug("Feature One")
    with pytest.raises(branch_storage.BranchValidationError):
        branch_storage.validate_branch_slug("../main")


@pytest.mark.asyncio
async def test_ensure_branch_collections_creates_indexes(monkeypatch):
    monkeypatch.setattr(branch_storage, "BASE_ANNOTATION_COLLECTION", "annotations")
    monkeypatch.setattr(branch_storage, "BASE_ONTOLOGY_COLLECTION", "ontologies")

    class _FakeCollection:
        def __init__(self):
            self.indexes = []

        async def create_index(self, *args, **kwargs):
            self.indexes.append((args, kwargs))
            return kwargs.get("name", "idx")

    collections: dict[str, _FakeCollection] = {}

    async def _fake_get_collection(_db_name, collection_name):
        collections.setdefault(collection_name, _FakeCollection())
        return collections[collection_name]

    monkeypatch.setattr(
        branch_storage.collection_scopes, "get_collection", _fake_get_collection
    )

    context = await branch_storage.ensure_branch_collections("analysis")

    assert context.annotation_collection == "annotations__analysis"
    assert context.ontology_collection == "ontologies__analysis"
    assert collections["annotations__analysis"].indexes
    assert collections["ontologies__analysis"].indexes


@pytest.mark.asyncio
async def test_ensure_main_branch_bootstraps_registry_and_collections(monkeypatch):
    monkeypatch.setattr(branch_storage, "BASE_ANNOTATION_COLLECTION", "annotations")
    monkeypatch.setattr(branch_storage, "BASE_ONTOLOGY_COLLECTION", "ontologies")
    monkeypatch.setattr(
        branch_storage, "BRANCH_REGISTRY_COLLECTION", "ontology_branches"
    )

    class _FakeCollection:
        def __init__(self):
            self.docs = {}
            self.indexes = []

        async def create_index(self, *args, **kwargs):
            self.indexes.append((args, kwargs))
            return kwargs.get("name", "idx")

        async def update_one(self, query, update, upsert=False):
            if upsert and query["branch_slug"] not in self.docs:
                self.docs[query["branch_slug"]] = update["$setOnInsert"]
            return SimpleNamespace(matched_count=1)

        async def find_one(self, query):
            return self.docs.get(query["branch_slug"])

    collections: dict[str, _FakeCollection] = {}

    async def _fake_get_collection(_db_name, collection_name):
        collections.setdefault(collection_name, _FakeCollection())
        return collections[collection_name]

    monkeypatch.setattr(branch_storage, "get_collection", _fake_get_collection)
    monkeypatch.setattr(
        branch_storage.collection_scopes, "get_collection", _fake_get_collection
    )

    branch = await branch_storage.ensure_main_branch()

    assert branch.branch_slug == "main"
    assert branch.annotation_collection == "annotations__main"
    assert branch.ontology_collection == "ontologies__main"
    assert "ontology_branches" in collections
    assert "annotations__main" in collections
    assert "ontologies__main" in collections
