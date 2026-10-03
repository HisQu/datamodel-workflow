"""One run service selects all full checks, including result checks after edits."""

import json
from dataclasses import replace

import pytest

from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.extraction.models import ExtractionProposal
from datamodel_workflow.datamodel.design import model_checks, verification
from datamodel_workflow.datamodel.design.artifacts import (
    ABoxProposal,
    SHACLProposal,
    TBoxProposal,
)
from datamodel_workflow.datamodel.design.checking import EvidenceRequirements
from datamodel_workflow.datamodel.design.proposals import ModelProposal, PlanProposal
from datamodel_workflow.pipeline.models import RecipeStep
from datamodel_workflow.pipeline.recipes import bundled_recipe
from datamodel_workflow.pipeline.runner import RunPorts, run
from datamodel_workflow.runtime.provider import build_provider_execution
from datamodel_workflow.steps.kinds import extract, model, verify_abox
from datamodel_workflow.steps.kinds.context import SourcesContext
from datamodel_workflow.steps.kinds.installed import REGISTRY
from datamodel_workflow.steps.models import HumanInput, StepFrame, StepServices
from datamodel_workflow.datamodel.validation.models import RdfTerm
from tests.pipeline.fixtures import (
    SOURCE,
    SCOPE,
    model_response,
    ontology_context,
    plan_response,
    prepared,
    scripted_service,
    source_document,
)
from tests.support.store_check import reply, selection


def local(function, args, **options):
    return function(*args, **(options.get("kwargs") or {}))


def services(selected, requests, reasoning_failure=None):
    def execute(request):
        requests.append(request)
        if request.operation == "reasoning" and reasoning_failure:
            return (
                reply(request, logical_consistent=False)
                if reasoning_failure == "logical_failure"
                else reply(request, unsupported=("unsupported axiom",))
            )
        return (
            reply(request, observed_ask=True)
            if request.operation == "query"
            else reply(request)
        )

    selected_store = selection(execute, scope=SCOPE) if selected else None
    if selected_store is not None and reasoning_failure:
        selected_store = replace(selected_store, require_reasoning=True)
    return StepServices(local, store_selection=selected_store)


