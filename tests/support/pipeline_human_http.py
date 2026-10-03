"""Mounted shared HTTP, real worker and disposable acceptance-store fixture."""

from dataclasses import dataclass, field

import httpx
import pytest_asyncio
from fastapi import FastAPI

from datamodel_workflow.core.artifacts import SavedArtifactOrigin
from datamodel_workflow.corpus.models import CorpusScope
from datamodel_workflow.corpus.sources import SourceRecord
from datamodel_workflow.http_transport.auth_dependencies import get_authorized_user
from datamodel_workflow.pipeline.models import Recipe, RecipeStep
from datamodel_workflow.pipeline.recipes import bundled_recipe
from datamodel_workflow.pipeline.runner import RunPorts
from datamodel_workflow.routes.pipeline import create_pipeline_router
from datamodel_workflow.routes.thread_contracts import thread_scope_dependency
from datamodel_workflow.routes.threads import create_thread_router
from datamodel_workflow.runtime.bounded_execution import run_bounded
from datamodel_workflow.runtime.corpus.repository import CorpusRepository
from datamodel_workflow.runtime.inputs import CurrentCorpusAccess
from datamodel_workflow.runtime.pipeline_acceptance import PipelineAcceptance
from datamodel_workflow.runtime.provider import build_provider_execution
from datamodel_workflow.steps.kinds.context import GuidelinesContext
from datamodel_workflow.steps.kinds.installed import REGISTRY
from datamodel_workflow.steps.models import StepServices
from datamodel_workflow.threads.pipeline import PipelineWorker
from tests.pipeline.fixtures import SOURCE, prepared, scripted_service
from tests.support.pipeline_recording import stored_run


@dataclass
class HumanHttpJourney:
    runtime: object
    frozen: object
    worker: PipelineWorker
    http: httpx.AsyncClient
    identity: dict
    thread_id: str | None = None
    scripted_reply: str = 'Header:\nEntities: [Person: "Alice"]\nSubentries:'
    lose_acceptance_response: bool = False
    acceptance_requests: list = field(default_factory=list)

    async def current(self):
        return await self.runtime.store.get(
            self.thread_id or self.frozen.run_id, self.frozen.scope
        )

    async def advance(self):
        claimed = await self.runtime.store.claim()
        assert claimed is not None and claimed.thread_id == (
            self.thread_id or self.frozen.run_id
        )
        return await self.worker.execute(claimed)

    async def submit(
        self,
        step_id,
        payload,
        *,
        alias="runs",
        revision=None,
        actor=None,
        reason=None,
    ):
        thread = await self.current()
        return await self.http.post(
            f"/api/{alias}/{thread.thread_id}/human-input",
            json={
                "expected_revision": thread.revision if revision is None else revision,
                "input": {
                    "step_id": step_id,
                    "actor_id": actor or self.frozen.scope.owner_id,
                    "reason": reason or f"Historian checked {step_id}",
                    "payload": payload,
                },
            },
        )


def human_ports(journey):
    """The ordinary run ports used by both mounted HTTP journeys."""
    runtime = journey.runtime
    database = runtime.store.database
    access = CurrentCorpusAccess(runtime.settings, database)

    async def ports(run, current, checkpoint):
        # Completed AI work cannot call the scripted provider a second time.
        saved = await runtime.store.checkpoints(current)
        service = scripted_service([] if saved else [journey.scripted_reply])
        accept = PipelineAcceptance(
            database,
            run,
            branch=current.branch,
            thread_id=current.thread_id,
            access=access,
        )

        async def acceptance(result, actor, operation):
            journey.acceptance_requests.append((result.reference, actor, operation))
            receipt = await accept(result, actor, operation)
            if journey.lose_acceptance_response:
                journey.lose_acceptance_response = False
                raise RuntimeError("Lost response after persisted acceptance")
            return receipt

        return RunPorts(
            REGISTRY,
            build_provider_execution(service),
            StepServices(
                run_bounded,
                result_check=runtime.results.checker(run.scope),
                accept=acceptance,
            ),
            checkpoint,
            origin=lambda step, sha: SavedArtifactOrigin(
                thread_id=current.thread_id,
                attempt_id=run.run_id,
                item_id=f"{run.run_id}:{step.id}",
                stage_id=step.id,
                sha256=sha,
                draft_revision=next(
                    i + 1 for i, value in enumerate(run.steps) if value.id == step.id
                ),
            ),
        )

    return ports


@pytest_asyncio.fixture
async def human_http(disposable_mongo):
    database = disposable_mongo
    await database.users.insert_many(
        [
            {"_id": "owner", "permission_level": 2},
            {"_id": "other", "permission_level": 2},
        ]
    )
    await CorpusRepository(database).bootstrap(
        CorpusScope("project", "corpus"), SourceRecord("doc1", "v1", ("Alice",))
    )
    recipe = Recipe(
        id="checked-human-annotation",
        source=SOURCE,
        steps=(
            bundled_recipe("annotation", SOURCE).steps[0],
            RecipeStep(id="edit", kind="edit", inputs={"target": "annotate"}),
            RecipeStep(id="review", kind="review", inputs={"target": "edit"}),
            RecipeStep(
                id="accept",
                kind="accept",
                inputs={"target": "edit", "review": "review"},
            ),
        ),
    )
    frozen = await prepared(
        REGISTRY,
        name="annotation",
        recipe=recipe,
        extra_context={
            "guidelines": GuidelinesContext(
                allowed_labels=("Person", "Place"),
                text="#### Label: Person\n#### Label: Place",
            )
        },
    )
    runtime, _thread = await stored_run(frozen, database=database)

    async def factory():
        return runtime

    async def branch(name):
        assert name == "main"

    identity = {"_id": "owner"}
    app = FastAPI()
    app.dependency_overrides[get_authorized_user] = lambda: identity
    app.include_router(
        create_pipeline_router(
            service_factory=factory, scope=thread_scope_dependency(project_id="project")
        )
    )
    app.include_router(
        create_thread_router(
            project_id="project", service_factory=factory, check_branch=branch
        )
    )
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as http:
        journey = HumanHttpJourney(runtime, frozen, None, http, identity)
        journey.worker = PipelineWorker(runtime.store, human_ports(journey))
        yield journey
