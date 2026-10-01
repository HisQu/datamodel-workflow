"""Exact, reviewed segmentation over the existing source revision authority."""

from __future__ import annotations

from datamodel_workflow.corpus.models import RevisionCandidate

from datetime import UTC, datetime
from dataclasses import replace

import pytest

from datamodel_workflow.core.content_hash import utf8_sha256
from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest
from datamodel_workflow.corpus.config import CorpusPolicy
from datamodel_workflow.corpus.derivatives import segment_lines
from datamodel_workflow.corpus.models import CorpusScope, SourceRevision
from datamodel_workflow.runtime.corpus.repository import CorpusRepository
from datamodel_workflow.projects.config import ProjectConfig
from datamodel_workflow.corpus.sources import SourceRecord
from datamodel_workflow.runtime.corpus.sources import installed_corpus_source
from datamodel_workflow.core.text_references import document_reference, segment_text
from tests.support.corpus import corpus_client

pytest_plugins = ("tests.support.mongo",)


def _source(*sections: str) -> SourceRevision:
    text = "\n".join(sections)
    ref = document_reference(
        project_id="p", corpus_id="c", document_id="d", revision="r1", text=text
    )
    return SourceRevision(ref, sections, None, "a", "original", datetime.now(UTC))


def test_lines_recipe_keeps_exact_unicode_crlf_and_inserted_section_boundaries():
    source = _source("A😀\r\n\r\né", " Ω\rZ")
    first = segment_lines(source, "transcription", max_segments=10)
    second = segment_lines(source, "index", max_segments=10)
    assert first.revision == second.revision  # name is not part of computation
    assert [
        (part.reference.start, part.reference.end, part.text) for part in first.segments
    ] == [
        (0, 2, "A😀"),
        (6, 8, "é"),
        (9, 11, " Ω"),
        (12, 13, "Z"),
    ]
    for part in first.segments:
        assert segment_text(part.reference, source.text) == part.text
        assert part.text_sha256 == utf8_sha256(part.text)
    assert first.source.text_sha256 == utf8_sha256(source.text)
    with pytest.raises(InvalidRequest) as failure:
        segment_lines(source, "short", max_segments=2)
    assert failure.value.code == "corpus.segmentation.segment_limit"


