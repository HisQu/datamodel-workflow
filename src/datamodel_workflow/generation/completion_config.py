"""Application-owned synthetic selection used by catalogue and workflow tests."""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Literal


@dataclass(frozen=True, slots=True)
class SyntheticCompletion:
    provider: str
    model: str
    connection_id: str
    connection_mode: Literal["mock"] = "mock"


DEFAULT_SYNTHETIC_COMPLETION = SyntheticCompletion(
    provider="test",
    model="test",
    connection_id="installation",
)
SYNTHETIC_COMPLETIONS = MappingProxyType(
    {
        DEFAULT_SYNTHETIC_COMPLETION.provider: DEFAULT_SYNTHETIC_COMPLETION,
    }
)
