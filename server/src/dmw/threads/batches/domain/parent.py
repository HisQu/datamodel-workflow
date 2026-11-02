"""A batch run by a Workflow step, and what makes its parts current (E4).

A Run's `run_plan_units@1` step starts one batch for its reviewed plan and unit Workflow
and waits while it runs. The batch holds the step turn's claim (`ParentStep.token`): its
rounds renew the lease, and once it is final it records the turn's result with that token.
A newer claim, taken over after a stop, replaces the older one; never the reverse.

Which parts are current is `extraction_planning.currency`'s pure rule.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.kernel.json_forms import jcs_digest
from dmw.threads.domain.values import ThreadIdText, ThreadsModel, TurnIdText

if TYPE_CHECKING:
    from collections.abc import Mapping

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
