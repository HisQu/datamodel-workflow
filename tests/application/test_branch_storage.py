from __future__ import annotations

from types import SimpleNamespace
from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest
from MongoDBAPI.annotated import AnnotatedRegestCreate, AnnotatedRegestInDB
from MongoDBAPI.ontologies import OntologyInDB

from datamodel_workflow.runtime import ontology_branches as branch_storage


@pytest.mark.asyncio
@pytest.mark.parametrize("persisted", [True, False])
async def test_annotation_conflict_requires_a_persisted_revision(
    monkeypatch, persisted
):
    failure = ValueError("private vendor validation detail")

    class Annotations:
        async def add_annotated_regest(self, _data):
            raise failure

        async def get_by_regest_id_and_version(self, regest_id, version):
            assert (regest_id, version) == ("10100081", "1.0.0")
            return object() if persisted else None

    monkeypatch.setattr(
        branch_storage,
        "_repository",
        lambda _context: SimpleNamespace(
            annotations=Annotations(),
        ),
    )
    data = AnnotatedRegestCreate(
        regest_id="10100081", version="1.0.0", header_entities=[], subentry_entities=[]
    )
    expected = branch_storage.AnnotationAlreadyExists if persisted else ValueError
    with pytest.raises(expected) as caught:
        await branch_storage.add_annotated_regest(
            branch_storage.build_branch_context("main"),
            data,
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


@pytest.fixture
def branch_copies(monkeypatch):
    source = branch_storage.build_branch_context("source")
    target = branch_storage.build_branch_context("target")
    monkeypatch.setattr(
        branch_storage,
        "resolve_branch_context",
        AsyncMock(side_effect=[source, target]),
    )
    monkeypatch.setattr(
        branch_storage,
        "get_branch",
        AsyncMock(return_value=SimpleNamespace(latest_version="4.0.0")),
    )
    annotation = AnnotatedRegestInDB(
        mongo_id="old-annotation",
        regest_id="r1",
        version="1.10.0",
        annotator_id="old-editor",
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
        header_entities=[{"type": "Person", "value": "Alice"}],
        subentry_entities=[],
        ontology={"ontology_collection_id": "old-ontology"},
    )
    ontology = OntologyInDB(
        mongo_id="old-ontology",
        regest_id="r1",
        version="1.10.0",
        creator_id="old-editor",
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
        ontology_name="Example",
        explanation="Evidence",
        tbox="TBox",
        abox="ABox",
        annotations=[{"annotations_collection_id": "old-annotation"}],
    )
    monkeypatch.setattr(
        branch_storage,
        "get_annotated_regests_by_regest_id",
        AsyncMock(
            return_value=[
                annotation,
                annotation.model_copy(
                    update={
                        "version": "1.9.0",
                        "header_entities": [],
                    }
                ),
            ]
        ),
    )
    monkeypatch.setattr(
        branch_storage,
        "get_annotated_regest_by_id_and_version",
        AsyncMock(return_value=None),
    )
    monkeypatch.setattr(
        branch_storage, "get_ontology_by_id_and_version", AsyncMock(return_value=None)
    )
    monkeypatch.setattr(
        branch_storage, "get_ontology_by_mongo_id", AsyncMock(return_value=ontology)
    )
    monkeypatch.setattr(
        branch_storage, "add_ontology", AsyncMock(return_value="new-ontology")
    )
    monkeypatch.setattr(
        branch_storage, "add_annotated_regest", AsyncMock(return_value="new-annotation")
    )
    monkeypatch.setattr(branch_storage, "update_ontology", AsyncMock(return_value=True))
    monkeypatch.setattr(branch_storage, "delete_ontology", AsyncMock(return_value=True))
    return source, target, annotation, ontology


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "link_failure", [False, RuntimeError("injected backlink failure")]
)
async def test_import_keeps_copies_when_backlink_fails_and_reports_nonfatal_receipt(
    monkeypatch,
    branch_copies,
    link_failure,
):
    source, target, annotation, ontology = branch_copies
    before = (annotation.model_dump(mode="json"), ontology.model_dump(mode="json"))
    backlink = (
        AsyncMock(side_effect=link_failure)
        if isinstance(link_failure, Exception)
        else AsyncMock(return_value=False)
    )
    monkeypatch.setattr(branch_storage, "update_ontology", backlink)
    result = await branch_storage.import_latest_branch_examples(
        source_branch="source",
        target_branch="target",
        regest_ids=["r1", "r1"],
        creator_id="new-editor",
        annotator_id="new-annotator",
    )
    assert result.requested_count == 1
    assert result.imported_regest_ids == ["r1"] and result.failed_regest_ids == []
    assert len(result.errors) == 1
    branch_storage.get_ontology_by_mongo_id.assert_awaited_once_with(
        source, "old-ontology"
    )
    context, copied_ontology = branch_storage.add_ontology.await_args.args
    assert context == target
    assert (
        copied_ontology.version == "4.0.0"
        and copied_ontology.creator_id == "new-editor"
    )
    assert (
        copied_ontology.annotations == []
        and "mongo_id" not in type(copied_ontology).model_fields
    )
    context, copied_annotation = branch_storage.add_annotated_regest.await_args.args
    assert context == target
    assert (
        copied_annotation.version == "4.0.0"
        and copied_annotation.annotator_id == "new-annotator"
    )
    assert copied_annotation.ontology.ontology_collection_id == "new-ontology"
    assert copied_annotation.header_entities == annotation.header_entities
    backlink.assert_awaited_once_with(
        target,
        "r1",
        "4.0.0",
        {
            "annotations": [{"annotations_collection_id": "new-annotation"}],
        },
    )
    branch_storage.delete_ontology.assert_not_awaited()
    assert (
        annotation.model_dump(mode="json"),
        ontology.model_dump(mode="json"),
    ) == before


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "annotation_copy", [None, RuntimeError("injected annotation copy failure")]
)
async def test_import_compensates_rejected_annotation_but_preserves_unknown_write_outcome(
    monkeypatch,
    branch_copies,
    annotation_copy,
):
    source, target, annotation, ontology = branch_copies

    async def annotations(context, regest_id):
        assert context == source
        return (
            []
            if regest_id == "missing"
            else [
                annotation.model_copy(
                    update={
                        "regest_id": regest_id,
                        "ontology": annotation.ontology.model_copy(
                            update={
                                "ontology_collection_id": f"source-{regest_id}",
                            }
                        ),
                    }
                )
            ]
        )

    monkeypatch.setattr(
        branch_storage,
        "get_annotated_regests_by_regest_id",
        AsyncMock(side_effect=annotations),
    )
    monkeypatch.setattr(
        branch_storage,
        "get_ontology_by_mongo_id",
        AsyncMock(
            side_effect=lambda _context, identity: ontology.model_copy(
                update={"regest_id": identity.removeprefix("source-")}
            )
        ),
    )
    monkeypatch.setattr(
        branch_storage,
        "get_annotated_regest_by_id_and_version",
        AsyncMock(
            side_effect=lambda _context, regest_id, _version: (
                object() if regest_id == "existing" else None
            )
        ),
    )
    monkeypatch.setattr(
        branch_storage,
        "add_ontology",
        AsyncMock(side_effect=["orphan", "complete-ontology"]),
    )
    monkeypatch.setattr(
        branch_storage,
        "add_annotated_regest",
        AsyncMock(side_effect=[annotation_copy, "complete-annotation"]),
    )
    result = await branch_storage.import_latest_branch_examples(
        source_branch="source",
        target_branch="target",
        regest_ids=["missing", "existing", "failed", "complete"],
        creator_id="new-editor",
        annotator_id="new-annotator",
    )
    assert result.requested_count == 4
    assert result.missing_regest_ids == ["missing"]
    assert result.skipped_existing_regest_ids == ["existing"]
    assert result.failed_regest_ids == ["failed"] and result.imported_regest_ids == [
        "complete"
    ]
    assert len(result.errors) == 1
    if annotation_copy is None:
        branch_storage.delete_ontology.assert_awaited_once_with(target, "orphan")
    else:
        branch_storage.delete_ontology.assert_not_awaited()
    branch_storage.update_ontology.assert_awaited_once_with(
        target,
        "complete",
        "4.0.0",
        {
            "annotations": [{"annotations_collection_id": "complete-annotation"}],
        },
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("ontology_copy", [None, RuntimeError("injected copy failure")])
async def test_import_ontology_failure_stops_annotation_copy(
    monkeypatch, branch_copies, ontology_copy
):
    add = (
        AsyncMock(side_effect=ontology_copy)
        if isinstance(ontology_copy, Exception)
        else AsyncMock(return_value=None)
    )
    monkeypatch.setattr(branch_storage, "add_ontology", add)
    result = await branch_storage.import_latest_branch_examples(
        source_branch="source",
        target_branch="target",
        regest_ids=["r1"],
        creator_id="new-editor",
        annotator_id="new-annotator",
    )
    assert result.failed_regest_ids == ["r1"] and result.imported_regest_ids == []
    assert len(result.errors) == 1
    branch_storage.add_annotated_regest.assert_not_awaited()
    branch_storage.update_ontology.assert_not_awaited()
    branch_storage.delete_ontology.assert_not_awaited()


@pytest.mark.asyncio
async def test_import_without_source_ontology_copies_only_annotation(
    monkeypatch, branch_copies
):
    source, target, annotation, _ontology = branch_copies
    unlinked = annotation.model_copy(update={"ontology": None})
    monkeypatch.setattr(
        branch_storage,
        "get_annotated_regests_by_regest_id",
        AsyncMock(return_value=[unlinked]),
    )
    result = await branch_storage.import_latest_branch_examples(
        source_branch="source",
        target_branch="target",
        regest_ids=["r1"],
        creator_id="new-editor",
        annotator_id="new-annotator",
    )
    assert result.imported_regest_ids == ["r1"] and result.errors == []
    context, copied = branch_storage.add_annotated_regest.await_args.args
    assert context == target and copied.ontology is None and copied.version == "4.0.0"
    branch_storage.get_ontology_by_mongo_id.assert_not_awaited()
    branch_storage.add_ontology.assert_not_awaited()
    branch_storage.update_ontology.assert_not_awaited()
    branch_storage.get_annotated_regests_by_regest_id.assert_awaited_once_with(
        source, "r1"
    )
