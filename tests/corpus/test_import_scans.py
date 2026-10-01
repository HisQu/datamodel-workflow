"""Durable installed-source scans against disposable Mongo, without upstream I/O."""

from __future__ import annotations

from datetime import timedelta

from functools import partial

import pytest
from datamodel_workflow.core.errors import InvalidRequest, ResourceNotFound

from datamodel_workflow.corpus.imports.config import MongoConnection
from datamodel_workflow.corpus.imports.inputs import ImportLimits
from datamodel_workflow.corpus.imports.readers import (
    MongoReadResult,
    MongoSourceDescriptor,
)
from datamodel_workflow.runtime.corpus.imports.scan import ScanService
from datamodel_workflow.runtime.corpus.imports.service import ImportService
from datamodel_workflow.corpus.models import CorpusScope, SourceConflict
from datamodel_workflow.runtime.corpus.repository import CorpusRepository
from datamodel_workflow.corpus.revision_encoding import corpus_timestamp
from datamodel_workflow.corpus.service import CorpusService
from datamodel_workflow.runtime.corpus.search import search_current
from tests.support.corpus_imports import _input

pytest_plugins = ("tests.support.mongo",)

SCOPE = CorpusScope("project", "corpus")


def _connection(*, max_records: int = 2) -> MongoConnection:
    _, recipe, _ = _input([{"id": "a", "text": "A"}])
    return MongoConnection(
        source_id="installed",
        database="archive",
        collection="records",
        recipe=recipe,
        limits=ImportLimits(max_records=max_records),
        max_time_ms=1000,
        label="Installed",
        uri_env="CORPUS_SOURCE_TEST",
    )


def _result(rows: list[dict[str, str]], next_after: str | None) -> MongoReadResult:
    if rows:
        raw, _, parsed = _input(rows)
        records = parsed.records
    else:
        raw, records = b"[]", ()
    return MongoReadResult(
        raw,
        records,
        next_after,
        MongoSourceDescriptor("installed", "archive", "records"),
    )


async def _setup(database, reader, *, connection=None, scope=SCOPE):
    repository = CorpusRepository(database)
    imports = ImportService(repository, ImportLimits(max_records=2))
    scans = ScanService(
        imports, connections=(connection or _connection(),), reader=reader
    )
    await scans.ensure_indexes()
    return (
        CorpusService(repository, scope, search=partial(search_current, repository)),
        imports,
        scans,
    )


async def _claim(scans: ScanService, scope=SCOPE, *, after_seconds: int = 0):
    claim = await scans.claim_next(
        scope,
        now=corpus_timestamp() + timedelta(seconds=after_seconds),
        lease_seconds=120,
    )
    assert claim is not None
    return claim


@pytest.mark.integration
@pytest.mark.asyncio
async def test_two_pages_seal_without_publication_then_activate_once(disposable_mongo):
    calls = []

    async def reader(_connection, after_id):
        calls.append(after_id)
        return (
            _result([{"id": "a", "text": "A"}, {"id": "b", "text": "B"}], "b")
            if after_id is None
            else _result([{"id": "c", "text": "C"}], None)
        )

    corpus, imports, scans = await _setup(disposable_mongo, reader)
    started = await scans.start(SCOPE, "owner", "whole-scan", "installed")
    assert started["observed_scan"] is True
    assert started["page_count"] == 0
    first = await scans.step(corpus, await _claim(scans))
    assert first["status"] == "running" and first["next_after"] == "b"
    terminal = await scans.step(corpus, await _claim(scans))
    assert terminal["status"] == "terminal" and terminal["page_count"] == 2
    assert calls == [None, "b"]
    assert await corpus.repository.current_many(SCOPE, ("a", "b", "c")) == {}
    sealed = await scans.seal(SCOPE, "owner", started["scan_id"])
    assert sealed["counts"]["added"] == 3
    assert (await scans.status(SCOPE, "owner", started["scan_id"]))[
        "generation_import_id"
    ] == started["scan_id"]
    assert await corpus.repository.current_many(SCOPE, ("a", "b", "c")) == {}
    activated = await imports.activate(
        SCOPE, "owner", sealed["import_id"], sealed["preview_sha256"]
    )
    assert activated["state"] == "activated"
    assert set(await corpus.repository.current_many(SCOPE, ("a", "b", "c"))) == {
        "a",
        "b",
        "c",
    }


