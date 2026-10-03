"""Production checks for CQ/SHACL, release extraction and computed mapping recipes."""

import json

import pytest

from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.corpus.mapping import MappingField, MappingRecipe
from datamodel_workflow.datamodel.design.checking import DraftEditScope
from datamodel_workflow.datamodel.design.checking import EvidenceRequirements
from datamodel_workflow.runtime.provider import build_provider_execution
from datamodel_workflow.steps.kinds.context import OntologyContext
from datamodel_workflow.steps.kinds.installed import REGISTRY
from datamodel_workflow.pipeline.models import AutomationPolicy
from datamodel_workflow.steps.models import HumanInput
from datamodel_workflow.steps.models import StepServices
from datamodel_workflow.pipeline.runner import RunPorts, run
from datamodel_workflow.runtime.bounded_execution import run_bounded
from tests.pipeline.fixtures import (
    EX,
    accept_result,
    model_response,
    plan_response,
    prepared,
    scripted_service,
)
from tests.support.extraction import extraction_source
from tests.support.extraction_release import release_fixture


async def execute(value, responses, human=None):
    async with scripted_service(responses) as service:
        checkpoints = []

        async def save(checkpoint):
            checkpoints.append(checkpoint)

        result = await run(
            value,
            RunPorts(
                REGISTRY,
                build_provider_execution(service),
                StepServices(run_bounded, accept=accept_result),
                save,
            ),
            human_inputs=human,
        )
        assert result.status == "complete", [
            (c.step_id, c.report) for c in result.checkpoints
        ]
        assert result.checkpoints[-1].result.reference.kind == "accepted"
        assert all(c.report.valid for c in result.checkpoints)
        return result


@pytest.mark.asyncio
async def test_cq_shacl_includes_computed_verification():
    plan = plan_response(annotations=False)
    model = model_response()
    responses = [
        {"questions": plan["questions"]},
        plan,
        {k: model[k] for k in ("summary", "tbox")},
        {k: model[k] for k in ("summary", "abox", "evidence")},
        {k: model[k] for k in ("summary", "shapes")},
        {k: model[k] for k in ("summary", "queries")},
    ]
    human = {
        "review": HumanInput(
            step_id="review",
            actor_id="owner",
            reason="Reviewed the exact sample",
            payload={"decision": "accept"},
        ),
        "accept": HumanInput(
            step_id="accept",
            actor_id="owner",
            reason="Accept checked proposal",
            payload={"operation_id": "cq-accept"},
        ),
    }
    result = await execute(await prepared(REGISTRY, "cq_shacl"), responses, human)
    verification = next(c for c in result.checkpoints if c.step_id == "verify_abox")
    assert verification.turns == ()
    assert verification.result.payload["status"] == "passed"
    assert result.checkpoints[-1].calls_used == 6


@pytest.mark.asyncio
async def test_extraction_under_release_checks_before_acceptance():
    release = release_fixture()
    bound = REGISTRY.codec("release").encode(
        "release", release, StageReport(valid=True)
    )
    document = extraction_source()
    context = OntologyContext(
        base=release.candidate.contract,
        edit=DraftEditScope(target_module_path="core.ttl", owned_namespaces=(EX,)),
        target_module_id="core",
    )
    value = await prepared(
        REGISTRY,
        "extraction",
        documents=(document,),
        bound_inputs={"external.model": bound},
        context=context,
        scope=ThreadScope(project_id="test", owner_id="alice"),
    )
    proposal = {
        "summary": "The exact source states a person",
        "abox": f"<{EX}alice> a <{EX}Person> .",
        "evidence": [
            {
                "subject_iri": EX + "alice",
                "predicate_iri": "http://www.w3.org/1999/02/22-rdf-syntax-ns#type",
                "object": {"kind": "uri", "value": EX + "Person"},
                "source_id": document.source_id,
                "segment_id": "whole",
                "start": 0,
                "end": len(document.text),
                "quote": document.text,
                "basis": "explicit",
            }
        ],
    }
    result = await execute(
        value,
        [proposal],
        {
            "accept": HumanInput(
                step_id="accept",
                actor_id="alice",
                reason="Reviewed the released extraction",
                payload={"operation_id": "extract-accept"},
            )
        },
    )
    assert [c.step_id for c in result.checkpoints] == ["extract", "verify", "accept"]
    assert result.checkpoints[1].result.payload["status"] == "passed"
    assert result.checkpoints[-1].calls_used == 1
    from datamodel_workflow.routes.pipeline_views import extraction
    from datamodel_workflow.extraction.models import ExtractionProposal

    checkpoint = result.checkpoints[0]
    assert checkpoint.check_evidence.dataset_report.shacl.status == "passed"
    view = extraction(
        ExtractionProposal.model_validate_json(json.dumps(proposal)), checkpoint, value
    )
    assert view.checker_report == checkpoint.check_evidence.dataset_report
    assert view.candidate_sha256 == release.candidate.candidate_sha256
    assert (
        extraction(
            ExtractionProposal.model_validate_json(json.dumps(proposal)),
            checkpoint,
            value.model_copy(update={"bound_inputs": {}}),
        ).candidate_sha256
        is None
    )
    assert view.interpretation_present is False and view.turns[-1].raw_response
    interpreted = ExtractionProposal.model_validate_json(
        json.dumps(
            {
                **proposal,
                "evidence": [
                    {
                        **proposal["evidence"][0],
                        "basis": "interpretation",
                        "rationale": "Recorded interpretation",
                    }
                ],
            }
        )
    )
    assert extraction(interpreted, checkpoint, value).interpretation_present is True


@pytest.mark.asyncio
@pytest.mark.parametrize("automatic", [False, True])
async def test_mapping_obeys_automatic_acceptance_checkbox(automatic):
    mapping = MappingRecipe(
        recipe_id="name",
        revision="review:1",
        subject_namespace=EX,
        class_iri=EX + "Person",
        class_evidence_segment_id="header",
        class_rationale="Fixture declares this record a Person",
        fields=(
            MappingField(
                segment_id="header",
                predicate_iri=EX + "name",
                rationale="Record the exact field value",
            ),
        ),
    )
    value = await prepared(
        REGISTRY,
        "map",
        automation=AutomationPolicy(automatic_acceptance=automatic),
        extra_context={
            "mapping": mapping,
            "policy": EvidenceRequirements(interpretation_allowed=True),
        },
    )
    async with scripted_service([]) as service:

        async def save(_checkpoint):
            pass

        result = await run(
            value,
            RunPorts(
                REGISTRY,
                build_provider_execution(service),
                StepServices(run_bounded, accept=accept_result),
                save,
            ),
        )
    assert result.status == ("complete" if automatic else "paused"), [
        (checkpoint.step_id, checkpoint.report) for checkpoint in result.checkpoints
    ]
    assert result.checkpoints[-1].calls_used == 0
    if automatic:
        assert result.checkpoints[-1].result.reference.kind == "accepted"
    else:
        assert result.pending_step_id == "accept"
