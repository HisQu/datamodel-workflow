"""The seeding client's clock, replaced for one test.

Patching `dmw.seeding.api_client.time.sleep` replaces `time.sleep` itself, for every thread in
the worker: pymongo's monitor threads then hit a test's raising sleep or exhaust its scripted
`monotonic` (batch 27's merge gate, 1 Nov). This replaces only the client's own `time` name."""

from __future__ import annotations

import time
from typing import TYPE_CHECKING
from unittest.mock import Mock, patch

if TYPE_CHECKING:
    from unittest.mock import _patch


def seed_clock(**replacements: Mock) -> _patch[Mock]:
    """A patch of the seeding client's `time`: the real module, except the named functions."""
    clock = Mock(wraps=time)
    for name, replacement in replacements.items():
        setattr(clock, name, replacement)
    return patch("dmw.seeding.api_client.time", clock)
