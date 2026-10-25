"""Superseding is explicit; old decisions retain their serialized fields."""

from dmw.data import CurationDecision, CurationDecisionKind, CurationState
from dmw.data.knowledge.domain.curation import CURATION_STATE_MACHINE
from dmw.kernel.ids import generate_uuid7
from tests.data.knowledge import fictional_facts as fictional


def test_old_decisions_do_not_gain_a_null_superseded_by_field() -> None:
    decision = CurationDecision(
        decision_id=str(generate_uuid7()),
        extraction=str(fictional.agent_facts().source),
        kind=CurationDecisionKind.ACCEPT,
        curator=fictional.REVIEWER,
        comment="",
        at=fictional.AT,
    )
    assert "superseded_by" not in decision.model_dump(mode="json")
    assert (
        CURATION_STATE_MACHINE.apply(CurationState.PROPOSED, CurationDecisionKind.SUPERSEDE)
        is CurationState.SUPERSEDED
    )