@pytest.mark.integration
@pytest.mark.asyncio
async def test_reviewed_derivative_preview_save_replay_stale_and_access(
    disposable_mongo,
):
    config = ProjectConfig(
        project_id="demo",
        corpus_id="archive",
        corpus_adapter="versioned",
        corpus_policy=CorpusPolicy(
            read_user_ids=("editor", "reader"), edit_user_ids=("editor",)
        ),
    )
    service = installed_corpus_source(config, disposable_mongo)
    await service.repository.ensure_indexes()
    editor = {"x-owner": "editor", "x-level": "1"}
    body = {
        "document_id": "d",
        "expected_revision": "",
        "name": "lineation/main",
        "recipe_kind": "lines",
        "recipe_version": "1",
    }
    async with corpus_client(disposable_mongo, config) as client:
        created = await client.post(
            "/api/corpus/revisions",
            headers=editor,
            json={
                "document_id": "d",
                "expected_revision": None,
                "operation_id": "create",
                "sections": ["A😀\r\nB", "C"],
                "reason": "capture",
            },
        )
        assert created.status_code == 201, created.text
        original = created.json()["current"]
        assert created.json()["derivative_recipes"][0]["kind"] == "lines"
        source = await client.get("/api/corpus/source", params={"document_id": "d"})
        assert source.status_code == 200, source.text
        assert (
            source.json()["derivative_recipes"] == created.json()["derivative_recipes"]
        )
        body["expected_revision"] = original["revision"]
        forbidden = await client.post("/api/corpus/derivatives/preview", json=body)
        assert forbidden.status_code == 403
        preview = await client.post(
            "/api/corpus/derivatives/preview", headers=editor, json=body
        )
        assert preview.status_code == 200, preview.text
        proposal = preview.json()["proposal"]
        assert proposal["source"] == original
        assert [item["text"] for item in proposal["segments"]] == ["A😀", "B", "C"]
        assert [item["reference"]["start"] for item in proposal["segments"]] == [
            0,
            4,
            6,
        ]
        assert await service.repository.current(
            service.scope, "d"
        ) == await service.current("d")
        assert (
            await client.get(
                "/api/corpus/derivatives",
                params={
                    "document_id": "d",
                },
            )
        ).json()["items"] == []

        request = {**body, "reason": "Reviewed line boundaries"}
        saved = await client.post(
            "/api/corpus/derivatives", headers=editor, json=request
        )
        assert saved.status_code == 201, saved.text
        derivative = saved.json()["derivative"]
        assert derivative["revision"] == proposal["revision"]
        assert derivative["reviewed_by"] == "editor"
        assert saved.json()["current_source"] is True
        assert (
            await client.get(
                "/api/corpus/source",
                params={
                    "document_id": "d",
                },
            )
        ).json()["current"] == original
        replay = await client.post(
            "/api/corpus/derivatives",
            headers=editor,
            json={**request, "reason": "later duplicate review"},
        )
        assert replay.status_code == 201
        assert replay.json()["derivative"] == derivative

        changed = await client.post(
            "/api/corpus/revisions",
            headers=editor,
            json={
                "document_id": "d",
                "expected_revision": original["revision"],
                "operation_id": "edit",
                "sections": ["new text"],
                "reason": "correction",
            },
        )
        assert changed.status_code == 201, changed.text
        stale = await client.post(
            "/api/corpus/derivatives/preview", headers=editor, json=body
        )
        assert stale.status_code == 409
        stale_save = await client.post(
            "/api/corpus/derivatives",
            headers=editor,
            json={**request, "name": "fresh review"},
        )
        assert stale_save.status_code == 409
        replay_after_correction = await client.post(
            "/api/corpus/derivatives", headers=editor, json=request
        )
        assert replay_after_correction.status_code == 201
        assert replay_after_correction.json()["derivative"] == derivative
        assert replay_after_correction.json()["current_source"] is False
        historical = await client.get(
            "/api/corpus/derivative",
            params={
                "document_id": "d",
                "name": "lineation/main",
                "revision": derivative["revision"],
            },
        )
        assert historical.status_code == 200, historical.text
        assert historical.json()["current_source"] is False
        assert historical.json()["derivative"]["segments"] == derivative["segments"]
        listing = await client.get(
            "/api/corpus/derivatives", params={"document_id": "d"}
        )
        assert listing.status_code == 200
        assert (
            listing.json()["items"][0]["derivative"]["revision"]
            == derivative["revision"]
        )
        assert listing.json()["items"][0]["derivative"]["segment_count"] == 3
        assert "segments" not in listing.json()["items"][0]["derivative"]
        assert listing.json()["items"][0]["current_source"] is False
        new_request = {
            **request,
            "expected_revision": changed.json()["current"]["revision"],
        }
        current = await client.post(
            "/api/corpus/derivatives", headers=editor, json=new_request
        )
        assert current.status_code == 201, current.text
        assert current.json()["derivative"]["revision"] != derivative["revision"]
        assert current.json()["current_source"] is True
        listing = await client.get(
            "/api/corpus/derivatives", params={"document_id": "d"}
        )
        assert len(listing.json()["items"]) == 2
        assert {item["current_source"] for item in listing.json()["items"]} == {
            True,
            False,
        }
        first_page = await client.get(
            "/api/corpus/derivatives",
            params={
                "document_id": "d",
                "limit": 1,
            },
        )
        assert len(first_page.json()["items"]) == 1
        assert first_page.json()["next_before"]
        second_page = await client.get(
            "/api/corpus/derivatives",
            params={
                "document_id": "d",
                "limit": 1,
                "before": first_page.json()["next_before"],
            },
        )
        assert len(second_page.json()["items"]) == 1
        assert second_page.json()["next_before"] is None
        assert first_page.json()["items"][0] != second_page.json()["items"][0]
        stranger = await client.get(
            "/api/corpus/derivatives",
            headers={
                "x-owner": "stranger",
            },
            params={"document_id": "d"},
        )
        assert stranger.status_code == 403
        other = await client.get(
            "/api/corpus/derivatives",
            params={
                "document_id": "other",
            },
        )
        assert other.status_code == 404

    second_scope = ProjectConfig(
        project_id="other",
        corpus_id="archive",
        corpus_adapter="versioned",
        corpus_policy=config.corpus_policy,
    )
    async with corpus_client(disposable_mongo, second_scope) as client:
        created = await client.post(
            "/api/corpus/revisions",
            headers=editor,
            json={
                "document_id": "d",
                "expected_revision": None,
                "operation_id": "create",
                "sections": ["other"],
                "reason": "capture",
            },
        )
        assert created.status_code == 201
        scoped = await client.get(
            "/api/corpus/derivatives", params={"document_id": "d"}
        )
        assert scoped.status_code == 200 and scoped.json()["items"] == []


