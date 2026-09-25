"""Small exact-source fixtures shared by import assembly and activation tests."""

from __future__ import annotations

import json

from src.datamodel_workflow.corpus.imports.inputs import (
    ImportLimits,
    ImportRecipe,
    ParsedImport,
    parse_import_bytes,
)
from src.datamodel_workflow.corpus.imports.service import ImportService
from src.datamodel_workflow.corpus.models import CorpusScope


def _input(rows: list[dict[str, str]]) -> tuple[bytes, ImportRecipe, ParsedImport]:
    raw = json.dumps(rows, ensure_ascii=False).encode("utf-8")
    recipe = ImportRecipe(version=1, format="json", id_field="id", text_fields=("text",))
    return raw, recipe, parse_import_bytes(raw, recipe, ImportLimits(max_bytes=4_000_000))


async def _stage_page(service: ImportService, scope: CorpusScope, op: str,
                      rows: list[dict[str, str]], request_sha256: str | None = None) -> dict:
    raw, recipe, parsed = _input(rows)
    return await service.stage(
        scope=scope, owner_id="owner", operation_id=op,
        source={"kind": "upload", "connection_id": "upload-1", "locator": "records.json"},
        raw=raw, recipe=recipe, parsed=parsed, request_sha256=request_sha256,
    )


async def _stage(service: ImportService, scope: CorpusScope, op: str,
                 rows: list[dict[str, str]]) -> dict:
    page = await _stage_page(service, scope, op, rows)
    return await service.assemble_generation(
        scope, "owner", operation_id=f"{op}-generation",
        page_import_ids=(page["import_id"],),
    )
