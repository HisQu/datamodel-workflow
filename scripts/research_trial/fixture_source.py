"""Exact selected-source fence shared by scripted trial replies."""

from __future__ import annotations

import json
import re

from src.datamodel_workflow.content_hash import utf8_sha256


def exact_primary_source(content: str, document_id: str, text: str) -> str:
    marker = "Exact selected source revisions and segment offsets:"
    if marker not in content:
        marker = "Sources:"
    _, found, after = content.partition(marker)
    if not found:
        raise ValueError("Fixture omitted exact primary source")
    sources, _ = json.JSONDecoder().raw_decode(after.lstrip())
    if not isinstance(sources, list) or len(sources) != 1:
        raise ValueError("Fixture requires exactly one primary source")
    source = sources[0]
    document = source.get("document", {}) if isinstance(source, dict) else {}
    if (not isinstance(document, dict) or document.get("project_id") != "rg"
            or document.get("corpus_id") != "rg" or document.get("document_id") != document_id
            or source.get("text") != text or document.get("text_sha256") != utf8_sha256(text)
            or not re.fullmatch(r"source-[0-9a-f]{32}", str(source.get("source_id", "")))):
        raise ValueError("Fixture exact source revision changed")
    return source["source_id"]
