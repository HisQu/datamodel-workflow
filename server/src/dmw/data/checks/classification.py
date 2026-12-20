"""The OWL 2 DL checks (ADR-0049 decision 7): consistency and unsatisfiable classes, decided by an
OWL 2 DL classification of the ontology as read, apart from OWL 2 RL's checks.

- **The ontology as read** (design.md §7, the DL-safe input): the model and the held
  vocabularies, never the data, shapes, test data or context graphs. Each result names the
  sources it holds for and what the engine read past (`ClassifiedOntology`), so no answer reads
  as a bare "consistent".
- **Undecided is never a pass.** What the engine leaves undecided is `cannot_run` (`UNDECIDED`)
  with its reason; an unsatisfiable class it lists is entailed even then, so it fails.
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

from dmw.data.checks.outcomes import cannot_run_result, finished_result, plural
from dmw.kernel.checks import (
    DL_CONSISTENCY_CHECK_ID,
    DL_UNSATISFIABLE_CLASSES_CHECK_ID,
    CannotRunReason,
    CheckFinding,
    CheckKind,
    ClassifiedOntology,
    FindingSeverity,
)

if TYPE_CHECKING:
    from dmw.data.checks.dataset.ports import DlClassification
    from dmw.data.checks.outcomes import CheckLimits
    from dmw.kernel.checks import CheckResult

_CLASSES = ("unsatisfiable class", "unsatisfiable classes")


def dl_results(
    answer: DlClassification, sources: tuple[str, ...], limits: CheckLimits
) -> tuple[CheckResult, CheckResult]:
    """The consistency and unsatisfiable-classes results of one classification of `sources`."""
    classified = ClassifiedOntology(sources=sources, left_out=answer.left_out)
    why = "; ".join(answer.incomplete) or "the engine gave no reason"
    by = f"OWL 2 DL ({answer.procedure}), for the ontology as read"
    if answer.consistent is None:
        consistency = cannot_run_result(
            DL_CONSISTENCY_CHECK_ID,
            CheckKind.CONSISTENCY,
            CannotRunReason.UNDECIDED,
            f"Consistency not decided by {by}: {why}.",
        )
    else:
        consistency = finished_result(
            DL_CONSISTENCY_CHECK_ID,
            CheckKind.CONSISTENCY,
            summary=f"{'Consistent' if answer.consistent else 'Inconsistent'} under {by}.",
            findings=()
            if answer.consistent
            else (_finding("The ontology has no model under OWL 2 DL.", None),),
            maximum_listed=limits.maximum_findings_per_check,
        )
    if answer.consistent is False:
        classes = cannot_run_result(
            DL_UNSATISFIABLE_CLASSES_CHECK_ID,
            CheckKind.UNSATISFIABLE_CLASSES,
            CannotRunReason.INVALID_INPUT,
            "The ontology is inconsistent, so no class can have an instance.",
        )
    elif answer.unsatisfiable or (answer.complete and answer.consistent is not None):
        more = "" if answer.complete else f" There may be more: {why}."
        classes = finished_result(
            DL_UNSATISFIABLE_CLASSES_CHECK_ID,
            CheckKind.UNSATISFIABLE_CLASSES,
            summary=f"{plural(len(answer.unsatisfiable), *_CLASSES)} found by {by}.{more}",
            findings=tuple(
                _finding(f"<{iri}> can have no instance.", f"<{iri}>")
                for iri in answer.unsatisfiable
            ),
            maximum_listed=limits.maximum_findings_per_check,
        )
    else:
        classes = cannot_run_result(
            DL_UNSATISFIABLE_CLASSES_CHECK_ID,
            CheckKind.UNSATISFIABLE_CLASSES,
            CannotRunReason.UNDECIDED,
            f"Unsatisfiable classes not decided by {by}: {why}.",
        )
    return replace(consistency, classified=classified), replace(classes, classified=classified)


def _finding(message: str, focus: str | None) -> CheckFinding:
    return CheckFinding(
        message=message,
        severity=FindingSeverity.VIOLATION,
        focus=focus,
        rule=None,
        involved_triples=(),
    )
