"""Shared genuinely unreleased pilot lifecycle, using ordinary core/worker paths."""

import json
from datamodel_workflow.corpus.mapping import MappingRecipe, MappingField
from datamodel_workflow.datamodel.design.checking import EvidenceRequirements


from datamodel_workflow.core.artifacts import SavedArtifactOrigin
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.extraction.candidate import prepare_candidate
from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.datamodel.design.proposals import ModelProposal
from datamodel_workflow.datamodel.design.checking import DraftEditScope
from datamodel_workflow.pipeline.models import RecipeStep, AutomationPolicy
from datamodel_workflow.pipeline.recipes import load_recipe
from datamodel_workflow.pipeline.results import StoredResult
from datamodel_workflow.pipeline.runner import RunPorts
from datamodel_workflow.runtime.bounded_execution import run_bounded
from datamodel_workflow.runtime.pipeline_release import (
    PipelineRelease,
    ReleasePreparation,
)
from datamodel_workflow.runtime.pipeline_results import PipelineResults
from datamodel_workflow.runtime.pipeline_storage import PipelineStore
from datamodel_workflow.runtime.provider import build_provider_execution
from datamodel_workflow.steps.kinds.context import OntologyContext
from datamodel_workflow.steps.kinds.extract import model_contract
from datamodel_workflow.steps.kinds.installed import REGISTRY
from datamodel_workflow.steps.models import HumanInput, StepServices, StepFrame
from datamodel_workflow.threads.pipeline import (
    PipelineWorker,
    PipelineService,
    StatusBody,
)
from tests.pipeline.fixtures import Database, prepared, scripted_service, SOURCE
from tests.support.extraction import extraction_source
from tests.support.extraction_release import (
    release_fixture,
    pinned_release_source,
    extraction_proposal,
)


async def record_count(database, name):
    if isinstance(database, Database):
        return len(database[name].rows)
    return await database[name].count_documents({})