@pytest.mark.integration
@pytest.mark.asyncio
async def test_store_rejects_forged_proposal_before_persistence_and_lists_without_parent_io(
    disposable_mongo,
    monkeypatch,
):
    repo = CorpusRepository(disposable_mongo)
    await repo.ensure_indexes()
    scope = CorpusScope("project", "corpus")
    source = await repo.bootstrap(scope, SourceRecord("d", "base", ("A\r\nB",)))
    proposal = segment_lines(source, "lines", max_segments=repo.max_sections)
    forged = replace(
        proposal,
        segments=(
            replace(proposal.segments[0], text="tampered"),
            *proposal.segments[1:],
        ),
    )
    with pytest.raises(IntegrityViolation) as failure:
        await repo.derivatives.save(
            scope, forged, reviewed_by="editor", review_reason="review"
        )
    assert failure.value.code == "integrity_violation"
    assert await disposable_mongo.corpus_derivatives.count_documents({}) == 0
    saved = await repo.derivatives.save(
        scope, proposal, reviewed_by="editor", review_reason="review"
    )

    async def forbidden_parent_read(*_args, **_kwargs):
        raise AssertionError("history list must not reconstruct the parent")

    monkeypatch.setattr(repo, "read_revision", forbidden_parent_read)
    summaries, next_before = await repo.derivatives.list(scope, "d")
    assert next_before is None
    assert summaries[0].revision == saved.revision
    assert summaries[0].segment_count == len(saved.segments)


