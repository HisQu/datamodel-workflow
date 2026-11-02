"""Which parts of a planned extraction are current (E4): pure.

A part is current when it is its unit's final output now, and every earlier part it was
made from is still the final output of that earlier unit. A change to a reviewed part makes
it, and everything made from it, stale; a stale part counts as missing, so an assembly with
one is never complete. `vita_parts` takes each unit's statements that belong to one vita.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.kernel.refs import SegmentRef
from dmw.threads.extraction_planning.assembly import PartOutput

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from dmw.threads.domain.turn_entries import InstanceDataSet


def stale_units(
    depends_on: Mapping[str, Sequence[str]],
    named: Mapping[str, str],
    current: Mapping[str, str],
    made_from: Mapping[str, Sequence[str]],
) -> frozenset[str]:
    """The units whose part is not current, in plan order and transitively.

    `depends_on`: each unit's earlier units, in plan order; `named`: the part output an
    assembly names for a unit; `current`: each unit's final output now (absent if it has
    none); `made_from`: the earlier-part outputs frozen into each unit's run. A unit is
    stale if its named part is not its current output, if it was made from earlier parts
    other than their current outputs, or if one of those earlier units is stale itself."""
    stale: set[str] = set()
    for name, dependencies in depends_on.items():
        changed = name in named and current.get(name) != named[name]
        inputs = tuple(current.get(dependency) for dependency in dependencies)
        made = tuple(made_from.get(name, ()))
        if (
            changed
            or any(dependency in stale for dependency in dependencies)
            or (name in current and dependencies and sorted(map(str, inputs)) != sorted(made))
        ):
            stale.add(name)
    return frozenset(stale)


def vita_parts(
    vita: str, required: Sequence[str], outputs: Mapping[str, tuple[str, InstanceDataSet]]
) -> list[PartOutput]:
    """The parts of `vita` in plan order: each unit's statements with evidence in it."""
    parts: list[PartOutput] = []
    for unit in required:
        found = outputs.get(unit)
        if found is None:
            continue
        reference, output = found
        # Grouped output membership is evidence-based, never graph reachability.
        statements = tuple(
            statement
            for statement in output.statements
            if any(
                str(SegmentRef.parse(span.segment).document) == vita for span in statement.evidence
            )
        )
        parts.append(PartOutput(unit, reference, statements))
    return parts
