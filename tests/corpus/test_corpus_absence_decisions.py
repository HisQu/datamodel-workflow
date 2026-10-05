"""Reviewed missing-row decisions for sealed installed-source scans."""

from __future__ import annotations

from datamodel_workflow.corpus.imports.commands import AbsenceDecisionCommand
from datamodel_workflow.corpus.imports.corpus_import_review import (
    absence_review_is_stale,
)
from datamodel_workflow.core.text_references import DocumentRef, document_reference

import asyncio

import pytest

from datamodel_workflow.corpus.models import SourceConflict
from tests.support.corpus import corpus_client
from tests.support.corpus_imports import installed_scan_fixture

pytest_plugins = ("tests.support.mongo",)
EDITOR = {"x-owner": "alice", "x-level": "1"}
DOCUMENT = document_reference(
    project_id="fictional-project",
    corpus_id="fictional-corpus",
    document_id="missing-document",
    revision="same-revision",
    text="Fictional source evidence",
)


@pytest.mark.parametrize(
    ("reviewed", "current", "stale"),
    [
        (None, None, False),
        (DOCUMENT, DOCUMENT, False),
        (DOCUMENT, None, True),
        (None, DOCUMENT, True),
        (DOCUMENT, DOCUMENT.model_copy(update={"text_sha256": "0" * 64}), True),
        (DOCUMENT, DOCUMENT.model_copy(update={"corpus_id": "another-corpus"}), True),
    ],
)
def test_absence_review_binds_the_complete_document_reference(
    reviewed: DocumentRef | None, current: DocumentRef | None, stale: bool
) -> None:
    decision = {"reviewed_document": reviewed.model_dump() if reviewed else None}
    assert absence_review_is_stale(decision, current) is stale
    assert not absence_review_is_stale(None, current)


