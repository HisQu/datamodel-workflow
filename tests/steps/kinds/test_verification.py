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
    from datamodel_workflow.steps.kinds import extract
    from datamodel_workflow.extraction import release as authority
    from datamodel_workflow.core.reports import StageReport
    from datamodel_workflow.steps.kinds.installed import REGISTRY
    from tests.support.extraction_release import release_fixture

    release = release_fixture()
    result = REGISTRY.codec("release").encode(
        "released_model", release, StageReport(valid=True)
    )
    checked = []
    verify = authority.verify_release

    def observe(value):
        verify(value)
        checked.append(value)

    monkeypatch.setattr(authority, "verify_release", observe)
    frame = StepFrame({"model": result}, {}, StepServices(lambda *args, **kwargs: None))
    assert extract.model_contract(frame) == release.candidate.contract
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
