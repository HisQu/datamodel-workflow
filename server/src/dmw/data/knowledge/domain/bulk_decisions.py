"""Which results one bulk decision leaves out, to be decided each on its own (#100, #180). Pure.

Johannes, 13 Nov 19:58, answered "Yes": bulk acceptance is an explicit decision of a curator
on results that are selected and checked; no automatic acceptance policy; an uncertain result
stays unresolved, never accepted or rejected in bulk. So a result is left out, and stays open,
when it is decided already, holds an ambiguous statement, would close another proposal of its
lineage (which only its own decision confirms), or failed its checks or could not be checked.
The read that lists the results and module D's write ask the same rule.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, override

from dmw.data.knowledge.domain.curation import CurationState
from dmw.data.knowledge.domain.lineages import proposals_to_supersede
from dmw.kernel.action_decisions import DecisionRefusal, RefusalConcern
from dmw.kernel.checks import CheckStatus, ClaimKind
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.data.knowledge.domain.curation import BulkMark, CurationDecision, ExtractionRecord


class BulkDecisionRefusal(DecisionRefusal):
    """Why a result is left out of a bulk decision and stays open, to be decided on its own."""

    RESULT_DECIDED = "result_decided"
    """It holds an accept or reject already."""
    UNCERTAIN_STATEMENT = "uncertain_statement"
    """A statement the passage may say but leaves ambiguous (`ClaimKind.UNRESOLVED`)."""
    CLOSES_OTHER_PROPOSALS = "closes_other_proposals"
    """Accepting it would close other proposals of its lineage, which its own decision
    confirms first."""
    FAILS_ITS_CHECKS = "fails_its_checks"
    """Its acceptance checks found a problem in it."""
    CHECKS_CANNOT_RUN = "checks_cannot_run"
    """Its acceptance checks could not run on it."""

    @property
    @override
    def concern(self) -> RefusalConcern:
        return RefusalConcern.STATE


def bulk_refusal(
    record: ExtractionRecord, lineage: Sequence[ExtractionRecord]
) -> BulkDecisionRefusal | None:
    """Why the result may not be decided together with others, or `None`. `lineage`: every
    record of its lineage, as accepting it reads them. Its checks are asked apart
    (`checks_refusal`), as they run only when the curator checks the selection."""
    if record.state is not CurationState.PROPOSED:
        return BulkDecisionRefusal.RESULT_DECIDED
    data = record.facts.instance_data
    if data is not None and any(s.claim is ClaimKind.UNRESOLVED for s in data.statements):
        return BulkDecisionRefusal.UNCERTAIN_STATEMENT
    if proposals_to_supersede(record, lineage):
        return BulkDecisionRefusal.CLOSES_OTHER_PROPOSALS
    return None


def replay_refusal(recorded: CurationDecision, bulk: BulkMark) -> BulkDecisionRefusal | None:
    """Why `bulk` may not take up the decision its answer key holds: one written without this
    mark, on the result's own screen or by another decision together, is not this one's."""
    return BulkDecisionRefusal.RESULT_DECIDED if recorded.bulk != bulk else None


def refused_together(record: ExtractionRecord, refusal: BulkDecisionRefusal) -> DmwError:
    """The refusal of a result in a bulk decision that may no longer go with the others: it
    stays open, to be decided on its own."""
    return DmwError(
        ErrorCode.ILLEGAL_STATE_TRANSITION,
        "This result changed since it was checked: decide it on its own.",
        details={"extraction": str(record.facts.key), "refusal": refusal.value},
    )


def checks_refusal(status: CheckStatus) -> BulkDecisionRefusal | None:
    """Why its acceptance checks leave the result out: a pass leaves it in."""
    if status is CheckStatus.PASSED:
        return None
    if status is CheckStatus.CANNOT_RUN:
        return BulkDecisionRefusal.CHECKS_CANNOT_RUN
    return BulkDecisionRefusal.FAILS_ITS_CHECKS