@pytest.mark.integration
@pytest.mark.asyncio
async def test_sealed_scan_keep_then_exclude_preserves_evidence_and_rejects_stale(
    disposable_mongo,
):
    corpus, imports, config, seal = await installed_scan_fixture(disposable_mongo)
    scope = corpus.scope
    original = await seal(
        "original", [{"id": "a", "text": "A"}, {"id": "b", "text": "B"}]
    )
    await imports.activate(
        scope, "alice", original["import_id"], original["preview_sha256"]
    )
    pinned = (await corpus.repository.current(scope, "b")).document.revision
    await corpus.repository.save(
        scope,
        "b",
        sections=("B corrected",),
        expected_revision=pinned,
        operation_id="local-fix",
        author_id="alice",
        reason="transcription",
    )
    missing = await seal("missing", [{"id": "a", "text": "A"}])
    assert missing["counts"]["unresolved_removal"] == 1
    comparison = await imports.record(scope, "alice", missing["import_id"], "b")
    assert comparison["proposed"] is None
    assert comparison["base"]["sections"] == ["B"]
    assert comparison["current"]["sections"] == ["B corrected"]
    page_refs = await disposable_mongo.corpus_import_page_refs.find(
        {
            "generation_id": missing["import_id"],
        }
    ).to_list(10)
    assert page_refs and all(isinstance(ref["ordinal"], int) for ref in page_refs)
    route = f"/api/corpus/imports/{missing['import_id']}/absence-decisions"
    keep_body = {
        "operation_id": "keep-b",
        "document_id": "b",
        "action": "keep",
        "reason": "Retain the verified prior record",
        "expected_preview_sha256": missing["preview_sha256"],
    }
    async with corpus_client(disposable_mongo, config) as client:
        assert (
            await client.post(
                route, headers={"x-owner": "reader", "x-level": "0"}, json=keep_body
            )
        ).status_code == 403
        assert (
            await client.post(
                route, headers={"x-owner": "bob", "x-level": "1"}, json=keep_body
            )
        ).status_code == 404
        kept_response = await client.post(route, headers=EDITOR, json=keep_body)
        assert kept_response.status_code == 200, kept_response.text
        kept = kept_response.json()
        assert kept["counts"] == {
            "unresolved_removal": 0,
            "kept_absent": 1,
            "excluded_absent": 0,
        }
        assert kept["row"]["status"] == "kept_absent"
        assert kept["decision"]["actor_id"] == "alice"
        assert (await client.post(route, headers=EDITOR, json=keep_body)).json() == kept
        assert await disposable_mongo.corpus_import_page_refs.count_documents(
            {
                "generation_id": missing["import_id"],
            }
        ) == len(page_refs)
        assert (
            await disposable_mongo.corpus_import_decisions.count_documents(
                {
                    "generation_id": missing["import_id"],
                }
            )
            == 1
        )
        reused = await client.post(
            route, headers=EDITOR, json={**keep_body, "reason": "Different"}
        )
        assert reused.status_code == 422
        assert reused.json()["detail"]["code"] == "corpus.absence.operation_reuse"
        assert (
            await client.post(
                route,
                headers=EDITOR,
                json={
                    **keep_body,
                    "operation_id": "stale-keep",
                },
            )
        ).status_code == 409
        fresh = (
            await client.get(
                f"/api/corpus/imports/{missing['import_id']}", headers=EDITOR
            )
        ).json()
        assert fresh["preview_sha256"] == kept["preview_sha256"]
        assert fresh["counts"]["unresolved_removal"] == 0
        assert (
            await client.post(
                f"/api/corpus/imports/{missing['import_id']}/activate",
                headers=EDITOR,
                json={
                    "expected_preview_sha256": missing["preview_sha256"],
                },
            )
        ).status_code == 409
        reviewed_revision = kept["decision"]["reviewed_document"]["revision"]
        assert reviewed_revision == comparison["current"]["document"]["revision"]
        await corpus.repository.save(
            scope,
            "b",
            sections=("B corrected again",),
            expected_revision=reviewed_revision,
            operation_id="local-fix-again",
            author_id="alice",
            reason="second transcription",
        )
        stale = (
            await client.get(
                f"/api/corpus/imports/{missing['import_id']}", headers=EDITOR
            )
        ).json()
        assert stale["counts"]["conflict"] == 1
        assert stale["rows"][-1]["status"] == "conflict"
        assert (
            stale["rows"][-1]["absence_decision"]["reviewed_document"]["revision"]
            == reviewed_revision
        )
        assert (
            await client.post(
                f"/api/corpus/imports/{missing['import_id']}/activate",
                headers=EDITOR,
                json={
                    "expected_preview_sha256": stale["preview_sha256"],
                },
            )
        ).status_code == 409
        reviewed_again = await client.post(
            route,
            headers=EDITOR,
            json={
                **keep_body,
                "operation_id": "review-new-correction",
                "expected_preview_sha256": stale["preview_sha256"],
            },
        )
        assert reviewed_again.status_code == 200, reviewed_again.text
        revised = reviewed_again.json()
        assert revised["conflict_delta"] == -1
        assert revised["decision"]["reviewed_document"]["revision"] != reviewed_revision
        activated = await client.post(
            f"/api/corpus/imports/{missing['import_id']}/activate",
            headers=EDITOR,
            json={
                "expected_preview_sha256": revised["preview_sha256"],
            },
        )
        assert activated.status_code == 200, activated.text
        assert (await corpus.repository.current(scope, "b")).text == "B corrected again"

        next_missing = await seal("missing-again", [{"id": "a", "text": "A"}])
        exclude_route = (
            f"/api/corpus/imports/{next_missing['import_id']}/absence-decisions"
        )
        exclude = await client.post(
            exclude_route,
            headers=EDITOR,
            json={
                "operation_id": "exclude-b",
                "document_id": "b",
                "action": "exclude",
                "reason": "Confirmed absent from the current source",
                "expected_preview_sha256": next_missing["preview_sha256"],
            },
        )
        assert exclude.status_code == 200, exclude.text
        excluded = exclude.json()
        assert excluded["counts"] == {
            "unresolved_removal": 0,
            "kept_absent": 0,
            "excluded_absent": 1,
        }
        assert excluded["row"]["status"] == "excluded_absent"
        assert (
            await client.post(
                f"/api/corpus/imports/{next_missing['import_id']}/activate",
                headers=EDITOR,
                json={
                    "expected_preview_sha256": excluded["preview_sha256"],
                },
            )
        ).status_code == 200
        assert await corpus.repository.current(scope, "b") is None
        assert (await corpus.repository.read_revision(scope, "b", pinned)).text == "B"
        historical = await imports.record(
            scope, "alice", next_missing["import_id"], "b"
        )
        assert historical["base"]["sections"] == ["B"]
        assert historical["current"] is None
        assert (
            await client.post(
                exclude_route,
                headers=EDITOR,
                json={
                    "operation_id": "after-activation",
                    "document_id": "b",
                    "action": "keep",
                    "reason": "Too late",
                    "expected_preview_sha256": excluded["preview_sha256"],
                },
            )
        ).status_code == 409
        assert (
            await client.post(
                exclude_route,
                headers=EDITOR,
                json={
                    "operation_id": "exclude-b",
                    "document_id": "b",
                    "action": "exclude",
                    "reason": "Confirmed absent from the current source",
                    "expected_preview_sha256": next_missing["preview_sha256"],
                },
            )
        ).json() == excluded


