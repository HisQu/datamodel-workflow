"""Decode observed Mongo head/member rows and encode publication writes."""

from collections.abc import Mapping
from typing import Any

from datamodel_workflow.core.errors import IntegrityViolation, stored_data_errors
from datamodel_workflow.corpus.heads import (
    GenerationMember,
    ManualPublication,
    SourceHead,
)


def _text(row: Mapping[str, Any], name: str) -> str:
    value = row[name]
    if not isinstance(value, str) or not value:
        raise IntegrityViolation("Invalid recorded corpus head identity")
    return value


def _optional_text(row: Mapping[str, Any], name: str) -> str | None:
    return _text(row, name) if row.get(name) is not None else None


def source_head(row: Mapping[str, Any] | None) -> SourceHead | None:
    if row is None:
        return None
    with stored_data_errors():
        sequence = row["sequence"]
        if type(sequence) is not int or sequence < 1:
            raise IntegrityViolation("Invalid recorded corpus head sequence")
        return SourceHead(
            _text(row, "current_revision"),
            _text(row, "original_revision"),
            sequence,
            _optional_text(row, "upstream_source_key"),
            _optional_text(row, "upstream_revision"),
        )


def generation_member(row: Mapping[str, Any] | None) -> GenerationMember | None:
    if row is None:
        return None
    with stored_data_errors():
        if row["disposition"] not in ("present", "removed"):
            raise IntegrityViolation("Invalid recorded generation member disposition")
        return GenerationMember(
            _text(row, "revision"),
            _text(row, "original_revision"),
            _text(row, "source_key"),
            row["disposition"] == "removed",
        )


def publication_fields(plan: ManualPublication) -> dict[str, Any]:
    fields = {
        "original_revision": plan.original_revision,
        "current_revision": plan.revision,
        "pending_revision": plan.revision,
        "pending_parent": plan.parent_revision,
        "sequence": plan.sequence,
        "pending_visibility_version": plan.visibility_version,
    }
    if plan.upstream is not None:
        fields.update(
            upstream_source_key=plan.upstream[0], upstream_revision=plan.upstream[1]
        )
    return fields