@pytest.mark.integration
@pytest.mark.asyncio
async def test_imported_derivative_remains_readable_after_membership_removal(
    disposable_mongo,
):
    config = ProjectConfig(
        project_id="project",
        corpus_id="corpus",
        corpus_adapter="versioned",
        corpus_policy=CorpusPolicy(
            read_user_ids=("editor", "reader"), edit_user_ids=("editor",)
        ),
    )
    service = installed_corpus_source(config, disposable_mongo)
    repo = service.repository
    await repo.ensure_indexes()
    scope = service.scope
    source_key = "source-a"
    original = repo.candidate_row(
        scope,
        RevisionCandidate(
            document_id="d",
            sections=("Old\r\ntext",),
            revision="import-base",
            parent=None,
            author_id="import",
            reason="Imported source",
            origin="import",
            fingerprint="base",
        ),
    )
    await repo.revisions.insert_one(original)
    await disposable_mongo.corpus_generation_members.insert_one(
        {
            "_id": "g1:d",
            "project_id": scope.project_id,
            "corpus_id": scope.corpus_id,
            "source_key": source_key,
            "generation_id": "g1",
            "document_id": "d",
            "revision": "import-base",
            "original_revision": "import-base",
            "disposition": "present",
            "row_locator": "d",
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
            "visibility_version": 1,
        }
    )
    editor = {"x-owner": "editor", "x-level": "1"}
    async with corpus_client(disposable_mongo, config) as client:
        reviewed = await client.post(
            "/api/corpus/derivatives",
            headers=editor,
            json={
                "document_id": "d",
                "expected_revision": "import-base",
                "name": "lineation",
                "recipe_kind": "lines",
                "recipe_version": "1",
                "reason": "reviewed",
            },
        )
        assert reviewed.status_code == 201, reviewed.text
        revision = reviewed.json()["derivative"]["revision"]
        await disposable_mongo.corpus_generation_members.insert_one(
            {
                "_id": "g2:d",
                "project_id": scope.project_id,
                "corpus_id": scope.corpus_id,
                "source_key": source_key,
                "generation_id": "g2",
                "document_id": "d",
                "revision": "import-base",
                "original_revision": "import-base",
                "disposition": "removed",
                "row_locator": "d",
            }
        )
        await disposable_mongo.corpus_import_receipts.insert_one(
            {
                "_id": "g2",
                "project_id": scope.project_id,
                "corpus_id": scope.corpus_id,
                "source_key": source_key,
                "generation_id": "g2",
                "visibility_version": 3,
            }
        )
        await disposable_mongo.corpus_import_sources.update_one(
            {"_id": source_key},
            {"$set": {"active_generation_id": "g2"}},
        )
        assert (
            await client.get(
                "/api/corpus/source",
                params={
                    "document_id": "d",
                },
            )
        ).status_code == 404
        listing = await client.get(
            "/api/corpus/derivatives", params={"document_id": "d"}
        )
        assert listing.status_code == 200, listing.text
        assert listing.json()["items"][0]["current_source"] is False
        detail = await client.get(
            "/api/corpus/derivative",
            params={
                "document_id": "d",
                "name": "lineation",
                "revision": revision,
            },
        )
        assert detail.status_code == 200, detail.text
        assert detail.json()["current_source"] is False
        assert [part["text"] for part in detail.json()["derivative"]["segments"]] == [
            "Old",
            "text",
        ]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_forged_derivative_row_cannot_expose_another_corpus_parent(
    disposable_mongo,
):
    repo = CorpusRepository(disposable_mongo)
    await repo.ensure_indexes()
    public = CorpusScope("public", "archive")
    private = CorpusScope("private", "archive")
    secret = await repo.bootstrap(private, SourceRecord("d", "base", ("private text",)))
    proposal = segment_lines(secret, "lines", max_segments=repo.max_sections)
    await repo.derivatives.records.insert_one(
        {
            "_id": repo.derivatives._key(public, "d", proposal.name, proposal.revision),
            "project_id": public.project_id,
            "corpus_id": public.corpus_id,
            "document_id": "d",
            "name": proposal.name,
            "revision": proposal.revision,
            "source": secret.document.model_dump(),
            "recipe_kind": proposal.recipe_kind,
            "recipe_version": proposal.recipe_version,
            "segment_count": len(proposal.segments),
            "segments": [
                {
                    "reference": part.reference.model_dump(),
                    "text_sha256": part.text_sha256,
                }
                for part in proposal.segments
            ],
            "reviewed_by": "editor",
            "review_reason": "review",
            "reviewed_at": datetime.now(UTC),
        }
    )
    with pytest.raises(IntegrityViolation) as failure:
        await repo.derivatives.read(public, "d", proposal.name, proposal.revision)
    assert failure.value.code == "integrity_violation"
    with pytest.raises(IntegrityViolation) as failure:
        await repo.derivatives.list(public, "d")
    assert failure.value.code == "integrity_violation"


def test_lines_recipe_rejects_corrupt_frozen_source_identity():
    source = _source("exact")
    corrupt = replace(source, sections=("changed",))
    with pytest.raises(IntegrityViolation) as failure:
        segment_lines(corrupt, "lines", max_segments=1)
    assert failure.value.code == "integrity_violation"
    proposal = segment_lines(source, "lines", max_segments=1)
    assert proposal.source == source.document
    assert [segment.text for segment in proposal.segments] == ["exact"]
