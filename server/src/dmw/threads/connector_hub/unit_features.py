"""Frozen unit kinds an older connector cannot read, and the feature that reads each, so a
tool turn that needs one is refused with the one remedy, an update, instead of failing on
the PC (connector-protocol.md, Versioning and features)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.threads.frozen_scopes.models import holds_record_units, holds_statements
from dmw.threads.protocol.tool_turns import RECORD_UNITS_FEATURE, STATEMENT_UNITS_FEATURE

if TYPE_CHECKING:
    from collections.abc import Iterable

    from pydantic import JsonValue

_UNIT_KIND_FEATURES: Final = (
    (holds_statements, STATEMENT_UNITS_FEATURE, "accepted instance data"),
    (holds_record_units, RECORD_UNITS_FEATURE, "derived records"),
)


def missing_unit_feature(
    inputs: Iterable[JsonValue], features: frozenset[str]
) -> tuple[str, str] | None:
    """The first feature a turn's inputs need that the connector lacks, and what it reads."""
    values = tuple(inputs)
    return next(
        (
            (feature, what)
            for holds, feature, what in _UNIT_KIND_FEATURES
            if feature not in features and any(holds(value) for value in values)
        ),
        None,
    )