def spy_checker(monkeypatch, module, name, expected, calls):
    original = getattr(module, name)

    def checked(value, **kwargs):
        assert kwargs["store_selection"] is expected
        calls.append(value)
        return original(value, **kwargs)

    monkeypatch.setattr(module, name, checked)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "selected,reasoning_failure",
    [(False, None), (True, None), (True, "logical_failure"), (True, "unsupported")],
)
@pytest.mark.parametrize(
    "kind", ["model", "extract", "verify_draft", "verify_extraction"]
)
async def test_full_step_checks_share_selected_service(
    monkeypatch, selected, kind, reasoning_failure
):
    requests, calls = [], []
    service = services(selected, requests, reasoning_failure)
    context = ontology_context()
    proposal = ModelProposal.model_validate_json(json.dumps(model_response()))
    extraction = ExtractionProposal.model_validate_json(
        json.dumps(
            {key: model_response()[key] for key in ("summary", "abox", "evidence")}
        )
    )

    extraction = extraction.model_copy(
        update={
            "evidence": (
                *extraction.evidence,
                extraction.evidence[0].model_copy(
                    update={
                        "predicate_iri": "http://www.w3.org/1999/02/22-rdf-syntax-ns#type",
                        "object": RdfTerm("uri", "https://example.test/Person"),
                    }
                ),
            )
        }
    )

    def encode(producer, value):
        return REGISTRY.codec(producer).encode(producer, value, StageReport(valid=True))

    authority = encode("model", proposal)
    inputs = {
        "plan": encode(
            "plan", PlanProposal.model_validate_json(json.dumps(plan_response(False)))
        )
    }
    if kind == "verify_draft":
        inputs = {
            "tbox": encode("tbox", TBoxProposal(summary="Fixture", tbox=proposal.tbox)),
            "abox": encode(
                "abox",
                ABoxProposal(
                    summary="Fixture", abox=proposal.abox, evidence=proposal.evidence
                ),
            ),
            "shacl": encode(
                "shacl", SHACLProposal(summary="Fixture", shapes=proposal.shapes)
            ),
        }
    elif kind == "verify_extraction":
        inputs = {
            "tbox": authority,
            "shacl": authority,
            "abox": encode("extraction", extraction),
        }
    elif kind == "extract":
        inputs = {"model": authority}
    frame = StepFrame(
        inputs,
        {
            "ontology": context.model_dump(mode="json"),
            "sources": SourcesContext(documents=(source_document(),)).model_dump(
                mode="json"
            ),
            "policy": EvidenceRequirements().model_dump(mode="json"),
        },
        service,
    )
    module, name = {
        "model": (model_checks, "run_check"),
        "extract": (extract, "run_check"),
        "verify_draft": (verification, "run_check_with_applicability"),
        "verify_extraction": (verify_abox, "run_check"),
    }[kind]
    spy_checker(monkeypatch, module, name, service.store_selection, calls)
    if kind == "model":
        checked = await model.check(proposal, frame)
    elif kind == "extract":
        checked = await extract.check(extraction, frame)
    else:
        verification_result = await verify_abox.produce(frame)
        checked = await verify_abox.check(verification_result, frame)
    if reasoning_failure:
        assert not checked.valid
        if kind in {"model", "extract"}:
            assert any(
                issue.code == "validation.store." + reasoning_failure
                and issue.location.startswith("store.reasoning.")
                for issue in checked.issues
            )
        else:
            assert checked.issues[0].code == "pipeline.verification_not_passed"
    else:
        assert checked.valid
    assert len(calls) == 1
    assert bool(requests) is selected
    assert all(request.scope == SCOPE for request in requests)


@pytest.mark.asyncio
async def test_edit_rechecks_model_with_same_selected_service(monkeypatch):
    requests, calls = [], []
    service = services(True, requests)
    spy_checker(monkeypatch, model_checks, "run_check", service.store_selection, calls)
    recipe = bundled_recipe("ner_opa", SOURCE)
    recipe = recipe.model_copy(
        update={
            "steps": (
                *recipe.steps[:3],
                RecipeStep(id="edit", kind="edit", inputs={"target": "turtle"}),
            )
        }
    )
    value = await prepared(REGISTRY, recipe=recipe)
    edited = ModelProposal.model_validate_json(json.dumps(model_response())).model_copy(
        update={"summary": "Reviewed wording"}
    )

    async def save(_checkpoint):
        pass

    async with scripted_service(
        [
            'Header:\nEntities: [Person: "Alice"]\nSubentries:',
            plan_response(),
            model_response(),
        ]
    ) as provider:
        result = await run(
            value,
            RunPorts(REGISTRY, build_provider_execution(provider), service, save),
            human_inputs={
                "edit": HumanInput(
                    step_id="edit",
                    actor_id="owner",
                    reason="Clarify summary",
                    payload=edited.model_dump(mode="json"),
                ),
            },
        )
    assert result.status == "invalid"
    assert result.checkpoints[-1].step_id == "edit"
    assert not result.checkpoints[-1].report.valid
    assert result.checkpoints[-1].result.report == result.checkpoints[-1].report
    assert result.checkpoints[-1].result.reference.producer_id == "edit"
    assert result.checkpoints[-1].check_evidence is not None
    assert (
        result.checkpoints[-1].result.check_evidence
        == result.checkpoints[-1].check_evidence
    )
    assert result.checkpoints[-1].check_evidence.dataset_report is not None
    assert any(
        issue.code == "contract_check_failed"
        for issue in result.checkpoints[-1].report.issues
    )
    assert len(calls) == 2
    assert requests