@pytest.mark.integration
@pytest.mark.asyncio
async def test_absence_reversal_fences_activation_and_decision_does_not_scan_members(
    disposable_mongo,
    monkeypatch,
):
    corpus, imports, _, seal = await installed_scan_fixture(disposable_mongo)
    scope = corpus.scope
    old = await seal("many", [{"id": f"d{i:03d}", "text": str(i)} for i in range(102)])
    await imports.activate(scope, "alice", old["import_id"], old["preview_sha256"])
    fresh = await seal(
        "fewer", [{"id": f"d{i:03d}", "text": str(i)} for i in range(101)]
    )
    assert fresh["rows_next_after"] == "d099"
    later = await imports.rows(
        scope,
        "alice",
        fresh["import_id"],
        expected_preview_sha256=fresh["preview_sha256"],
        after_id="d099",
    )
    assert later["items"][-1]["status"] == "unresolved_removal"

    async def no_pages(*args, **kwargs):
        raise AssertionError("a decision must not scan page observations")

    with monkeypatch.context() as patch:
        patch.setattr(imports.journal, "pages", no_pages)
        kept = await imports.decide_absence(
            scope,
            "alice",
            fresh["import_id"],
            AbsenceDecisionCommand(
                operation_id="keep-last",
                document_id="d101",
                action="keep",
                reason="Retain",
                expected_preview_sha256=fresh["preview_sha256"],
            ),
        )
    assert kept["counts"]["unresolved_removal"] == 0
    with pytest.raises(SourceConflict) as failure:
        await imports.rows(
            scope,
            "alice",
            fresh["import_id"],
            expected_preview_sha256=fresh["preview_sha256"],
            after_id="d099",
        )
    assert failure.value.current is None and failure.value.candidate is None

    reviewed = asyncio.Event()
    resume = asyncio.Event()
    original_review = imports.reviewer.review_generation

    async def held_review(manifest):
        result = await original_review(manifest)
        reviewed.set()
        await resume.wait()
        return result

    with monkeypatch.context() as patch:
        patch.setattr(imports.reviewer, "review_generation", held_review)
        activating = asyncio.create_task(
            imports.activate(
                scope,
                "alice",
                fresh["import_id"],
                kept["preview_sha256"],
            )
        )
        await asyncio.wait_for(reviewed.wait(), 10)
        excluded = await imports.decide_absence(
            scope,
            "alice",
            fresh["import_id"],
            AbsenceDecisionCommand(
                operation_id="reverse-last",
                document_id="d101",
                action="exclude",
                reason="Confirmed absent",
                expected_preview_sha256=kept["preview_sha256"],
            ),
        )
        assert excluded["counts"] == {
            "unresolved_removal": 0,
            "kept_absent": 0,
            "excluded_absent": 1,
        }
        resume.set()
        with pytest.raises(SourceConflict) as failure:
            await activating
        assert failure.value.current is None and failure.value.candidate is None
    assert (await corpus.repository.current(scope, "d101")).text == "101"
    await imports.activate(
        scope, "alice", fresh["import_id"], excluded["preview_sha256"]
    )
    assert await corpus.repository.current(scope, "d101") is None
    page = await imports.rows(
        scope,
        "alice",
        fresh["import_id"],
        expected_preview_sha256=excluded["preview_sha256"],
        after_id="d099",
    )
    assert page["items"][-1]["status"] == "excluded_absent"
    assert page["items"][-1]["current_revision"] is None
