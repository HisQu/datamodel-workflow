"""Small exact-source fixtures shared by import assembly and activation tests."""

from __future__ import annotations

import json
from datetime import UTC, datetime

from datamodel_workflow.corpus.imports.config import CorpusImportConfig, MongoConnection
from datamodel_workflow.corpus.imports.commands import (
    ImportCapture,
    ImportPageIdentity,
    ImportPayload,
)
from datamodel_workflow.corpus.imports.inputs import (
    ImportLimits,
    ImportRecipe,
    ParsedImport,
    parse_import_bytes,
)
from datamodel_workflow.corpus.imports.readers import (
    MongoReadResult,
    MongoSourceDescriptor,
)
from datamodel_workflow.runtime.corpus.imports.scan import ScanService
from datamodel_workflow.runtime.corpus.imports.service import ImportService
from datamodel_workflow.corpus.models import CorpusScope
from datamodel_workflow.projects.config import ProjectConfig
from datamodel_workflow.runtime.corpus.sources import installed_corpus_source


async def installed_scan_fixture(database):
    """Seal controlled installed-source scans for reviewed absence tests."""
    limits = ImportLimits(max_bytes=100_000, max_records=200)
    recipe = ImportRecipe(
        version=1, format="json", id_field="id", text_fields=("text",)
    )
    connection = MongoConnection(
        source_id="installed",
        label="Installed source",
        uri_env="CORPUS_SOURCE_TEST_URI",
        database="source",
        collection="records",
        recipe=recipe,
        limits=limits,
        max_time_ms=1000,
    )
    config = ProjectConfig(
        project_id="archive",
        corpus_id="sources",
        corpus_adapter="versioned",
        corpus_imports=CorpusImportConfig(connections=(connection,), limits=limits),
    )
    corpus = installed_corpus_source(config, database)
    imports = ImportService(corpus.repository, limits)
    rows = []

    async def read(_connection, after):
        assert after is None
        raw = json.dumps(rows).encode()
        return MongoReadResult(
            raw,
            parse_import_bytes(raw, recipe, limits).records,
            None,
            MongoSourceDescriptor("installed", "source", "records"),
        )

    scans = ScanService(imports, connections=(connection,), reader=read)
    await scans.ensure_indexes()

    async def seal(operation, source_rows):
        rows[:] = source_rows
        started = await scans.start(corpus.scope, "alice", operation, "installed")
        claim = await scans.claim_next(
            corpus.scope, now=datetime.now(UTC), lease_seconds=180
        )
        assert claim is not None and claim["_id"] == started["scan_id"]
        assert (await scans.step(corpus, claim))["status"] == "terminal"
        return await scans.seal(corpus.scope, "alice", started["scan_id"])

    return corpus, imports, config, seal


def _input(rows: list[dict[str, str]]) -> tuple[bytes, ImportRecipe, ParsedImport]:
    raw = json.dumps(rows, ensure_ascii=False).encode("utf-8")
    recipe = ImportRecipe(
        version=1, format="json", id_field="id", text_fields=("text",)
    )
    return (
        raw,
        recipe,
        parse_import_bytes(raw, recipe, ImportLimits(max_bytes=4_000_000)),
    )


async def _stage_page(
    service: ImportService,
    scope: CorpusScope,
    op: str,
    rows: list[dict[str, str]],
    request_sha256: str | None = None,
) -> dict:
    raw, recipe, parsed = _input(rows)
    return await service.stage(
        scope=scope,
        owner_id="owner",
        page=ImportPageIdentity(operation_id=op, request_sha256=request_sha256),
        capture=ImportCapture(
            source={
                "kind": "upload",
                "connection_id": "upload-1",
                "locator": "records.json",
            }
        ),
        payload=ImportPayload(raw=raw, recipe=recipe, parsed=parsed),
    )


async def _stage(
    service: ImportService, scope: CorpusScope, op: str, rows: list[dict[str, str]]
) -> dict:
    page = await _stage_page(service, scope, op, rows)
    return await service.assemble_generation(
        scope,
        "owner",
        operation_id=f"{op}-generation",
        page_import_ids=(page["import_id"],),
    )
