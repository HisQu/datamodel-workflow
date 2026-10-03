"""Question changes use stable identities and keep generated reasoning distinct."""

from datamodel_workflow.core.artifacts import artifact_ref
from datamodel_workflow.datamodel.design.proposals import (
    CQProposal,
    PlanProposal,
    ProposedQuestion,
)
from datamodel_workflow.datamodel.design.revisions import RevisionReason, proposal_diff


def question(identity, text="Who?", rationale="Research purpose"):
    return ProposedQuestion(id=identity, question=text, rationale=rationale)


def test_added_revised_dropped_and_plan_context_preserve_originals():
    before = CQProposal(
        questions=(question("kept"), question("changed"), question("dropped"))
    )
    after = PlanProposal(
        summary="Revised design",
        questions=(question("kept"), question("changed", "Where?"), question("added")),
        unresolved=("Unknown date",),
    )
    old_bytes, new_bytes = before.model_dump_json(), after.model_dump_json()
    old_ref, new_ref = (
        artifact_ref("cq", "cqs", before),
        artifact_ref("plan", "plan", after),
    )
    reason = RevisionReason(
        step_id="edit", actor_id="historian", reason="Focus on places"
    )
    diff = proposal_diff(old_ref, before, new_ref, after, reason)
    assert [(change.question_id, change.kind) for change in diff.changes] == [
        ("added", "added"),
        ("changed", "revised"),
        ("dropped", "dropped"),
    ]
    assert diff.before == old_ref and diff.after == new_ref
    assert diff.reason == reason
    assert diff.changes[-1].before.rationale == "Research purpose"
    assert diff.changes[-1].after is None
    assert diff.after_summary == "Revised design" and diff.after_unresolved == (
        "Unknown date",
    )
    assert (
        before.model_dump_json() == old_bytes and after.model_dump_json() == new_bytes
    )
    assert diff.authority == "draft_comparison"


def test_unknown_edit_reason_stays_unknown_and_reordering_is_not_revision():
    before = CQProposal(questions=(question("first"), question("second")))
    after = CQProposal(questions=(question("second"), question("first")))
    diff = proposal_diff(
        artifact_ref("cq", "cqs", before),
        before,
        artifact_ref("cq", "cqs", after),
        after,
    )
    assert diff.reason is None and diff.changes == ()
