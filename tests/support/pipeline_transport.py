"""In-memory recipe HTTP service for transport contract tests."""

from datamodel_workflow.threads.pipeline import RecipeThread, PipelineConflict


class PipelineRouteService:
    def __init__(self):
        self.store = self
        self.thread = RecipeThread(
            thread_id="thread",
            owner_id="owner",
            project_id="project",
            branch="main",
            recipe_id="ner_opa",
            revision=1,
            status="draft",
            document_ids=("doc",),
            items=(),
        )
        self.commands = []

    async def get(self, thread_id, scope):
        assert scope.owner_id == "owner"
        return self.thread

    async def prepare(self, thread_id, scope, command):
        self.commands.append(command)
        return command

    async def submit(self, thread_id, scope, revision, prepared):
        if revision != self.thread.revision:
            raise PipelineConflict()
        return self.thread.model_copy(update={"status": "queued", "revision": 2})

    async def history(self, thread_id, scope, *, after_sequence=0, limit=100):
        thread = await self.get(thread_id, scope)
        return thread.model_copy(
            update={
                "items": tuple(
                    item for item in thread.items if item.sequence > after_sequence
                )[:limit]
            }
        )

    async def latest_checkpoint(self, thread):
        checkpoints = await self.checkpoints(thread)
        return checkpoints[-1] if checkpoints else None

    async def recording(self, thread_id, scope, run_id=None):
        from datamodel_workflow.pipeline.models import RecordedRun

        thread = await self.get(thread_id, scope)
        return RecordedRun(
            prepared=await self.prepared_for(thread),
            checkpoints=await self.checkpoints(thread),
        )
