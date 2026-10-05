"""One recorded result and its live recipient grant for in-memory contract tests."""

from datamodel_workflow.annotation.models import AnnotationDraft
from datamodel_workflow.core.artifacts import SavedArtifactOrigin
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.pipeline.result_grants import ResultGrant
from datamodel_workflow.runtime.pipeline_results import PipelineResults
from datamodel_workflow.runtime.result_grants import ResultGrants
from datamodel_workflow.steps.kinds.installed import REGISTRY
from tests.pipeline.fixtures import SOURCE, SCOPE, prepared, source_document
from tests.support.pipeline_recording import checkpoint, stored_run, execute_recorded
from datamodel_workflow.pipeline.models import Recipe, RecipeStep
from datamodel_workflow.runtime.bounded_execution import run_bounded
from datamodel_workflow.steps.models import HumanInput, StepServices

RECIPIENT = ThreadScope(project_id="project", owner_id="recipient")
THIRD = ThreadScope(project_id="project", owner_id="third")


async def shared_result(database=None):
    frozen = await prepared(REGISTRY, name="annotation")
    result = REGISTRY.codec("annotations").encode(
        "annotate", AnnotationDraft(header=(), subentries=()), StageReport(valid=True)
    )
    origin = SavedArtifactOrigin(
        thread_id=frozen.run_id,
        attempt_id=frozen.run_id,
        item_id=f"{frozen.run_id}:annotate",
        stage_id="annotate",
        sha256=result.reference.sha256,
    )
    result = result.model_copy(
        update={"reference": result.reference.model_copy(update={"origin": origin})}
    )
    service, thread = await stored_run(
        frozen, checkpoint=checkpoint(frozen, result=result), database=database
    )
    seen, denied = [], set()

    async def access(scope, references):
        seen.append((scope, references))
        if scope.owner_id in denied:
            raise InvalidRequest("Source access revoked", code="corpus_read_denied")

    grants = ResultGrants(service.store.database, is_enabled=lambda: True)
    results = PipelineResults(
        service.store, REGISTRY, access, grants=grants, readonly_sources=access
    )
    grant = ResultGrant(
        grant_id="grant",
        reference=result.reference,
        producer=SCOPE,
        recipient=RECIPIENT,
    )
    return results, grants, grant, frozen, thread, seen, denied


async def edited_result(results, grant):
    selected = (await results.lookup(grant.reference, RECIPIENT)).result
    recipe = Recipe(
        id="edit-shared",
        source=SOURCE,
        steps=(
            RecipeStep(id="edit", kind="edit", inputs={"target": "external.shared"}),
        ),
        external_inputs={"shared": "annotations"},
    )
    consumer = await prepared(
        REGISTRY,
        recipe=recipe,
        scope=RECIPIENT,
        documents=(source_document("edit-source"),),
        bound_inputs={"external.shared": selected},
    )
    outcome, _runtime, _thread = await execute_recorded(
        consumer,
        StepServices(run_bounded, result_check=results.checker(RECIPIENT)),
        database=results.store.database,
        human_inputs={
            "edit": HumanInput(
                step_id="edit",
                actor_id=RECIPIENT.owner_id,
                reason="Keep the exact shared annotations",
                payload=selected.payload,
            )
        },
    )
    assert outcome.status == "complete"
    produced = outcome.checkpoints[-1].result
    return ResultGrant(
        grant_id="derived",
        reference=produced.reference,
        producer=RECIPIENT,
        recipient=THIRD,
    )
