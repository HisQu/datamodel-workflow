"""Indexed search admits only effective current corpus revisions."""

from __future__ import annotations

from datamodel_workflow.corpus.models import RevisionCandidate

from functools import partial

import pytest
from pymongo.errors import ExecutionTimeout

from datamodel_workflow.corpus.config import CorpusSearchPolicy
from datamodel_workflow.core.errors import InvalidRequest
from pydantic import ValidationError
from datamodel_workflow.corpus.models import CorpusScope
from datamodel_workflow.runtime.corpus.repository import CorpusRepository
from datamodel_workflow.corpus.service import CorpusService
from datamodel_workflow.runtime.corpus.search import search_current
from datamodel_workflow.corpus.models import CorpusUnavailable
from datamodel_workflow.corpus.sources import SourceRecord
from tests.support.corpus import corpus_client
from tests.support.corpus_imports import installed_scan_fixture

pytest_plugins = ("tests.support.mongo",)


def test_search_policy_normalizes_literal_terms_and_checks_bounds():
    policy = CorpusSearchPolicy()
    assert policy.normalized_query('"Anna-Marie" -petition') == "Anna Marie petition"
    assert policy.search_terms("Äbtissin petition") == ("Äbtissin", "petition")
    for query, code in (
        ("", "corpus.search.query_length"),
        ("---", "corpus.search.term_limit"),
        ("x " * 9, "corpus.search.term_limit"),
        ("x" * 201, "corpus.search.query_length"),
    ):
        with pytest.raises(InvalidRequest) as failure:
            policy.normalized_query(query)
        assert failure.value.code == code
    with pytest.raises(ValidationError) as failure:
        CorpusSearchPolicy(default_results=11, max_results=10)
    assert [(error["loc"], error["type"]) for error in failure.value.errors()] == [
        ((), "value_error")
    ]
    with pytest.raises(ValidationError) as failure:
        CorpusSearchPolicy(max_source_characters=50, max_total_discovered_characters=49)
    assert [(error["loc"], error["type"]) for error in failure.value.errors()] == [
        ((), "value_error")
    ]


@pytest.mark.asyncio
async def test_search_timeout_has_an_actionable_corpus_error():
    timeout = ExecutionTimeout("time limit", 50)

    class TimedOutCursor:
        def sort(self, *_):
            return self

        def limit(self, *_):
            return self

        def max_time_ms(self, *_):
            return self

        async def to_list(self, *_):
            raise timeout

    class TimedOutRevisions:
        def find(self, *_):
            return TimedOutCursor()

    class TimedOutRepository:
        revisions = TimedOutRevisions()

        async def visibility_version(self, *_):
            return 1

    with pytest.raises(CorpusUnavailable) as failure:
        await search_current(
            TimedOutRepository(),
            CorpusScope("project", "corpus"),
            "raven",
            limit=5,
            policy=CorpusSearchPolicy(),
        )
    assert failure.value.__cause__ is timeout


@pytest.mark.integration
@pytest.mark.asyncio
async def test_search_excludes_old_staged_and_other_corpus_revisions(disposable_mongo):
    repository = CorpusRepository(disposable_mongo)
    await repository.ensure_indexes()
    scope = CorpusScope("project", "corpus")
    other = CorpusScope("project", "other")
    old = await repository.bootstrap(
        scope, SourceRecord("old", "v1", ("Patron Alice",))
    )
    await repository.save(
        scope,
        "old",
        sections=("A corrected unrelated text",),
        expected_revision=old.document.revision,
        operation_id="fix-old",
        author_id="editor",
        reason="correction",
    )
    current = await repository.bootstrap(
        scope, SourceRecord("current", "v1", ("Patron Bob",))
    )
    await repository.bootstrap(other, SourceRecord("outside", "v1", ("Patron Carla",)))
    staged = repository.candidate_row(
        scope,
        RevisionCandidate(
            document_id="staged",
            sections=("Patron not published",),
            revision="staged-v1",
            parent=None,
            author_id="importer",
            reason="pending",
            origin="import",
            fingerprint="staged",
        ),
    )
    await repository.revisions.insert_one(staged)

    page = await CorpusService(
        repository, scope, search=partial(search_current, repository)
    ).search_current(
        "Patron",
        limit=5,
        policy=CorpusSearchPolicy(),
    )
    assert [hit.source.document for hit in page.hits] == [current.document]
    assert page.candidate_count == 1
    assert page.incomplete is False
    assert page.visibility_version == await repository.visibility_version(scope)
    assert page.hits[0].score > 0
    staged_only = await CorpusService(
        repository, scope, search=partial(search_current, repository)
    ).search_current(
        "published",
        limit=5,
        policy=CorpusSearchPolicy(),
    )
    assert not staged_only.hits and staged_only.candidate_count == 0
    assert not staged_only.incomplete