@pytest.mark.integration
@pytest.mark.asyncio
async def test_empty_terminal_is_durable_and_zero_page_generation_is_reviewable(
    disposable_mongo,
):
    reads = 0

    async def reader(_connection, _after_id):
        nonlocal reads
        reads += 1
        return _result([], None)

    corpus, imports, scans = await _setup(disposable_mongo, reader)
    started = await scans.start(SCOPE, "owner", "empty-scan", "installed")
    await scans.step(corpus, await _claim(scans))
    marker = await imports.journal.observation(
        await imports.reviewer.manifest(SCOPE, "owner", started["scan_id"]),
        0,
    )
    assert marker is not None and "terminal_after_id" in marker
    assert reads == 1
    sealed = await scans.seal(SCOPE, "owner", started["scan_id"])
    assert sealed["counts"] == {
        "added": 0,
        "changed": 0,
        "unchanged": 0,
        "conflict": 0,
        "unresolved_removal": 0,
        "kept_absent": 0,
        "excluded_absent": 0,
    }
    assert sealed["rows"] == [] and sealed["activation_ready"] is True
    assert (await scans.seal(SCOPE, "owner", started["scan_id"]))[
        "preview_sha256"
    ] == sealed["preview_sha256"]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_empty_terminal_after_continuation_seals_observed_pages(disposable_mongo):
    async def reader(_connection, after_id):
        return (
            _result([{"id": "a", "text": "A"}], "a")
            if after_id is None
            else _result([], None)
        )

    corpus, imports, scans = await _setup(disposable_mongo, reader)
    started = await scans.start(SCOPE, "owner", "vanished-last-row", "installed")
    await scans.step(corpus, await _claim(scans))
    terminal = await scans.step(corpus, await _claim(scans))
    assert terminal["page_count"] == 1 and terminal["status"] == "terminal"
    marker = await imports.journal.observation(
        await imports.reviewer.manifest(SCOPE, "owner", started["scan_id"]),
        1,
    )
    assert marker is not None and marker["terminal_after_id"] == "a"
    sealed = await scans.seal(SCOPE, "owner", started["scan_id"])
    assert sealed["counts"]["added"] == 1


@pytest.mark.integration
@pytest.mark.asyncio
async def test_empty_refresh_retains_absent_prior_member_and_blocks_activation(
    disposable_mongo,
):
    async def one(_connection, _after_id):
        return _result([{"id": "a", "text": "A"}], None)

    corpus, imports, scans = await _setup(disposable_mongo, one)
    first = await scans.start(SCOPE, "owner", "first-scan", "installed")
    await scans.step(corpus, await _claim(scans))
    initial = await scans.seal(SCOPE, "owner", first["scan_id"])
    await imports.activate(
        SCOPE, "owner", initial["import_id"], initial["preview_sha256"]
    )

    async def empty(_connection, _after_id):
        return _result([], None)

    refresh_scans = ScanService(imports, connections=(_connection(),), reader=empty)
    refresh = await refresh_scans.start(SCOPE, "owner", "empty-refresh", "installed")
    await refresh_scans.step(corpus, await _claim(refresh_scans))
    preview = await refresh_scans.seal(SCOPE, "owner", refresh["scan_id"])
    assert preview["counts"]["unresolved_removal"] == 1
    assert preview["rows"][0]["status"] == "unresolved_removal"
    with pytest.raises(SourceConflict) as failure:
        await imports.activate(
            SCOPE, "owner", preview["import_id"], preview["preview_sha256"]
        )
    assert failure.value.current is None and failure.value.candidate is None
    assert (await corpus.repository.current(SCOPE, "a")).text == "A"


@pytest.mark.integration
@pytest.mark.asyncio
async def test_capture_crash_replays_staged_page_before_source_reread(
    disposable_mongo, monkeypatch
):
    injected_failure = RuntimeError("crash after capture")
    reads = 0

    async def reader(_connection, _after_id):
        nonlocal reads
        reads += 1
        return _result([{"id": "a", "text": "A"}], None)

    corpus, imports, scans = await _setup(disposable_mongo, reader)
    await scans.start(SCOPE, "owner", "retry-scan", "installed")
    append = imports.journal.append

    async def interrupted(*_args):
        raise injected_failure

    monkeypatch.setattr(imports.journal, "append", interrupted)
    with pytest.raises(RuntimeError) as failure:
        await scans.step(corpus, await _claim(scans))
    assert failure.value is injected_failure
    monkeypatch.setattr(imports.journal, "append", append)
    done = await scans.step(corpus, await _claim(scans, after_seconds=121))
    assert done["status"] == "terminal"
    assert reads == 1


@pytest.mark.integration
@pytest.mark.asyncio
async def test_ref_crash_and_owner_stop_do_not_advance_stale_claim(
    disposable_mongo, monkeypatch
):
    injected_failure = RuntimeError("crash after reference")
    reads = 0

    async def reader(_connection, _after_id):
        nonlocal reads
        reads += 1
        return _result([{"id": "a", "text": "A"}], None)

    corpus, _imports, scans = await _setup(disposable_mongo, reader)
    started = await scans.start(SCOPE, "owner", "stopped-scan", "installed")
    advance = scans._advance

    async def interrupted(*_args, **_kwargs):
        raise injected_failure

    monkeypatch.setattr(scans, "_advance", interrupted)
    with pytest.raises(RuntimeError) as failure:
        await scans.step(corpus, await _claim(scans))
    assert failure.value is injected_failure
    monkeypatch.setattr(scans, "_advance", advance)
    stale = await _claim(scans, after_seconds=121)
    stopped = await scans.stop(SCOPE, "owner", started["scan_id"])
    assert stopped["status"] == "stopped"
    with pytest.raises(SourceConflict) as failure:
        await scans.step(corpus, stale)
    assert failure.value.current is None and failure.value.candidate is None
    assert (
        await scans.claim_next(SCOPE, now=corpus_timestamp(), lease_seconds=120) is None
    )
    await scans.resume(SCOPE, "owner", started["scan_id"])
    done = await scans.step(corpus, await _claim(scans))
    assert done["status"] == "terminal" and reads == 1


