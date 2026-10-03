"""The durable worker and local CLI check the same frozen contract and policy."""

import json
import subprocess
import sys
from dataclasses import asdict, replace
from pathlib import Path

import pytest

from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.extraction.candidate import prepare_candidate
from datamodel_workflow.extraction.models import ExtractionProposal
from datamodel_workflow.extraction.release import release_identity
from datamodel_workflow.pipeline.models import Recipe, RecipeStep
from datamodel_workflow.pipeline.runner import RunPorts
from datamodel_workflow.runtime.bounded_execution import run_bounded
from datamodel_workflow.runtime.pipeline_storage import PipelineStore
from datamodel_workflow.runtime.provider import build_provider_execution
from datamodel_workflow.steps.kinds.installed import REGISTRY
from datamodel_workflow.steps.models import StepServices
from datamodel_workflow.threads.pipeline import PipelineWorker, StatusBody
from datamodel_workflow.datamodel.validation.models import ValidationPolicy
from tests.pipeline.fixtures import Database, SOURCE, prepared, rdf
from tests.support.extraction import extraction_source
from tests.support.extraction_release import release_fixture


def write_check_job(directory, value):
    """Write the same input bytes with job-local paths, retaining logical source IDs."""
    job = asdict(value)

    def write_input(item):
        if item is None:
            return None
        path = directory / item.path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(item.content)
        raw = asdict(item)
        del raw["content"]
        return raw

    job["modules"] = [write_input(item) for item in value.modules]
    job["abox"] = write_input(value.abox)
    job["shapes"] = write_input(value.shapes)
    job["candidate_shape_modules"] = [
        write_input(item) for item in value.candidate_shape_modules
    ]
    job["cq_catalogues"] = {
        identity: write_input(item) for identity, item in value.cq_catalogues.items()
    }
    manifest = job.pop("manifest_json")
    if manifest is not None:
        (directory / "manifest.json").write_bytes(manifest)
        job["manifest_path"] = "manifest.json"
    path = directory / "job.json"
    path.write_text(json.dumps(job), encoding="utf-8")
    return path


@pytest.mark.asyncio
@pytest.mark.parametrize("required_robot", [False, True])
async def test_cli_and_worker_agree_on_frozen_release_contract(
    tmp_path, required_robot
):
    release = release_fixture()
    contract = replace(
        release.candidate.contract,
        policy=ValidationPolicy(require_shapes=True, require_robot=required_robot),
    )
    # The policy is part of the frozen release identity, so rebuild the candidate/release.
    release = release.model_copy(
        update={
            "candidate": prepare_candidate(
                contract,
                recipe_source=release.candidate.recipe_source,
                model_origin=release.candidate.model_origin,
                execution_policy=release.candidate.execution_policy,
            )
        }
    )
    release = release.model_copy(update={"release_sha256": release_identity(release)})
    model = REGISTRY.codec("release").encode(
        "release", release, StageReport(valid=True)
    )
    extraction = ExtractionProposal(
        summary="Named source person",
        abox="<https://example.test/alice> a <https://example.test/Person> .",
        evidence=(),
    )
    data = REGISTRY.codec("extraction").encode(
        "data", extraction, StageReport(valid=True)
    )
    recipe = Recipe(
        id="verify-contract",
        source=SOURCE,
        external_inputs={"model": "release", "data": "extraction"},
        steps=(
            RecipeStep(
                id="verify",
                kind="verify_abox",
                inputs={
                    "tbox": "external.model",
                    "shacl": "external.model",
                    "abox": "external.data",
                },
            ),
            RecipeStep(id="review", kind="review", inputs={"target": "verify"}),
        ),
    )
    source = extraction_source()
    preparation = await prepared(
        REGISTRY,
        name="extraction",
        recipe=recipe,
        documents=(source,),
        scope=ThreadScope(project_id=release.project_id, owner_id=release.owner_id),
        bound_inputs={"external.model": model, "external.data": data},
    )
    store = PipelineStore(Database())
    queued = await store.enqueue(preparation, branch="main")
    claimed = await store.append(
        queued,
        StatusBody(status="running"),
        actor_id="dmw",
        changes={"status": "running", "claim_token": "claim"},
    )

    async def ports(_preparation, _thread, save):
        return RunPorts(
            REGISTRY, build_provider_execution(None), StepServices(run_bounded), save
        )

    outcome = await PipelineWorker(store, ports).execute(claimed)
    checked = outcome.checkpoints[0].result.payload["contract_report"]
    exact = replace(contract, abox=rdf("extracted-record.ttl", extraction.abox))
    process = subprocess.run(
        [
            sys.executable,
            str(Path(__file__).resolve().parents[3] / "scripts" / "check_datamodel.py"),
            str(write_check_job(tmp_path, exact)),
        ],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert process.returncode == int(required_robot), (process.stderr, process.stdout)
    result = json.loads(process.stdout)
    assert {key: result[key] for key in checked} == checked
    assert result["blocking"] is required_robot
    assert result["robot"]["status"] == ("unavailable" if required_robot else "skipped")
    assert result["shape_syntax"]["status"] == result["shacl"]["status"] == "passed"
