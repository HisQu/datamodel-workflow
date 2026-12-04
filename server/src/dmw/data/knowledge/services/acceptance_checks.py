"""The checks results pass before they are accepted (E3; workflow design proposal section 9;
WI-8.2, WI-8.3): one result in its acceptance step, or every part of an assembled vita.

Module B's check of instance data runs on the results' statements together, at their one data
model version. It is the check a submission and a person's edit pass: the terms gate, then
one run of the engine in its order, the reasoning on the closure of the asked profile first
(today OWL 2 RL only; another profile cannot run, R8), then the shapes. Here each
statement's claim goes with it, so an interpretive one blocks (R6): it was recorded and
shown, and is never accepted.

A logical inconsistency blocks, and so does a shapes violation. A check that could not run
blocks too, as `cannot_run`, and so does a report without the reasoning (`acceptance_gate`):
never a pass. A person may try again, since an engine stop may pass on a second run.

Parts checked together are the parts of one vita. Where they share a local name they name
the same individual, as the assembly says (Q-118), so a contradiction between parts is
found. Annotations state nothing of the data model, so nothing is checked for them. Without
module B's checker nothing can be checked, so nothing is accepted.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.kernel.checks import CheckStatus
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.refs import CollectionVersionRef

if TYPE_CHECKING:
    from collections.abc import Sequence

    from pydantic import JsonValue

    from dmw.data.knowledge.domain.curation import ExtractionRecord
    from dmw.data.knowledge.services.release_sources import ReleaseSources
    from dmw.kernel.checks import ReasoningProfile

_LISTED_PROBLEMS: Final = 50
"""Problems a refusal names, as a submission's refusal does."""


async def require_checks_pass(
    checker: ReleaseSources | None,
    records: Sequence[ExtractionRecord],
    reasoning_profile: ReasoningProfile | None = None,
) -> None:
    """Return if the instance data of `records`, checked together in `reasoning_profile`
    (the engine's own when `None`, R8), passes; else raise `acceptance_blocked_by_checks`
    with what blocks it."""
    instance = [
        (str(record.facts.key), data)
        for record in records
        if (data := record.facts.instance_data) is not None
    ]
    if not instance:
        return
    models = {data.model for _, data in instance}
    if len(models) != 1:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "Results written against different data model versions are not checked together.",
            details={"models": ", ".join(sorted(models))},
        )
    owners = [(key, index) for key, data in instance for index in range(len(data.statements))]
    statements = [statement for _, data in instance for statement in data.statements]
    extractions = [key for key, _ in instance]
    if checker is None:
        raise _blocked(
            CheckStatus.CANNOT_RUN, extractions, [_problem(None, "No data model checker is here.")]
        )
    checked = await checker.check_instance_data(
        CollectionVersionRef.parse(models.pop()),
        ["\n".join(statement.triples) for statement in statements],
        claims=[statement.claim for statement in statements],
        reasoning_profile=reasoning_profile,
    )
    if checked.status is not CheckStatus.PASSED:
        problems = [
            _problem(
                None if problem.statement is None else owners[problem.statement], problem.reason
            )
            for problem in checked.problems[:_LISTED_PROBLEMS]
        ]
        raise _blocked(
            checked.status,
            extractions,
            problems or [_problem(None, "The reasoning did not run on this result.")],
        )


def _problem(owner: tuple[str, int] | None, reason: str) -> JsonValue:
    """One problem, with the result and the statement in it (counting from 0) it is about."""
    return {
        "extraction": None if owner is None else owner[0],
        "index": None if owner is None else owner[1],
        "reason": reason,
    }


def _blocked(
    status: CheckStatus, extractions: Sequence[str], problems: Sequence[JsonValue]
) -> DmwError:
    message = (
        "The checks could not run on this result, so it cannot be accepted yet. Try again, "
        "or reject it."
        if status is CheckStatus.CANNOT_RUN
        else "This result fails its checks: correct it, or reject it."
    )
    extraction_values: list[JsonValue] = list(extractions)
    problem_values: list[JsonValue] = list(problems)
    return DmwError(
        ErrorCode.ACCEPTANCE_BLOCKED_BY_CHECKS,
        message,
        details={
            "status": status.value,
            "extractions": extraction_values,
            "problems": problem_values,
        },
    )
