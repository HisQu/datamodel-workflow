"""Typed adapter facts and private reads of the existing usage receipt ledger."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from gta.completion import CompletionRuntimeFacts
from pydantic import BaseModel, ConfigDict

from datamodel_workflow.core.errors import stored_data_errors

RECEIPTS_COLLECTION = "dmw_api_connection_usage"


class ProviderResponseFacts(BaseModel):
    """Only facts reported by the adapter for this exact submission."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    provider_model: str | None = None
    request_id: str | None = None
    runtime_facts: CompletionRuntimeFacts | None = None


class SubmissionReceipt(BaseModel):
    """Owner-authorized provenance projection; no message body or credentials."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    receipt_id: str
    attempt_id: str
    provider: str
    request_sha256: str | None = None
    requested_model: str | None = None
    response_facts: ProviderResponseFacts | None = None
    created_at: datetime
    finished_at: datetime | None = None


async def load_submission_receipts(
    database: Any,
    owner_id: str,
    project_id: str,
    thread_id: str,
    attempt_id: str,
) -> tuple[SubmissionReceipt, ...]:
    """Read facts after caller authorization of the exact owner/thread/attempt."""
    rows = (
        await database[RECEIPTS_COLLECTION]
        .find(
            {
                "owner_id": owner_id,
                "attempt_id": attempt_id,
                "resource_scopes": {
                    "$elemMatch": {
                        "kind": "thread",
                        "project_id": project_id,
                        "owner_id": owner_id,
                        "thread_id": thread_id,
                    }
                },
            }
        )
        .sort([("created_at", 1), ("_id", 1)])
        .to_list(length=None)
    )
    with stored_data_errors():
        return tuple(
            SubmissionReceipt.model_validate(
                {
                    "receipt_id": row["_id"],
                    **{
                        key: row.get(key)
                        for key in (
                            "attempt_id",
                            "provider",
                            "request_sha256",
                            "requested_model",
                            "response_facts",
                            "created_at",
                            "finished_at",
                        )
                    },
                }
            )
            for row in rows
        )
