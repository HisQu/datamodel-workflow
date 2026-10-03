"""Verification cannot turn failed or unassessed checks into valid results."""

import pytest
from datamodel_workflow.core.artifacts import artifact_ref
from datamodel_workflow.steps.kinds.verify_abox import VerificationResult, check
from datamodel_workflow.steps.models import StepFrame, StepServices
from datamodel_workflow.datamodel.validation.models import (
    DatasetCheckReport,
    SectionResult,
)


@pytest.mark.asyncio
@pytest.mark.parametrize("status", ["failed", "unassessed"])
async def test_verification_status_must_pass(status):
    passed = SectionResult("passed", "checked")
    report = DatasetCheckReport(
        "a" * 64, {}, passed, passed, passed, passed, passed, (), passed
    )
    result = VerificationResult(
        status=status,
        tbox=artifact_ref("model", "model", {}),
        abox=artifact_ref("extract", "extraction", {}),
        shacl=artifact_ref("model", "model", {}),
        contract_report=report,
    )
    checked = await check(
        result, StepFrame({}, {}, StepServices(lambda *args, **kwargs: None))
    )
    assert not checked.valid
    assert tuple(issue.code for issue in checked.issues) == (
        "pipeline.verification_not_passed",
    )


def test_release_contract_uses_verified_bound_authority(monkeypatch):
    from types import SimpleNamespace
    from datamodel_workflow.steps.kinds import extract

    authority = object()
    release = SimpleNamespace(candidate=SimpleNamespace(contract=authority))
    checked = []
    monkeypatch.setattr(extract, "verify_release", checked.append)
    frame = SimpleNamespace(
        inputs={"model": SimpleNamespace(reference=SimpleNamespace(kind="release"))},
        value=lambda port, schema: release,
    )
    assert extract.model_contract(frame) is authority
    assert checked == [release]


@pytest.mark.asyncio
async def test_extraction_verification_rejects_unrelated_model_bindings():
    from datamodel_workflow.core.errors import InvalidRequest
    from datamodel_workflow.core.reports import StageReport
    from datamodel_workflow.steps.models import StepResult
    from datamodel_workflow.steps.kinds.verify_abox import produce

    def result(producer, kind):
        return StepResult(
            reference=artifact_ref(producer, kind, {}),
            payload={},
            report=StageReport(valid=True),
        )

    frame = StepFrame(
        {
            "tbox": result("one", "release"),
            "shacl": result("other", "release"),
            "abox": result("extract", "extraction"),
        },
        {},
        StepServices(lambda *args, **kwargs: None),
    )
    with pytest.raises(InvalidRequest) as rejected:
        await produce(frame)
    assert rejected.value.code == "pipeline.verification_model"
