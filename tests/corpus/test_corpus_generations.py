"""A generation pointer publishes every page together to all source readers."""

from __future__ import annotations

from datamodel_workflow.corpus.models import RevisionCandidate

from functools import partial

import pytest

from datamodel_workflow.corpus.models import CorpusScope
from datamodel_workflow.runtime.corpus.repository import CorpusRepository
from datamodel_workflow.corpus.revision_encoding import head_storage_key
from datamodel_workflow.corpus.service import CorpusService
from datamodel_workflow.runtime.corpus.search import search_current
from datamodel_workflow.corpus.revision_encoding import scope_key
from datamodel_workflow.corpus.sources import SourceRecord
from datamodel_workflow.core.text_references import DocumentRef

pytest_plugins = ("tests.support.mongo",)


@pytest.mark.integration
@pytest.mark.asyncio
async def test_two_staged_pages_remain_inert_until_one_source_pointer_flip(
    disposable_mongo,
):
    repo = CorpusRepository(disposable_mongo)
    await repo.ensure_indexes()
    scope = CorpusScope("project", "corpus")
    other = CorpusScope("project", "other")
    source_key, generation_id = "source-a", "generation-1"
    for identifier, text in (("a", "A"), ("b", "B")):
        revision = f"import-{identifier}"
        candidate = repo.candidate_row(
            scope,
            RevisionCandidate(
                document_id=identifier,
                sections=(text,),
                revision=revision,
                parent=None,
                author_id="import",
                reason="Imported source",
                origin="import",
                fingerprint=f"fingerprint-{identifier}",
            ),
        )
        await repo.revisions.insert_one(candidate)
        await disposable_mongo.corpus_generation_members.insert_one(
            {
                "_id": f"{generation_id}:{identifier}",
                "project_id": scope.project_id,
                "corpus_id": scope.corpus_id,
                "source_key": source_key,
                "generation_id": generation_id,
                "document_id": identifier,
                "revision": revision,
                "original_revision": revision,
                "disposition": "present",
                "row_locator": identifier,
            }
        )

    assert await repo.current_many(scope, ("a", "b")) == {}
    assert await repo.read_revision(scope, "a", "import-a") is None
    assert (await repo.list_current(scope))[0] == ()
    await disposable_mongo.corpus_import_sources.insert_one(
        {
            "_id": source_key,
            "project_id": scope.project_id,
            "corpus_id": scope.corpus_id,
            "active_generation_id": generation_id,
        }
    )
    await disposable_mongo.corpus_import_receipts.insert_one(
        {
            "_id": generation_id,
            "project_id": scope.project_id,
            "corpus_id": scope.corpus_id,
            "source_key": source_key,
            "generation_id": generation_id,
            "visibility_version": 1,
        }
    )
    current = await repo.current_many(scope, ("a", "b"))
    assert [current[key].text for key in ("a", "b")] == ["A", "B"]
    assert (await repo.current(scope, "a")).document.revision == "import-a"
    assert (await repo.list_current(scope))[0][1].document.document_id == "b"
    matching, end = await repo.list_current(scope, query_prefix="b")
    assert [row.document.document_id for row in matching] == ["b"]
    assert end is None
    assert (await repo.read_revision(scope, "a", "import-a")).text == "A"
    assert await repo.current(other, "a") is None
    assert (await repo.source_view(scope, "a"))[2].revision == "import-a"
    assert [row.document.revision for row in await repo.history(scope, "a")] == [
        "import-a"
    ]
    corrected = await repo.save(
        scope,
        "b",
        sections=("Corrected B",),
        expected_revision="import-b",
        operation_id="correct-b",
        author_id="editor",
        reason="OCR correction",
    )
    assert (await repo.current(scope, "b")).document == corrected.document
    matching, _ = await repo.list_current(scope, query_prefix="b")
    assert [row.document for row in matching] == [corrected.document]
    assert (await repo.source_view(scope, "b"))[2].revision == "import-b"
    assert [row.document.revision for row in await repo.history(scope, "b")] == [
        corrected.document.revision,
        "import-b",
    ]

    await disposable_mongo.corpus_generation_members.update_one(
        {"_id": f"{generation_id}:a"},
        {"$set": {"disposition": "removed"}},
    )

    class LegacySource:
        async def read_current_many(self, _ids):
            return {"a": SourceRecord("a", "legacy-a", ("Resurrected",))}

    managed = CorpusService(
        repo, scope, LegacySource(), search=partial(search_current, repo)
    )
    assert await managed.read_current_many(("a",)) == {}
    assert await repo.current(scope, "a") is None


