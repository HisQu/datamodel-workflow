"""Exact selected-source fence shared by scripted trial replies."""

from __future__ import annotations

import json
import re
from typing import Any, cast

from datamodel_workflow.core.content_hash import utf8_sha256

JsonObject = dict[str, Any]


def exact_primary_source(content: str, document_id: str, text: str) -> str:
    marker = "Exact selected source revisions and segment offsets:"
    if marker not in content:
        marker = "Sources:"
    _, found, after = content.partition(marker)
    if not found:
        raise ValueError("Fixture omitted exact primary source")
    decoded, _ = json.JSONDecoder().raw_decode(after.lstrip())
    if (
        not isinstance(decoded, list)
        or len(decoded) != 1
        or not isinstance(decoded[0], dict)
    ):
        raise ValueError("Fixture requires exactly one primary source")
    sources = cast(list[JsonObject], decoded)
    source = sources[0]
    document = source.get("document", {}) if isinstance(source, dict) else {}
    if (
        not isinstance(document, dict)
        or document.get("project_id") != "rg"
        or document.get("corpus_id") != "rg"
        or document.get("document_id") != document_id
        or source.get("text") != text
        or document.get("text_sha256") != utf8_sha256(text)
        or not re.fullmatch(r"source-[0-9a-f]{32}", str(source.get("source_id", "")))
    ):
        raise ValueError("Fixture exact source revision changed")
    source_id = source.get("source_id")
    if not isinstance(source_id, str):
        raise ValueError("Fixture primary source omitted its source identity")
    return source_id
