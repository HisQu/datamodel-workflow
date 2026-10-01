"""Public accepted records omit private thread and generation data."""

from __future__ import annotations

from datamodel_workflow.core.errors import IntegrityViolation

from copy import deepcopy
from typing import Any, cast

from datamodel_workflow.core.content_hash import json_sha256

MongoDocument = dict[str, Any]


def _fields(value: object, names: tuple[str, ...]) -> dict[str, Any]:
    """Copy only the declared public fields from a stored object."""
    if not isinstance(value, dict):
        return {}
    return {name: deepcopy(value[name]) for name in names if name in value}


def accepted_projection(
    record: dict[str, Any] | None,
    task: str,
) -> dict[str, Any] | None:
    if record is None:
        return None
    identity = _fields(record, ("revision", "accepted_at"))
    if task == "annotation":
        return {
            **identity,
            **_fields(record, ("annotation_links", "ontology_links")),
            "content": _fields(
                record.get("content"), ("draft", "report", "section_spans")
            ),
            "provenance": _fields(
                record.get("provenance"),
                (
                    "thread_id",
                    "attempt_id",
                    "draft_item_id",
                    "draft_revision",
                    "operation_id",
                    "intent_item_ids",
                    "prompt",
                    "cqs",
                    "shapes",
                    "snapshot",
                    "context_identity_sha256",
                    "example_documents",
                    "example_selection_reason",
                ),
            ),
        }
    if task == "extraction":
        return {
            **identity,
            "content": _fields(record.get("content"), ("summary", "abox")),
            "provenance": _fields(
                record.get("provenance"),
                (
                    "thread_id",
                    "attempt_id",
                    "draft_item_id",
                    "draft_revision",
                    "operation_id",
                    "review_item_id",
                    "release_sha256",
                    "output_sha256",
                    "evidence_documents",
                ),
            ),
        }
    if task not in {"datamodel", "cq"}:
        raise IntegrityViolation("unsupported accepted example task")
    allowed = (
        "thread_id",
        "attempt_id",
        "draft_item_id",
        "draft_revision",
        "operation_id",
        "snapshot",
        "review_item_id",
        "output_sha256",
        "evidence_documents",
    )
    return {
        **identity,
        "content": _fields(
            record.get("content"),
            ("questions", "unresolved")
            if task == "cq"
            else ("explanation", "tbox", "abox"),
        ),
        "provenance": _fields(record.get("provenance"), allowed),
    }


def slot_key(scope: MongoDocument) -> str:
    return json_sha256(scope)


def visible_record(slot: MongoDocument | None) -> MongoDocument | None:
    if slot is None:
        return None
    if slot.get("pending_operation_id") and not slot.get("published"):
        return cast(MongoDocument | None, slot.get("previous"))
    return cast(MongoDocument | None, slot.get("current"))


def record_difference(
    proposed: MongoDocument, current: MongoDocument | None
) -> MongoDocument:
    old = (current or {}).get("content", {})
    new = proposed["content"]
    return {
        "added": sorted(set(new) - set(old)),
        "removed": sorted(set(old) - set(new)),
        "changed": sorted(key for key in set(new) & set(old) if new[key] != old[key]),
        "current_revision": current.get("revision", 0) if current else 0,
    }
