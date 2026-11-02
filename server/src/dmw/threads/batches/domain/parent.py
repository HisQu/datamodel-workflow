"""A batch run by a Workflow step, and what makes its parts current (E4).

A Run's `run_plan_units@1` step starts one batch for its reviewed plan and unit Workflow
and waits while it runs. The batch holds the step turn's claim (`ParentStep.token`): its
rounds renew the lease, and once it is final it records the turn's result with that token.
A newer claim, taken over after a stop, replaces the older one; never the reverse.

A part is current when it is its unit's final output now, and every earlier part it was
made from is still the final output of that earlier unit. A change to a reviewed part
makes it, and everything made from it, stale; a stale part counts as missing, so an
assembly with one is never complete.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.kernel.json_forms import jcs_digest
from dmw.threads.domain.values import ThreadIdText, ThreadsModel, TurnIdText

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from pydantic import JsonValue

PARENT_KEY_PREFIX: Final = "run_plan_units:"


class ParentStep(ThreadsModel):
    thread_id: ThreadIdText
    """The Run whose step started the batch."""
    turn_id: TurnIdText
    token: int
    """The fencing token of the claim the batch holds on the turn."""


def parent_creation_key(  # noqa: PLR0913 - the identity's facts, by keyword
    thread_id: str,
    workflow: str,
    *,
    plan_digest: str,
    model: str,
    corpus_version: str | None,
    child_inputs: Mapping[str, JsonValue],
) -> str:
    """One batch per Run, unit Workflow, reviewed plan at its data model and corpus
    versions, and the inputs every unit starts with: a rerun, a resume or a take-over finds
    it, so no completed call is made again; a revised plan, another Basis or another
    research intent is a new batch. The plan digest covers the units, not the versions."""
    identity: dict[str, JsonValue] = {
        "plan": plan_digest,
        "model": model,
        "corpus": corpus_version,
        "inputs": dict(child_inputs),
    }
    return f"{PARENT_KEY_PREFIX}{thread_id}:{workflow}:{jcs_digest(identity)}"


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