async def pilot(
    *,
    computed=False,
    release_bound=False,
    altered=None,
    database=None,
    decision="accept",
    published=True,
):
    authority = release_fixture(reviewed=True)
    source = extraction_source()
    context = OntologyContext(
        base=authority.candidate.contract,
        edit=DraftEditScope(
            target_module_path="core.ttl",
            target_shapes_path="shapes.ttl",
            owned_namespaces=("https://example.test/",),
        ),
        target_module_id="core",
        shape_modules=authority.candidate.contract.candidate_shape_modules,
    )
    model = ModelProposal(
        summary="Saved exploratory model",
        tbox=context.base.modules[0].content.decode(),
        abox=extraction_proposal(source)["abox"],
        shapes=context.base.candidate_shape_modules[0].content.decode(),
    )
    model_result = REGISTRY.codec("model").encode(
        "saved-model", model, StageReport(valid=True)
    )
    if release_bound:
        model_result = REGISTRY.codec("release").encode(
            "release", authority, StageReport(valid=True)
        )
    recipe_source = authority.recipe_source
    execution_policy = authority.candidate.execution_policy
    extra_context = {}
    if computed:
        mapping = MappingRecipe(
            recipe_id="people",
            revision="mapping-r1",
            subject_namespace="https://example.test/instances/",
            class_iri="https://example.test/Person",
            class_evidence_segment_id="whole",
            class_rationale="Authored synthetic person classification",
            fields=(
                MappingField(
                    segment_id="whole",
                    predicate_iri="http://www.w3.org/2000/01/rdf-schema#label",
                    rationale="Authored synthetic source label",
                ),
            ),
        )
        mapping_source = pinned_release_source(
            "mapping.json", mapping.model_dump_json().encode()
        )
        execution_policy = execution_policy.model_copy(
            update={
                "evidence": EvidenceRequirements(interpretation_allowed=True),
                "mapping_recipe": mapping,
                "mapping_recipe_source": mapping_source,
            }
        )
        recipe_source = pinned_release_source(
            "map.yaml",
            b'schema_version: 3\nid: extraction\nexternal_inputs:\n  model: "*"\nsteps:\n- id: extract\n  kind: map\n  inputs:\n    model: external.model\n- id: accept\n  kind: accept\n  inputs:\n    target: extract\n',
        )
        extra_context = {"policy": execution_policy.evidence, "mapping": mapping}
    recipe = load_recipe(recipe_source.content.decode(), SOURCE)
    recipe = recipe.model_copy(
        update={
            "id": "candidate-pilot",
            "steps": (
                recipe.steps[0],
                RecipeStep(id="review", kind="review", inputs={"target": "extract"}),
            ),
        }
    )
    if altered == "prompts":
        producer = recipe.steps[0]
        producer = producer.model_copy(
            update={
                "messages": (
                    producer.messages[0].model_copy(
                        update={
                            "template": producer.messages[0].template
                            + " Changed extraction instruction."
                        }
                    ),
                    *producer.messages[1:],
                ),
                "feedback": (
                    producer.feedback[0].model_copy(
                        update={
                            "template": producer.feedback[0].template
                            + " Changed correction instruction."
                        }
                    ),
                ),
            }
        )
        recipe = recipe.model_copy(update={"steps": (producer, *recipe.steps[1:])})
    limits = execution_policy.limits
    if altered == "tool_policy":
        limits = limits.model_copy(update={"max_tool_calls": limits.max_tool_calls - 1})
    from datamodel_workflow.core.scopes import ThreadScope

    scope = ThreadScope(project_id=authority.project_id, owner_id=authority.owner_id)
    run = await prepared(
        REGISTRY,
        name="extraction",
        recipe=recipe,
        documents=(source,),
        scope=scope,
        bound_inputs={"external.model": model_result},
        context=context,
        automation=AutomationPolicy(automatic_acceptance=True),
        extra_context=extra_context,
        limits=limits,
    )
    frame = StepFrame(
        {"model": model_result}, run.steps[0].context, StepServices(run_bounded)
    )
    contract = model_contract(frame)
    candidate = prepare_candidate(
        contract,
        model_origin=model_result.reference,
        recipe_source=recipe_source,
        execution_policy=execution_policy,
    )
    hashes = {
        value.path: value.sha256
        for value in (
            *contract.modules,
            *contract.candidate_shape_modules,
            *contract.cq_catalogues.values(),
        )
    }
    receipt = json.loads(authority.publication.receipt.content)
    receipt["file_hashes"] = hashes
    publication = authority.publication.model_copy(
        update={
            "receipt": pinned_release_source(
                "publication/receipt.json", json.dumps(receipt).encode()
            )
        }
    )
    preparation = ReleasePreparation(
        candidate,
        publication,
        authority.policy_source,
        authority.mapping_source,
        candidate.recipe_source,
    )
    database = Database() if database is None else database
    store = PipelineStore(database)

    async def access(scope, documents):
        pass

    async def load_model(reference, selected_scope):
        assert reference == model_result.reference and selected_scope == scope
        return StoredResult(
            model_result, scope, run.snapshot.closure_sha256, (source.document,)
        )

    results = PipelineResults(
        store,
        REGISTRY,
        access,
        external_loaders={"model": load_model, "release": load_model},
    )
    releases = PipelineRelease(database, results, run_bounded)
    thread = await store.enqueue(run, branch="main")

    async def ports(value, current, save):
        return RunPorts(
            REGISTRY,
            build_provider_execution(
                scripted_service([] if computed else [extraction_proposal(source)])
            ),
            StepServices(run_bounded),
            save,
            origin=lambda step, sha: SavedArtifactOrigin(
                thread_id=current.thread_id,
                attempt_id=value.run_id,
                item_id=f"{value.run_id}:{step.id}",
                stage_id=step.id,
                sha256=sha,
                draft_revision=[part.id for part in value.steps].index(step.id) + 1,
            ),
        )

    worker = PipelineWorker(store, ports)
    claimed = await store.append(
        thread,
        StatusBody(status="running"),
        actor_id="dmw",
        changes={"status": "running", "claim_token": "pilot-claim"},
    )
    paused = await worker.execute(claimed)
    assert paused.status == "paused" and paused.pending_step_id == "review"
    current = await store.get(run.run_id, scope)
    await PipelineService(store).human(
        current.thread_id,
        scope,
        current.revision,
        HumanInput(
            step_id="review",
            actor_id=scope.owner_id,
            reason="Reviewed exact pilot source",
            payload={"decision": decision},
        ),
    )
    current = await store.get(run.run_id, scope)
    claimed = await store.append(
        current,
        StatusBody(status="running"),
        actor_id="dmw",
        changes={"status": "running", "claim_token": "review-claim"},
    )
    done = await worker.execute(claimed)
    assert done.status == "complete"
    assert await record_count(database, "extraction_releases") == 0
    assert await record_count(database, "accepted_results") == 0
    reference = done.checkpoints[0].result.reference
    if published:
        await database["publication_operations"].insert_one(
            {
                "_id": publication.operation_id,
                "owner": scope.owner_id,
                "project": scope.project_id,
                "branch": "main",
                "repository": publication.repository,
                "tag": publication.tag,
                "commit": publication.commit_sha,
                "tag_created": True,
                "latest_updated": True,
            }
        )
    if release_bound:
        await database["extraction_releases"].insert_one(
            {
                "_id": authority.release_sha256,
                "release_sha256": authority.release_sha256,
                "result_sha256": json_sha256(authority.model_dump(mode="json")),
                "project_id": scope.project_id,
                "owner_id": scope.owner_id,
                "branch": "main",
                "envelope": authority.model_dump_json(),
            }
        )
    return releases, database, scope, run, reference, preparation
