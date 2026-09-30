"""Every selected evidence contract obeys the same project/corpus boundary."""

from __future__ import annotations

import pytest

from datamodel_workflow.content_hash import json_sha256
from datamodel_workflow.generation.examples import AcceptedExampleGroup, Example
from datamodel_workflow.generation.modelling_inputs import (
    ModellingInput, PriorModellingProposal, SelectedCQs,
)
from datamodel_workflow.generation.saved_artifacts import SelectedSavedArtifact
from datamodel_workflow.generation.stages.assessments import SavedArtifactOrigin
from datamodel_workflow.generation.stages.modelling import CQProposal
from tests.support.modelling import cq_response, modelling_inputs


@pytest.mark.parametrize("evidence_family", ("cqs", "saved_artifact", "prior", "example"))
@pytest.mark.parametrize("outside", ({"project_id": "outside"}, {"corpus_id": "outside"}))
def test_selected_evidence_scope_is_shared_without_changing_selection_authority(
    evidence_family, outside,
) -> None:
    inputs = modelling_inputs()
    source = inputs.sources[0]
    proposal = CQProposal.model_validate_json(cq_response())
    proposal_hash = json_sha256(proposal.model_dump(mode="json"))
    reference = source.document.model_copy(update=outside)
    if evidence_family == "cqs":
        changes = {"selected_cqs": SelectedCQs(
            thread_id="previous", decision_item_id="decision", result_sha256=proposal_hash,
            proposal=proposal, evidence_documents=(reference,),
        )}
        message = "selected CQ evidence"
    elif evidence_family == "saved_artifact":
        changes = {"selected_artifacts": (SelectedSavedArtifact(
            alias="questions", kind="cqs", proposal=proposal,
            origin=SavedArtifactOrigin(thread_id="previous", attempt_id="attempt",
                                       item_id="draft", stage_id="questions", sha256=proposal_hash),
            evidence_documents=(reference,),
        ),)}
        message = "selected saved artifact evidence"
    elif evidence_family == "prior":
        changes = {"prior_proposal": PriorModellingProposal(
            artifact_ref="previous/draft", cqs=proposal, evidence_documents=(reference,),
        ), "correction": "Keep the saved questions."}
        message = "prior modelling evidence"
    else:
        example = Example(
            document=source.document, source_text=source.text, accepted_output={},
            snapshot_sha256=inputs.snapshot.closure_sha256, score=0.5,
            evidence_documents=(reference,),
        )
        changes = {"example_groups": (AcceptedExampleGroup(
            task="annotation", examples=(example,), requested_count=1, selection_reason="selected",
        ),)}
        message = "accepted example evidence"
    with pytest.raises(ValueError, match=message):
        ModellingInput.model_validate_json(inputs.model_copy(update=changes).model_dump_json())
