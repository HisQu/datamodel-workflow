"""Public accepted records omit private thread and generation data."""

from __future__ import annotations

from ...errors import IntegrityViolation

from copy import deepcopy
from typing import Any


def accepted_projection(
    record: dict[str, Any] | None, task: str,
) -> dict[str, Any] | None:
    if record is None:
        return None
    if task == "annotation":
        content = record.get("content")
        fields = ("draft", "report", "section_spans")
        public_content = (
            {key: deepcopy(content[key]) for key in fields if key in content}
            if isinstance(content, dict) else {}
        )
        return {**record, "content": public_content}
    if task != "datamodel":
        raise IntegrityViolation("unsupported accepted example task")
    provenance = record.get("provenance")
    content = record.get("content")
    provenance = provenance if isinstance(provenance, dict) else {}
    content = content if isinstance(content, dict) else {}
    allowed = (
        "thread_id", "attempt_id", "draft_item_id", "draft_revision",
        "operation_id", "snapshot", "review_item_id", "output_sha256",
        "evidence_documents",
    )
    return {
        **{key: record[key] for key in ("revision", "accepted_at") if key in record},
        "content": {key: deepcopy(content[key])
                    for key in ("explanation", "tbox", "abox") if key in content},
        "provenance": {key: deepcopy(provenance[key])
                       for key in allowed if key in provenance},
    }
