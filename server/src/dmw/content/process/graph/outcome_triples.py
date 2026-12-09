"""What a Workflow promises (W-22) in the process ontology. Pure.

A Workflow version `dmwp:outcomeCondition` each of its conditions, `<version>/outcome/<n>`
from 1, typed with its kind's class. A condition `dmwp:readsOutput` the output part of the
workflow step it tests, `<version>/steps/<key>/outputs/<part>`: the same node a data link
from that part has. A choice condition reads the part `choice` and adds the option it expects
(`dmwp:expectedChoice`); a choice of a sub-workflow use reads the export it names. Whether a
run met them is the run's, never the version's.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.content.process.graph.vocabulary import DMWP
from dmw.content.process.steps import OutputPartName
from dmw.content.process.workflow_outcomes import ChoiceMade
from dmw.kernel.checks import CheckStatus
from dmw.kernel.instance_iris import workflow_step_of
from dmw.kernel.rdf import Literal
from dmw.kernel.rdf_vocabularies import P_PLAN, RDF_TYPE

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Mapping

    from dmw.content.process.graph.declaration_triples import Statement
    from dmw.content.process.workflow_outcomes import OutcomeCondition
    from dmw.kernel.rdf import Iri

OUTCOME_CONDITION_CLASSES: Final[Mapping[str, Iri]] = {
    "check_passes": DMWP.term("CheckPassesCondition"),
    "change_set_merged": DMWP.term("ChangeSetMergedCondition"),
    "choice_made": DMWP.term("ChoiceMadeCondition"),
}
"""What a Workflow promises, by its outcome condition's `kind` (W-22)."""

CHECK_OUTCOMES: Final[Mapping[CheckStatus, Iri]] = {
    CheckStatus.PASSED: DMWP.term("CheckPassed"),
    CheckStatus.FAILED: DMWP.term("CheckFailed"),
    CheckStatus.CANNOT_RUN: DMWP.term("CheckCannotRun"),
    CheckStatus.NOT_CHECKED: DMWP.term("CheckNotChecked"),
}
"""How a check or a check run came out, as the check engine records it: what a merge's
provenance states of the checks of the head it merged, and what a check-passes condition
reads."""


def outcome_statements(subject: Iri, conditions: Iterable[OutcomeCondition]) -> Iterator[Statement]:
    """The statements of the outcome conditions of the Workflow version `subject`."""
    for position, condition in enumerate(conditions, 1):
        node = subject.child("outcome", str(position))
        yield subject, DMWP.term("outcomeCondition"), node
        yield node, RDF_TYPE, OUTCOME_CONDITION_CLASSES[condition.kind]
        # A choice of a sub-workflow reads the export holding it (ADR-0043 D7).
        part = condition.part or OutputPartName.CHOICE.value
        producer = workflow_step_of(subject, condition.step)
        output = producer.child("outputs", part)
        yield output, RDF_TYPE, DMWP.term("Parameter")
        yield output, DMWP.term("key"), Literal(part)
        yield output, P_PLAN["isOutputVarOf"], producer
        yield node, DMWP.term("readsOutput"), output
        if isinstance(condition, ChoiceMade):
            yield node, DMWP.term("expectedChoice"), Literal(condition.choice)