@pytest.mark.integration
@pytest.mark.asyncio
async def test_legacy_import_base_generation_correction_and_unchanged_refresh(
    disposable_mongo,
):
    repo = CorpusRepository(disposable_mongo)
    await repo.ensure_indexes()
    scope = CorpusScope("project", "corpus")
    source_key = "source-a"
    old = repo.candidate_row(
        scope,
        RevisionCandidate(
            document_id="a",
            sections=("Old",),
            revision="import-old",
            parent=None,
            author_id="import",
            reason="Imported source",
            origin="import",
            fingerprint="old",
        ),
    )
    await repo.revisions.insert_one({**old, "activated": True, "sequence": 1})
    await repo.heads.insert_one(
        {
            "_id": head_storage_key(scope, "a"),
            "project_id": scope.project_id,
            "corpus_id": scope.corpus_id,
            "document_id": "a",
            "original_revision": "import-old",
            "current_revision": "import-old",
            "upstream_revision": "import-old",
            "upstream_source_key": source_key,
            "pending_revision": None,
            "pending_parent": None,
            "sequence": 1,
        }
    )
    newer = repo.candidate_row(
        scope,
        RevisionCandidate(
            document_id="a",
            sections=("New",),
            revision="import-new",
            parent=DocumentRef.model_validate(old["document"]),
            author_id="import",
            reason="Imported source",
            origin="import",
            fingerprint="new",
        ),
    )
    await repo.revisions.insert_one(newer)
    await disposable_mongo.corpus_generation_members.insert_one(
        {
            "_id": "g1:a",
            "project_id": scope.project_id,
            "corpus_id": scope.corpus_id,
            "source_key": source_key,
            "generation_id": "g1",
            "document_id": "a",
            "revision": "import-new",
            "original_revision": "import-old",
            "disposition": "present",
            "row_locator": "page-1:a",
        }
    )
    await disposable_mongo.corpus_import_sources.insert_one(
        {
            "_id": source_key,
            "project_id": scope.project_id,
            "corpus_id": scope.corpus_id,
            "active_generation_id": "g1",
        }
    )
    await disposable_mongo.corpus_import_receipts.insert_one(
        {
            "_id": "g1",
            "project_id": scope.project_id,
            "corpus_id": scope.corpus_id,
            "source_key": source_key,
            "generation_id": "g1",
            "visibility_version": 2,
        }
    )
    await disposable_mongo.corpus_visibility.insert_one(
        {
            "_id": scope_key(scope),
            "project_id": scope.project_id,
            "corpus_id": scope.corpus_id,
            "version": 2,
        }
    )
    assert (await repo.current(scope, "a")).text == "New"
    assert [item.document.revision for item in await repo.history(scope, "a")] == [
        "import-new",
        "import-old",
    ]
    edited = await repo.save(
        scope,
        "a",
        sections=("Corrected",),
        expected_revision="import-new",
        operation_id="correct",
        author_id="editor",
        reason="OCR correction",
    )
    assert (await repo.current(scope, "a")).document == edited.document
    assert [item.document.revision for item in await repo.history(scope, "a")] == [
        edited.document.revision,
        "import-new",
        "import-old",
    ]
    await disposable_mongo.corpus_generation_members.insert_one(
        {
            "_id": "g2:a",
            "project_id": scope.project_id,
            "corpus_id": scope.corpus_id,
            "source_key": source_key,
            "generation_id": "g2",
            "document_id": "a",
            "revision": "import-new",
            "original_revision": "import-old",
            "disposition": "present",
            "row_locator": "page-2:a",
        }
    )
    await disposable_mongo.corpus_import_receipts.insert_one(
        {
            "_id": "g2",
            "project_id": scope.project_id,
            "corpus_id": scope.corpus_id,
            "source_key": source_key,
            "generation_id": "g2",
            "visibility_version": 4,
        }
    )
    await disposable_mongo.corpus_import_sources.update_one(
        {"_id": source_key},
        {"$set": {"active_generation_id": "g2"}},
    )
    await disposable_mongo.corpus_visibility.update_one(
        {"_id": scope_key(scope)},
        {"$set": {"version": 4}},
    )
    assert (await repo.current(scope, "a")).document == edited.document
    assert [item.document.revision for item in await repo.history(scope, "a")] == [
        edited.document.revision,
        "import-new",
        "import-old",
    ]
