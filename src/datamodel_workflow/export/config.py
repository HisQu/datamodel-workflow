"""Deployment-owned destinations and explicit write grants; no stored secrets."""

import math
from dataclasses import dataclass
from typing import Self
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, model_validator

from datamodel_workflow.core.text_references import ReferenceId


@dataclass(frozen=True)
class GraphStoreConfig:
    deployment_id: str
    data_url: str
    query_url: str
    timeout_seconds: float = 20.0
    max_response_bytes: int = 2_000_000

    def __post_init__(self) -> None:
        if not self.deployment_id or self.deployment_id != self.deployment_id.strip():
            raise ValueError("graph store requires an explicit deployment identity")
        for url in (self.data_url, self.query_url):
            parsed = urlsplit(url)
            if (
                parsed.scheme not in {"http", "https"}
                or not parsed.hostname
                or parsed.username
                or parsed.password
                or parsed.query
                or parsed.fragment
            ):
                raise ValueError(
                    "graph store requires a configured HTTP endpoint without credentials or query"
                )
        if (
            type(self.timeout_seconds) not in {int, float}
            or not math.isfinite(self.timeout_seconds)
            or self.timeout_seconds <= 0
            or type(self.max_response_bytes) is not int
            or self.max_response_bytes <= 0
        ):
            raise ValueError("graph store limits must be positive")


class ExportTarget(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    destination_id: ReferenceId
    transport: GraphStoreConfig
    writer_ids: tuple[ReferenceId, ...] = ()
    bearer_token_env: str | None = Field(
        default=None, pattern=r"^[A-Z][A-Z0-9_]{0,119}$"
    )

    @model_validator(mode="after")
    def distinct_writers(self) -> Self:
        if len(set(self.writer_ids)) != len(self.writer_ids):
            raise ValueError("export writer identities must be distinct")
        return self


class ExportConfig(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    destinations: tuple[ExportTarget, ...] = ()

    @model_validator(mode="after")
    def distinct_destinations(self) -> Self:
        if len({target.destination_id for target in self.destinations}) != len(
            self.destinations
        ):
            raise ValueError("export destinations must have distinct configured IDs")
        return self