@pytest.mark.integration
@pytest.mark.asyncio
async def test_scope_configuration_and_source_pointer_fences(disposable_mongo):
    async def reader(_connection, _after_id):
        return _result([{"id": "a", "text": "A"}], None)

    corpus, imports, scans = await _setup(disposable_mongo, reader)
    started = await scans.start(SCOPE, "owner", "fenced-scan", "installed")
    assert (
        await scans.claim_next(
            CorpusScope("other", "corpus"), now=corpus_timestamp(), lease_seconds=120
        )
        is None
    )
    with pytest.raises(ResourceNotFound) as failure:
        await scans.status(SCOPE, "other", started["scan_id"])
    assert failure.value.code == "not_found"
    changed = ScanService(
        imports, connections=(_connection(max_records=1),), reader=reader
    )
    claim = await changed.claim_next(SCOPE, now=corpus_timestamp(), lease_seconds=120)
    assert claim is not None
    failed = await changed.step(corpus, claim)
    assert (
        failed["status"] == "failed"
        and failed["failure_kind"] == "configuration_changed"
    )
    with pytest.raises(SourceConflict) as failure:
        await changed.resume(SCOPE, "owner", started["scan_id"])
    assert failure.value.current is None and failure.value.candidate is None
    await scans.resume(SCOPE, "owner", started["scan_id"])
    await imports.sources.insert_one(
        {"_id": claim["source_key"], "active_manifest_id": "advanced"}
    )
    failed = await scans.step(corpus, await _claim(scans))
    assert failed["failure_kind"] == "source_changed"
    assert await corpus.repository.current(SCOPE, "a") is None


@pytest.mark.integration
@pytest.mark.asyncio
async def test_expired_claim_cannot_advance_but_its_first_durable_ref_replays(
    disposable_mongo,
):
    reads = 0
    new_claim = None
    scans = None

    async def reader(_connection, _after_id):
        nonlocal reads, new_claim
        reads += 1
        assert scans is not None
        new_claim = await _claim(scans, after_seconds=121)
        return _result([{"id": "a", "text": "A"}], None)

    corpus, _imports, scans = await _setup(disposable_mongo, reader)
    started = await scans.start(SCOPE, "owner", "expired-scan", "installed")
    old_claim = await _claim(scans)
    with pytest.raises(SourceConflict) as failure:
        await scans.step(corpus, old_claim)
    assert failure.value.current is None and failure.value.candidate is None
    assert new_claim is not None
    assert (await scans.status(SCOPE, "owner", started["scan_id"]))["page_count"] == 0
    done = await scans.step(corpus, new_claim)
    assert done["status"] == "terminal" and reads == 1
    assert (await scans.seal(SCOPE, "owner", started["scan_id"]))["counts"][
        "added"
    ] == 1


@pytest.mark.integration
@pytest.mark.asyncio
async def test_owner_list_recovers_lost_start_response_and_scan_is_not_reviewable(
    disposable_mongo,
):
    async def reader(_connection, _after_id):
        return _result([], None)

    _corpus, imports, scans = await _setup(disposable_mongo, reader)
    first = await scans.start(SCOPE, "owner", "lost-one", "installed")
    await scans.start(SCOPE, "owner", "lost-two", "installed")
    listed = await scans.list_for(SCOPE, "owner", limit=1)
    assert len(listed["items"]) == 1 and listed["next_after"] is not None
    following = await scans.list_for(
        SCOPE, "owner", after=listed["next_after"], limit=1
    )
    assert len(following["items"]) == 1 and following["next_after"] is None
    assert {item["operation_id"] for item in listed["items"] + following["items"]} == {
        "lost-one",
        "lost-two",
    }
    assert (await scans.list_for(SCOPE, "other"))["items"] == []
    with pytest.raises(SourceConflict) as failure:
        await imports.preview(SCOPE, "owner", first["scan_id"])
    assert failure.value.current is None and failure.value.candidate is None
    with pytest.raises(SourceConflict) as failure:
        await imports.record(SCOPE, "owner", first["scan_id"], "a")
    assert failure.value.current is None and failure.value.candidate is None
    with pytest.raises(InvalidRequest) as failure:
        await imports.activate(SCOPE, "owner", first["scan_id"], "a" * 64)
    assert failure.value.code == "corpus.import.generation_required"
