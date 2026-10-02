"""Pure import review projections and identities from recorded corpus facts."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from datamodel_workflow.core.errors import IntegrityViolation
from ..models import SourceRevision, utc_timestamp
from ..revision_encoding import corpus_identity_sha256

Row = dict[str, Any]


@dataclass(frozen=True)
class ImportReviewObservation:
    source_key: str
    source_changed: bool
    activated: bool = False


@dataclass(frozen=True)
class ImportReviewPage:
    preview_sha256: str
    visibility_version: int
    counts: Mapping[str, int]
    rows: tuple[Row, ...]
    next_after: str | None = None


def classify_import_row(
    item: Row, actual_id: str | None, observation: ImportReviewObservation
) -> str:
    """Classify one staged source row against its current reviewed base."""
    if observation.source_changed or actual_id != item["expected_current_revision"]:
        return "conflict"
    if item["expected_source_key"] not in (None, observation.source_key):
        return "conflict"
    if actual_id is None:
        return "added"
    if item["revision"] == item["base_revision"] or actual_id == item["revision"]:
        return "unchanged"
    if item["base_revision"] is None or actual_id != item["base_revision"]:
        return "conflict"
    return "changed"


def build_generation_preview_sha256(
    manifest: Row, active: str | None, version: int
) -> str:
    """Keep the established ordered identity, including only recorded decisions."""
    facts = (manifest["fingerprint"], manifest["page_digest"], active, version)
    decision_digest = manifest.get("decision_digest")
    return corpus_identity_sha256(
        (*facts, decision_digest) if decision_digest else facts
    )


def build_present_review_row(
    item: Row, current_revision: str | None, observation: ImportReviewObservation
) -> Row:
    return {
        "document_id": item["document_id"],
        "revision": item["revision"],
        "row_locator": item["row_locator"],
        "text_sha256": item["text_sha256"],
        "base_revision": item["base_revision"],
        "metadata": item["metadata"],
        "current_revision": current_revision,
        "status": classify_import_row(item, current_revision, observation),
    }


def _absence_status(decision: Row | None) -> str:
    return (
        {"keep": "kept_absent", "exclude": "excluded_absent"}[decision["action"]]
        if decision
        else "unresolved_removal"
    )


def _activated_absence_revision(member: Row) -> str | None:
    decision = member.get("absence_decision")
    return (
        (decision["reviewed_document"] or member).get("revision")
        if decision and decision["action"] == "keep"
        else None
    )


def _build_absence_row(member: Row, current_revision: str | None, status: str) -> Row:
    return {
        **{
            field: member[field] for field in ("document_id", "revision", "row_locator")
        },
        "current_revision": current_revision,
        "status": status,
        "absence_decision": member.get("absence_decision"),
    }


def build_import_member_review(
    member: Row,
    item: Row | None,
    current: SourceRevision | None,
    observation: ImportReviewObservation,
) -> Row:
    """Project present or absent membership using live or activated observations."""
    if member.get("unverified_absence"):
        decision = member.get("absence_decision")
        status = _absence_status(decision)
        if (
            decision
            and not observation.activated
            and (current.document.model_dump() if current else None)
            != decision["reviewed_document"]
        ):
            status = "conflict"
        revision = (
            _activated_absence_revision(member)
            if observation.activated
            else current.document.revision
            if current
            else None
        )
        return _build_absence_row(member, revision, status)
    if item is None or item["revision"] != member["revision"]:
        raise IntegrityViolation("sealed generation row is missing")
    revision = (
        item["expected_current_revision"]
        if observation.activated
        else current.document.revision
        if current
        else None
    )
    return build_present_review_row(item, revision, observation)


def build_import_preview(manifest: Row, page: ImportReviewPage) -> Row:
    """Use one envelope for page and generation review without altering their fields."""
    generation = manifest.get("kind") == "generation"
    return {
        "import_id": manifest["_id"],
        "project_id": manifest["project_id"],
        "corpus_id": manifest["corpus_id"],
        "owner_id": manifest["owner_id"],
        "source": manifest["source"],
        "source_sha256": manifest["source_sha256"],
        "recipe": manifest["recipe"],
        "recipe_sha256": manifest["recipe_sha256"],
        "rights": manifest["rights"],
        "created_at": utc_timestamp(manifest["created_at"]),
        "retrieved_at": utc_timestamp(manifest["retrieved_at"]),
        "state": "staged",
        "activation_ready": generation,
        "next_after": None if generation else manifest.get("next_after"),
        "preview_sha256": page.preview_sha256,
        "visibility_version": page.visibility_version,
        "counts": dict(page.counts),
        "rows": list(page.rows),
        "conflicts": [
            row["document_id"] for row in page.rows if row["status"] == "conflict"
        ],
        **(
            {
                "rows_truncated": page.next_after is not None,
                "rows_next_after": page.next_after,
            }
            if generation
            else {}
        ),
    }


def build_page_import_preview(
    manifest: Row,
    current: Mapping[str, SourceRevision],
    source_manifest: str | None,
    visibility_version: int,
) -> Row:
    observation = ImportReviewObservation(
        manifest["source_key"],
        source_manifest != manifest["expected_source_manifest_id"],
    )
    rows = tuple(
        build_present_review_row(
            item,
            current[item["document_id"]].document.revision
            if item["document_id"] in current
            else None,
            observation,
        )
        for item in manifest["rows"]
    )
    counts = {
        status: sum(row["status"] == status for row in rows)
        for status in ("added", "changed", "unchanged", "conflict")
    }
    digest = corpus_identity_sha256(
        (
            manifest["fingerprint"],
            source_manifest,
            visibility_version,
            [
                (row["document_id"], row["current_revision"], row["status"])
                for row in rows
            ],
        )
    )
    return build_import_preview(
        manifest, ImportReviewPage(digest, visibility_version, counts, rows)
    )


def render_activated_import_review(review: Row) -> Row:
    """Render recorded status rather than observing later edits to the corpus."""
    result = {
        **review,
        "state": "activated",
        "created_at": utc_timestamp(review["created_at"]),
        "retrieved_at": utc_timestamp(review["retrieved_at"]),
    }
    if review["activation_ready"]:
        result.setdefault(
            "rows_next_after",
            review["rows"][-1]["document_id"]
            if review.get("rows_truncated") and review["rows"]
            else None,
        )
        result["rows"] = [
            {**row, "current_revision": _activated_absence_revision(row)}
            if row["status"] in {"kept_absent", "excluded_absent"}
            else row
            for row in review["rows"]
        ]
    return result


def build_absence_decision_receipt(event: Row) -> Row:
    decision = event["decision"]
    reviewed = decision["reviewed_document"]
    member = {
        "document_id": decision["document_id"],
        "revision": event["member_revision"],
        "row_locator": event["row_locator"],
        "absence_decision": decision,
    }
    return {
        **{
            field: event[field]
            for field in ("decision", "preview_sha256", "counts", "conflict_delta")
        },
        "row": _build_absence_row(
            member,
            reviewed["revision"] if reviewed else None,
            _absence_status(decision),
        ),
    }


def render_import_record(
    item: Row,
    proposed: SourceRevision | None,
    current: SourceRevision | None,
    base: SourceRevision | None,
) -> Row:
    """Render the same exact revision text for present and absent comparisons."""
    return {
        "document_id": item["document_id"],
        "row_locator": item["row_locator"],
        "metadata": {} if item.get("unverified_absence") else item["metadata"],
        **{
            field: {
                "document": revision.document.model_dump(),
                "sections": list(revision.sections),
            }
            if revision
            else None
            for field, revision in (
                ("proposed", proposed),
                ("current", current),
                ("base", base),
            )
        },
        **(
            {"absence_decision": item.get("absence_decision")}
            if item.get("unverified_absence")
            else {}
        ),
    }
