"""Independent resource policy for trusted offline tools processing hostile data."""

from pydantic import BaseModel, ConfigDict, Field


class SandboxPolicy(BaseModel):
    """A small killable pool with finite worker lifetime and transport size."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    workers: int = Field(default=2, ge=1, le=8)
    max_tasks_per_worker: int = Field(default=100, ge=1, le=10_000)
    max_transport_bytes: int = Field(default=64_000_000, ge=1024, le=256_000_000)