@pytest.mark.integration
@pytest.mark.asyncio
async def test_search_excludes_reviewed_absence_from_active_generation(
    disposable_mongo,
):
    corpus, imports, config, seal = await installed_scan_fixture(disposable_mongo)
    first = await seal(
        "search-original",
        [
            {"id": "a", "text": "raven present"},
            {"id": "b", "text": "raven absent later"},
        ],
    )
    await imports.activate(
        corpus.scope, "alice", first["import_id"], first["preview_sha256"]
    )
    missing = await seal("search-missing", [{"id": "a", "text": "raven present"}])
    async with corpus_client(disposable_mongo, config) as client:
        decision = await client.post(
            f"/api/corpus/imports/{missing['import_id']}/absence-decisions",
            headers={"x-owner": "alice", "x-level": "1"},
            json={
                "operation_id": "exclude-b",
                "document_id": "b",
                "action": "exclude",
                "reason": "Confirmed absent from current source",
                "expected_preview_sha256": missing["preview_sha256"],
            },
        )
        assert decision.status_code == 200, decision.text
        excluded = decision.json()
        activated = await client.post(
            f"/api/corpus/imports/{missing['import_id']}/activate",
            headers={"x-owner": "alice", "x-level": "1"},
            json={"expected_preview_sha256": excluded["preview_sha256"]},
        )
        assert activated.status_code == 200, activated.text
    page = await corpus.search_current("raven", limit=5, policy=CorpusSearchPolicy())
    assert [hit.source.document.document_id for hit in page.hits] == ["a"]
    assert page.candidate_count == 1 and not page.incomplete


@pytest.mark.integration
@pytest.mark.asyncio
async def test_search_retries_when_a_matching_source_is_published_during_resolution(
    disposable_mongo,
    monkeypatch,
):
    repository = CorpusRepository(disposable_mongo)
    writer = CorpusRepository(disposable_mongo)
    await repository.ensure_indexes()
    scope = CorpusScope("project", "corpus")
    await writer.bootstrap(scope, SourceRecord("first", "v1", ("raven first",)))
    resolve = repository.current_many_with_version
    resolutions = 0

    async def publish_during_first_resolution(selected_scope, identifiers):
        nonlocal resolutions
        resolutions += 1
        if resolutions == 1:
            await writer.bootstrap(
                scope, SourceRecord("second", "v1", ("raven second",))
            )
        return await resolve(selected_scope, identifiers)

    monkeypatch.setattr(
        repository, "current_many_with_version", publish_during_first_resolution
    )
    page = await CorpusService(
        repository, scope, search=partial(search_current, repository)
    ).search_current(
        "raven",
        limit=5,
        policy=CorpusSearchPolicy(),
    )
    assert resolutions == 2
    assert {hit.source.document.document_id for hit in page.hits} == {"first", "second"}
    assert page.candidate_count == 2 and not page.incomplete
    assert page.visibility_version == await writer.visibility_version(scope)


@pytest.mark.integration
@pytest.mark.asyncio
async def test_candidate_cap_and_output_limits_report_incomplete(disposable_mongo):
    repository = CorpusRepository(disposable_mongo)
    await repository.ensure_indexes()
    scope = CorpusScope("project", "corpus")
    service = CorpusService(
        repository, scope, search=partial(search_current, repository)
    )
    for identifier in ("a", "b", "c"):
        await repository.bootstrap(scope, SourceRecord(identifier, "v1", ("raven",)))
    capped = await service.search_current(
        "raven",
        limit=2,
        policy=CorpusSearchPolicy(candidate_cap=1),
    )
    assert capped.candidate_count == 1 and capped.candidate_cap == 1
    assert len(capped.hits) == 1 and capped.incomplete
    assert "candidate_cap" in capped.omission_reasons
    limited = await service.search_current(
        "raven", limit=1, policy=CorpusSearchPolicy()
    )
    assert len(limited.hits) == 1 and "result_limit" in limited.omission_reasons


@pytest.mark.integration
@pytest.mark.asyncio
async def test_full_source_and_emitted_segment_bounds_are_honest(disposable_mongo):
    repository = CorpusRepository(disposable_mongo)
    await repository.ensure_indexes()
    scope = CorpusScope("project", "corpus")
    service = CorpusService(
        repository, scope, search=partial(search_current, repository)
    )
    await repository.bootstrap(
        scope, SourceRecord("long", "v1", ("sparrow and many more words",))
    )
    oversized = await service.search_current(
        "sparrow",
        limit=5,
        policy=CorpusSearchPolicy(
            max_source_characters=10,
            max_total_discovered_characters=10,
        ),
    )
    assert not oversized.hits and oversized.omission_reasons == ("source_limit",)
    await repository.bootstrap(scope, SourceRecord("one", "v1", ("falcon", "")))
    await repository.bootstrap(scope, SourceRecord("two", "v1", ("falcon", "tail")))
    segments = await service.search_current(
        "falcon",
        limit=5,
        policy=CorpusSearchPolicy(max_segments_per_result=1),
    )
    assert [hit.source.document.document_id for hit in segments.hits] == ["one"]
    assert segments.omission_reasons == ("segment_limit",)
    await repository.bootstrap(scope, SourceRecord("raven-one", "v1", ("raven",)))
    await repository.bootstrap(scope, SourceRecord("raven-two", "v1", ("raven",)))
    total = await service.search_current(
        "raven",
        limit=5,
        policy=CorpusSearchPolicy(
            max_source_characters=6,
            max_total_discovered_characters=7,
        ),
    )
    assert len(total.hits) == 1 and total.omission_reasons == ("total_limit",)
