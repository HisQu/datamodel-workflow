"""Continuation instructions consume exact recorded drafts through live authority."""

from types import SimpleNamespace
import json

import pytest
import yaml

from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.corpus.models import CorpusReadAccessDenied
from datamodel_workflow.pipeline.context import verify_prepared
from datamodel_workflow.pipeline.models import AutomationPolicy
from datamodel_workflow.pipeline.models import PrepareCommand
from datamodel_workflow.runtime import pipeline
from datamodel_workflow.runtime.settings.application import ApplicationSettings
from datamodel_workflow.runtime.bounded_execution import run_bounded
from datamodel_workflow.runtime.inputs import CurrentCorpusAccess
from datamodel_workflow.runtime.corpus.repository import CorpusRepository
from datamodel_workflow.steps.kinds.context import InstructionContext
from datamodel_workflow.steps.kinds.installed import REGISTRY
from datamodel_workflow.steps.models import HumanInput, StepServices
from datamodel_workflow.threads.pipeline import HumanBody, StatusBody
from tests.pipeline.fixtures import Collection, Database, SCOPE, prepared
from tests.support.pipeline_recording import execute_recorded


class Session:
    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def start_transaction(self):
        return self


class Accounts(Collection):
    async def find_one(self, query, projection=None, **kwargs):
        return await super().find_one(query, **kwargs)


async def continuation_fixture(monkeypatch, mode):
    frozen = await prepared(
        REGISTRY, automation=AutomationPolicy(human_steps=("annotate",))
    )
    database = Database()
    database.client = SimpleNamespace(start_session=Session)
    database["users"] = Accounts()
    await database["users"].insert_one({"_id": "owner", "permission_level": 1})
    action = HumanInput(
        step_id="annotate",
        actor_id="owner",
        reason="Correct the uncertain label before considering approval",
        payload={
            "header": [{"type": "UnknownLabel", "value": "Alice"}],
            "subentries": [],
        },
    )
    outcome, runtime, thread = await execute_recorded(
        frozen,
        StepServices(run_bounded),
        database=database,
        human_inputs={"annotate": action},
    )
    source = frozen.recipe.source
    runtime.settings = ApplicationSettings(
        project=runtime.settings.project,
        workflow={
            "prompt_source": {
                "repository": source.repository,
                "ref_type": "commit",
                "ref_name": source.commit_sha,
                "path": source.path,
            }
        },
    )
    assert outcome.status == "invalid"
    thread = await runtime.store.append(
        thread,
        HumanBody(run_id=frozen.run_id, input=action),
        actor_id="owner",
    )
    thread = await runtime.store.append(
        thread,
        StatusBody(status="draft"),
        actor_id="dmw",
        changes={"status": "draft"},
    )
    history = thread.items
    continued = await runtime.continue_run(
        thread.thread_id,
        SCOPE,
        thread.revision,
        new_thread_id="continued" if mode == "new" else None,
        compact=mode == "compact",
    )
    parent = await runtime.store.get(thread.thread_id, SCOPE)
    assert parent.items[:-1] == history
    events = []
    state = {"revoked": False, "snapshot": frozen.snapshot}

    async def visible(self, scope, references):
        events.append("source-authority")
        return set() if state["revoked"] else set(references)

    async def frozen_visibility(self, owner_id, references):
        return await visible(self, owner_id, references)

    async def branch(*args):
        pass

    async def context(*args, **kwargs):
        events.append("build-context")

        def provider(name):
            async def provide(request):
                events.append("provider:" + name)
                return (
                    kwargs["instruction"].model_dump(mode="json")
                    if name == "instruction"
                    else frozen.steps[0].context[name]
                )

            return provide

        return state["snapshot"], {
            name: provider(name) for name in frozen.steps[0].context
        }

    recipe_bytes = yaml.safe_dump(
        frozen.recipe.model_dump(mode="json", exclude={"source"})
    )

    def read_recipe(selected):
        assert selected == source
        return recipe_bytes

    monkeypatch.setattr(pipeline, "read_pinned_prompt", read_recipe)
    monkeypatch.setattr(pipeline, "resolve_branch_context", branch)
    monkeypatch.setattr(CorpusRepository, "visible_references", visible)
    monkeypatch.setattr(
        CurrentCorpusAccess, "visible_frozen_sources", frozen_visibility
    )
    monkeypatch.setattr(
        "datamodel_workflow.runtime.pipeline_context.build_context", context
    )
    command = PrepareCommand(
        recipe_id=frozen.recipe.id,
        recipe_source=frozen.recipe.source,
        automation=frozen.automation,
        selection=frozen.selection,
    )
    return (
        runtime,
        continued,
        command,
        frozen,
        outcome.checkpoints[0],
        action,
        events,
        state,
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("mode", ("same", "new", "compact"))
async def test_actual_continuation_freezes_previous_draft_issues_and_human_reason(
    monkeypatch, mode
):
    (
        runtime,
        thread,
        command,
        old,
        checkpoint,
        action,
        events,
        _state,
    ) = await continuation_fixture(monkeypatch, mode)
    next_run = await runtime._prepare_for(thread, command, old.documents)
    verify_prepared(next_run)
    assert next_run.recipe.source == old.recipe.source
    instruction = InstructionContext.model_validate_json(
        json.dumps(next_run.steps[0].context["instruction"])
    )
    assert instruction.previous_results == {"annotate": checkpoint.result}
    assert instruction.previous_reports == {"annotate": checkpoint.report}
    assert instruction.previous_decisions == (action,)
    assert action.reason in instruction.intent
    messages = "\n".join(
        message.template for step in next_run.steps for message in step.messages
    )
    assert checkpoint.result.reference.sha256 in messages
    assert "UnknownLabel" in messages and "invalid_label" in messages
    assert action.reason in messages
    assert "provider:instruction" in events
    assert not next_run.bound_inputs
    assert not runtime.store.database["accepted_results"].rows
    assert not runtime.store.database["acceptance_operations"].rows
    assert next_run.run_id != old.run_id


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", ("source-revoked", "snapshot-mismatch"))
async def test_carried_authority_failure_stops_before_context_provider_calls(
    monkeypatch, failure
):
    (
        runtime,
        thread,
        command,
        old,
        _checkpoint,
        _action,
        events,
        state,
    ) = await continuation_fixture(monkeypatch, "compact")
    if failure == "source-revoked":
        state["revoked"] = True
        expected, code = CorpusReadAccessDenied, "corpus_read_denied"
    else:
        state["snapshot"] = old.snapshot.model_copy(update={"closure_sha256": "b" * 64})
        expected, code = InvalidRequest, "pipeline.result_snapshot"
    with pytest.raises(expected) as rejected:
        await runtime._prepare_for(thread, command, old.documents)
    assert rejected.value.code == code
    assert not any(event.startswith("provider:") for event in events)
    if failure == "source-revoked":
        assert "build-context" not in events
