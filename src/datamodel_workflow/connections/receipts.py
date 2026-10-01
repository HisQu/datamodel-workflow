"""Typed adapter facts and private reads of the existing usage receipt ledger."""

from __future__ import annotations


from gta.completion import CompletionRuntimeFacts
from pydantic import BaseModel, ConfigDict


RECEIPTS_COLLECTION = "dmw_api_connection_usage"


class ProviderResponseFacts(BaseModel):
    """Only facts reported by the adapter for this exact submission."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    provider_model: str | None = None
    request_id: str | None = None
    runtime_facts: CompletionRuntimeFacts | None = None
