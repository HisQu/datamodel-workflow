"""Runtime command composition for the single recipe creator and runner."""

from __future__ import annotations

import asyncio
import re
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from functools import partial
from typing import Any, cast
from uuid import uuid4

from pydantic import JsonValue
from gta.completion import (
    CompletionLimiter,
    CompletionService,
    CompletionRequest,
    CompletionResponse,
    Credentials,
    RetryPolicy,
)
from gta.completion.providers import create_api_completion_service
from gta.completion.errors import InvalidRequestError as GTAInvalidRequestError
from gta.completion.service import CompletionAdapter

from datamodel_workflow.runtime.settings.application import ApplicationSettings
from datamodel_workflow.runtime.ontology_branches import resolve_branch_context
from datamodel_workflow.runtime.project_branches import build_project_branches
from datamodel_workflow.connections.models import ConnectionUnavailable, Provider
from datamodel_workflow.runtime.connections import ConnectionService
from datamodel_workflow.runtime.connection_usage import (
    ConnectionUsageService,
    MeteredAdapter,
)
from datamodel_workflow.core.usage import UsageContext
from datamodel_workflow.pipeline.result_grants import ResultGrantUnavailable
from datamodel_workflow.corpus.models import CorpusReadAccessDenied
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.pipeline.result_lineage import ResultLineage
from datamodel_workflow.datamodel.design.revisions import ProposalDiff
from datamodel_workflow.core.artifacts import ArtifactRef, SavedArtifactOrigin
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.core.source import SourceDocument
from datamodel_workflow.core.text_references import DocumentRef
from datamodel_workflow.datamodel.snapshots.models import SourceRequest
from datamodel_workflow.runtime.connection_policy import require_selection_route
from datamodel_workflow.generation.context import WorkflowContextChoice
from datamodel_workflow.generation.execution import ToolRuntime
from .provider import build_provider_execution, validate_selection
from .software_revision import observed_software_revision
from datamodel_workflow.core.limits import RunLimits, resolve_output_choice
from datamodel_workflow.generation.prompts import (
    PersonalPromptChoice,
    PromptSource,
    selected_prompt_source,
    require_installed_prompt_source,
)
from datamodel_workflow.pipeline.context import prepare
from datamodel_workflow.pipeline.context_reuse import (
    RecordedContext,
    require_context_selection,
)
from datamodel_workflow.pipeline.batch import (
    BatchPorts,
    BatchService,
    batch_member_command,
    require_batch_limit,
    require_batch_members,
    require_batch_preview,
)
from datamodel_workflow.pipeline.models import (
    AutomationPolicy,
    Checkpoint,
    PreparedRun,
    PrepareCommand,
    PreparedStep,
    ProjectConfigurationRef,
    Recipe,
    RecordedRun,
)
from datamodel_workflow.steps.models import HumanInput
from datamodel_workflow.steps.kinds.context import InstructionContext
from datamodel_workflow.pipeline.recipes import load_recipe
from datamodel_workflow.steps.registry import StepRegistry
from datamodel_workflow.steps.models import StepServices
from datamodel_workflow.pipeline.runner import RunPorts, requires_provider
from datamodel_workflow.projects.config import ProjectConfig
from datamodel_workflow.projects.permissions import Permission
from datamodel_workflow.projects.administration import validate_configuration
from datamodel_workflow.core.errors import IntegrityViolation
from datamodel_workflow.runtime.project_settings import (
    effective_application_settings,
    load_current_project_revision,
    require_project_permission,
)
from datamodel_workflow.runtime.runner_dispatch import (
    DispatchStore,
    RemoteCompletionAdapter,
    RunnerNotReady,
)
from datamodel_workflow.threads.pipeline import (
    RunNeedsInput,
    CreatedBody,
    new_thread,
    DocumentsBody,
    HumanInputsBody,
    PipelineConflict,
    PipelineService,
    RecipeThread,
)

from datamodel_workflow.threads.preparation import preparation_context
from .bounded_execution import run_bounded
from .inputs import CurrentCorpusAccess, load_thread_documents, source_document
from .pipeline_storage import PipelineStore
from .prompt_repository import read_pinned_prompt
from .pipeline_acceptance import (
    AcceptedExampleState,
    PipelineAcceptance,
    build_result_resolver,
)
from .pipeline_results import frozen_source_references
from .store_check import configured_store_selection
from datamodel_workflow.extraction.release import (
    ExtractionAuthority,
    ExtractionRelease,
    PublishedCandidate,
)
from datamodel_workflow.extraction.config import ExtractionConfig
from datamodel_workflow.extraction.candidate import require_generation_choices


def execution_configuration(
    settings: ApplicationSettings, recipe: Recipe, registry: StepRegistry
) -> ExtractionConfig | None:
    """Map the registry's declared policy to the pinned project settings."""
    policy = registry.execution_policy(step.kind for step in recipe.steps)
    if policy is None:
        return None
    configured = {"extraction": settings.workflow.extraction}
    try:
        return configured[policy]
    except KeyError:
        raise InvalidRequest(
            "Execution policy is not configured",
            code="recipe.execution_policy_unconfigured",
        ) from None


async def _preparation_documents(
    settings: ApplicationSettings,
    scope: ThreadScope,
    thread: RecipeThread,
    command: PrepareCommand,
    recipe: Recipe,
    selected: RecordedContext | None,
    documents: tuple[SourceDocument, ...] | None,
) -> tuple[SourceDocument, ...]:
    """Acquire selected source revisions without refreshing recorded evidence."""
    if selected is not None:
        require_context_selection(
            selected,
            document_ids=command.document_ids or thread.document_ids,
            linked=thread.documents,
            choice=command.context_choice or thread.context_choice,
            materials=recipe.materials,
        )
        if documents is not None and documents != selected.documents:
            raise InvalidRequest(
                "Sources conflict with recorded context",
                code="pipeline.context_sources",
            )
        documents = selected.documents
    elif documents is None:
        documents = tuple(
            source_document(reference, sections)
            for reference, sections in await load_thread_documents(
                command.document_ids or thread.document_ids, scope, settings
            )
        )
    linked = {document.document_id: document for document in thread.documents}
    if linked and any(
        linked.get(source.document.document_id) != source.document
        for source in documents
    ):
        raise InvalidRequest(
            "Source revision changed; refresh linked documents first",
            code="thread.sources_changed",
        )
    return documents


def generation_choices(
    command: PrepareCommand, defaults: RunLimits, release: ExtractionAuthority | None
) -> tuple[RunLimits, float | None]:
    """Resolve caller choices, preserving a release's reviewed generation envelope."""
    policy = release.candidate.execution_policy if release is not None else None
    if release is not None and policy is None:
        raise InvalidRequest(
            "Release has no execution policy", code="pipeline.release_policy"
        )
    if policy is not None:
        return require_generation_choices(
            policy, command.output_choice, command.temperature
        )
    limits = defaults
    output = resolve_output_choice(
        command.output_choice,
        max_output_tokens=limits.max_output_tokens,
        estimated_output_tokens=limits.estimated_output_tokens,
    )
    return limits.model_copy(
        update={
            "max_output_tokens": output.max_output_tokens,
            "estimated_output_tokens": output.estimated_output_tokens,
        }
    ), command.temperature


def require_recipe_source_owner(source: PromptSource, scope: ThreadScope) -> None:
    if source.scope == "personal":
        if source.owner_id != scope.owner_id or not source.path.startswith(
            f"prompts/personal/{scope.owner_id}/"
        ):
            raise InvalidRequest("Recipe belongs to another owner", code="recipe.owner")
    elif source.path.startswith("prompts/personal/"):
        raise InvalidRequest("Personal recipes need an owner", code="recipe.owner")


class PipelineRuntime(PipelineService):
    store: PipelineStore

    def __init__(
        self,
        store: PipelineStore,
        settings: ApplicationSettings,
        registry: StepRegistry,
    ) -> None:
        super().__init__(
            store,
            authorize=partial(require_project_permission, settings, store.database),
        )
        self.settings, self.registry = settings, registry
        self.results, self.release = build_result_resolver(
            store, registry, CurrentCorpusAccess(settings, store.database)
        )

    async def _check_history_sources(
        self, scope: ThreadScope, references: tuple[DocumentRef, ...]
    ) -> None:
        access = CurrentCorpusAccess(self.settings, self.store.database)
        await access.require_readonly_sources(scope.owner_id, references)

    async def recording(
        self, thread_id: str, scope: ThreadScope, run_id: str | None = None
    ) -> RecordedRun:
        return await self.results.recording(
            thread_id, scope, run_id=run_id, check_sources=self._check_history_sources
        )

    async def share_example_state(
        self, thread_id: str, scope: ThreadScope
    ) -> AcceptedExampleState:
        thread = await self.store.get(thread_id, scope)
        if thread.prepared is None:
            return AcceptedExampleState(
                eligible=False, shared=False, accepted_revision=0
            )
        checkpoint = await self.store.latest_checkpoint(thread)
        reference = None
        if (
            checkpoint is not None
            and checkpoint.result is not None
            and checkpoint.report.valid
        ):
            from datamodel_workflow.steps.kinds.human import AcceptedRecord, Decision

            value = self.registry.codec(checkpoint.result.reference.kind).decode(
                checkpoint.result
            )
            reference = (
                value.target
                if isinstance(value, (AcceptedRecord, Decision))
                else checkpoint.result.reference
            )
        acceptance = PipelineAcceptance(
            self.store.database,
            await self.store.prepared_for(thread),
            branch=thread.branch,
            thread_id=thread.thread_id,
            access=CurrentCorpusAccess(self.settings, self.store.database),
        )
        return await acceptance.example_state(
            eligible=reference is not None and reference.kind == "model"
        )

    async def result_lineage(
        self, reference: ArtifactRef, scope: ThreadScope
    ) -> ResultLineage:
        return await self.results.lineage(
            reference, scope, check_sources=self._check_history_sources
        )

    async def result_history(
        self, reference: ArtifactRef, scope: ThreadScope
    ) -> RecordedRun:
        return await self.results.history(
            reference, scope, check_sources=self._check_history_sources
        )

    async def result_diff(
        self, before: ArtifactRef, after: ArtifactRef, scope: ThreadScope
    ) -> ProposalDiff:
        return await self.results.proposal_diff(
            before, after, scope, check_sources=self._check_history_sources
        )

    def recipe_source_for(
        self,
        choice: PersonalPromptChoice | None = None,
        recipe_id: str | None = None,
        *,
        scope: ThreadScope | None = None,
        settings: ApplicationSettings | None = None,
        repository: str | None = None,
        commit_sha: str | None = None,
    ) -> PromptSource:
        """Pin a configured recipe at a commit; with an ID, pick the one providing it."""
        if (
            choice is not None
            and scope is not None
            and choice.owner_id != scope.owner_id
        ):
            raise InvalidRequest("Recipe belongs to another owner", code="recipe.owner")
        configured = (settings or self.settings).workflow.recipe_sources
        if repository is not None:
            configured = tuple(
                source for source in configured if source.repository == repository
            )
            if not configured:
                raise InvalidRequest(
                    "Select an installed recipe repository",
                    code="recipe.repository_unavailable",
                )
        if not configured:
            raise InvalidRequest(
                "Recipe source is unconfigured", code="recipe.source_unconfigured"
            )
        if commit_sha is not None:
            if choice is not None:
                raise InvalidRequest(
                    "Select either a configured or personal recipe revision",
                    code="recipe.revision_conflict",
                )
            if re.fullmatch(r"[0-9a-f]{40}", commit_sha) is None:
                raise InvalidRequest(
                    "Select an exact configured recipe commit",
                    code="recipe.revision_invalid",
                )
            configured = tuple(
                replace(source, ref_type="commit", ref_name=commit_sha)
                for source in configured
            )
        if choice is not None or recipe_id is None:
            source = self._pinned(configured[0], choice)
            if scope is not None:
                require_recipe_source_owner(source, scope)
            return source
        for configured_source in configured:
            source = self._pinned(configured_source, None)
            if scope is not None:
                require_recipe_source_owner(source, scope)
            if load_recipe(read_pinned_prompt(source), source).id == recipe_id:
                return source
        raise InvalidRequest(
            "No configured recipe source provides this recipe",
            code="recipe.source_unconfigured",
        )

    @staticmethod
    def _pinned(
        default: SourceRequest, choice: PersonalPromptChoice | None
    ) -> PromptSource:
        if choice is None and default.path.startswith("prompts/personal/"):
            raise InvalidRequest("Personal recipes need an owner", code="recipe.owner")
        if default.ref_type != "commit":
            from .snapshots import get_snapshot_source

            commit = (
                choice.commit_sha
                if choice is not None
                else get_snapshot_source()
                .resolve_ref(default.repository, default.ref_type, default.ref_name)
                .commit_sha
            )
            default = replace(default, ref_type="commit", ref_name=commit)
        return selected_prompt_source(default, choice)

    async def create(
        self,
        thread_id: str,
        scope: ThreadScope,
        *,
        branch: str,
        recipe_id: str,
        document_ids: tuple[str, ...],
        intent: str,
        recipe_source: PromptSource | None = None,
        context_choice: WorkflowContextChoice | None = None,
    ) -> RecipeThread:
        await self._require(scope.owner_id, Permission.WORKFLOW_RUN)
        created = CreatedBody(
            recipe_id=recipe_id,
            recipe_source=recipe_source,
            context_choice=context_choice,
            branch=branch,
            documents=(),
            intent=intent,
        )
        stamp = datetime.now(UTC).isoformat()
        thread = new_thread(scope, thread_id, created, document_ids, stamp)
        await self._require_initial_recipe(thread)
        documents = (
            await load_thread_documents(document_ids, scope, self.settings)
            if document_ids
            else ()
        )
        references = tuple(reference for reference, _ in documents)
        thread = new_thread(
            scope,
            thread_id,
            created.model_copy(update={"documents": references}),
            document_ids,
            stamp,
        )
        return await self.store.create(thread)

    async def _require_initial_recipe(self, thread: RecipeThread) -> None:
        if thread.recipe_source is not None:
            await self._pinned_recipe(
                thread, PrepareCommand(recipe_id=thread.recipe_id), self.settings
            )

    async def replace_documents(
        self,
        thread_id: str,
        scope: ThreadScope,
        expected_revision: int,
        document_ids: tuple[str, ...],
        *,
        refresh_document_ids: tuple[str, ...] = (),
        operation_id: str | None = None,
    ) -> RecipeThread:
        from datamodel_workflow.threads.pipeline import replayed_operation

        await self._require(scope.owner_id, Permission.WORKFLOW_RUN)
        thread = await self.store.get(thread_id, scope)
        identity = f"documents:{operation_id or expected_revision}"
        payload: dict[str, JsonValue] = {
            "document_ids": list(document_ids),
            "refresh_document_ids": list(refresh_document_ids),
        }
        replay = replayed_operation(thread, identity, payload)
        if replay is not None:
            return replay
        if thread.revision != expected_revision:
            raise PipelineConflict()
        if thread.status in {"queued", "running", "paused"}:
            raise InvalidRequest(
                "Active run sources are frozen", code="thread.sources_active"
            )
        existing = {reference.document_id: reference for reference in thread.documents}
        loaded = {
            reference.document_id: reference
            for reference, _ in await load_thread_documents(
                tuple(
                    identifier
                    for identifier in document_ids
                    if identifier not in existing or identifier in refresh_document_ids
                ),
                scope,
                self.settings,
            )
        }
        existing.update(loaded)
        documents = tuple(existing[identifier] for identifier in document_ids)
        return await self.store.append(
            thread,
            DocumentsBody(documents=documents),
            actor_id=scope.owner_id,
            changes={
                "document_ids": list(document_ids),
                "documents": [
                    document.model_dump(mode="json") for document in documents
                ],
            },
            operation_id=identity,
            operation_payload=payload,
        )

    async def human(
        self,
        thread_id: str,
        scope: ThreadScope,
        expected_revision: int,
        supplied: HumanInput,
    ) -> RecipeThread:
        thread = await self.store.get(thread_id, scope)
        prepared = await self.store.prepared_for(thread)
        step = next(
            (step for step in prepared.steps if step.id == supplied.step_id), None
        )
        if step is None:
            raise InvalidRequest("Human step is missing", code="thread.human_input")
        permission = (
            self.registry.get(step.kind).task_permission or Permission.WORKFLOW_RUN
        )
        await self._require(scope.owner_id, permission)
        return await super().human(thread_id, scope, expected_revision, supplied)

    async def selected_checkpoint(
        self, thread: RecipeThread, draft_item_id: str, draft_revision: int
    ) -> Checkpoint:
        """The exact recorded result a person names by item and revision."""
        selected = next(
            (
                value
                for value in await self.store.checkpoints(thread)
                if value.result is not None
                and value.result.reference.origin is not None
                and value.result.reference.origin.item_id == draft_item_id
            ),
            None,
        )
        if (
            selected is None
            or selected.result is None
            or selected.ordinal + 1 != draft_revision
        ):
            raise InvalidRequest(
                "Result selector differs from its checkpoint",
                code="thread.accept_selector",
            )
        return selected

    async def send_selected_to_design(
        self,
        thread_id: str,
        scope: ThreadScope,
        expected_revision: int,
        *,
        draft_item_id: str,
        draft_revision: int,
        reason: str,
        new_thread_id: str,
        recipe_id: str,
        recipe_source: PromptSource | None = None,
    ) -> RecipeThread:
        thread = await self.store.get(thread_id, scope)
        selected = await self.selected_checkpoint(thread, draft_item_id, draft_revision)
        assert selected.result is not None
        await self._require(scope.owner_id, Permission.WORKFLOW_RUN)
        await self._require_initial_recipe(
            thread.model_copy(
                update={"recipe_id": recipe_id, "recipe_source": recipe_source}
            )
        )
        return await self.send_to_design(
            thread_id,
            scope,
            expected_revision,
            result=selected.result.reference,
            reason=reason,
            new_thread_id=new_thread_id,
            recipe_id=recipe_id,
            recipe_source=recipe_source,
        )

    async def approve_result(
        self,
        thread_id: str,
        scope: ThreadScope,
        expected_revision: int,
        draft_item_id: str,
        draft_revision: int,
        operation_id: str,
        acceptance_payload: dict[str, JsonValue] | None = None,
    ) -> RecipeThread:
        await self._require(scope.owner_id, Permission.RESULT_ACCEPT)
        thread = await self.store.get(thread_id, scope)
        if thread.revision != expected_revision:
            raise PipelineConflict()
        if thread.status != "paused" or thread.prepared is None:
            raise InvalidRequest(
                "Acceptance needs a pending human step", code="thread.accept_state"
            )
        prepared = await self.store.prepared_for(thread)
        selected = await self.selected_checkpoint(thread, draft_item_id, draft_revision)
        positions = {step.id: index for index, step in enumerate(prepared.steps)}
        position = positions.get(thread.pending_step_id or "")
        if position is None:
            raise InvalidRequest(
                "Pending human step is missing", code="thread.accept_state"
            )
        policies: dict[str, dict[str, JsonValue]] = {
            "decision": {"decision": "accept"},
            "accepted": {**(acceptance_payload or {}), "operation_id": operation_id},
        }
        actions = []
        for step in prepared.steps[position:]:
            spec = self.registry.get(step.kind)
            await self._require(
                scope.owner_id, spec.task_permission or Permission.WORKFLOW_RUN
            )
            payload = policies.get(spec.output.name)
            if spec.mode != "human" or payload is None:
                break
            if step.inputs.get("target") != selected.step_id:
                raise InvalidRequest(
                    "Human step targets another result", code="thread.accept_target"
                )
            actions.append(
                HumanInput(
                    step_id=step.id,
                    actor_id=scope.owner_id,
                    reason="Accept checked result",
                    payload=payload,
                )
            )
        if not actions:
            raise InvalidRequest(
                "Pending step is not an acceptance decision", code="thread.accept_state"
            )
        return await self.store.append(
            thread,
            HumanInputsBody(run_id=prepared.run_id, inputs=tuple(actions)),
            actor_id=scope.owner_id,
            changes={"status": "queued", "pending_step_id": None},
        )

    async def prepare(
        self, thread_id: str, scope: ThreadScope, command: PrepareCommand
    ) -> PreparedRun:
        thread = await self.store.get(thread_id, scope)
        return await self._prepare_for(thread, command)

    async def _prepare_for(
        self,
        thread: RecipeThread,
        command: PrepareCommand,
        documents: tuple[SourceDocument, ...] | None = None,
    ) -> PreparedRun:
        from .pipeline_context import build_context, selected_authority

        await self._require(thread.owner_id, Permission.WORKFLOW_RUN)
        base = self.settings.installation.current()
        if base.workflow.publication_repository is None:
            await resolve_branch_context(thread.branch)
        else:
            await build_project_branches(base, self.store.database).check(
                thread.project_id, thread.branch
            )
        revision = await load_current_project_revision(
            self.settings, self.store.database
        )
        settings = base.with_project(
            revision.state.config if revision else base.project
        )
        validate_configuration(settings.project, base.project, settings.project)
        address = await self.store.blobs.put_blob(
            settings.project.model_dump_json().encode()
        )
        configuration = ProjectConfigurationRef(
            project_id=settings.project.project_id,
            sha256=address,
            revision=revision.revision if revision else 0,
        )
        scope = ThreadScope(project_id=thread.project_id, owner_id=thread.owner_id)
        access = CurrentCorpusAccess(settings, self.store.database)
        resolver, _ = build_result_resolver(self.store, self.registry, access)
        context = preparation_context(
            thread,
            command.bound_inputs,
            command.input_references,
            intent=command.intent,
        )
        recorded = {
            alias: await resolver.lookup(reference, scope)
            for alias, reference in context.input_references.items()
        }
        inputs = {alias: stored.result for alias, stored in recorded.items()}
        reused = (
            await resolver.recorded_context(command.context_reference, scope)
            if command.context_reference is not None
            else None
        )
        release = selected_authority(scope, inputs)
        if release is not None and release.branch != thread.branch:
            raise InvalidRequest(
                "Model authority belongs to another branch",
                code="pipeline.release_scope",
            )
        recipe = await self._pinned_recipe(thread, command, settings, release=release)
        automation = (
            recipe.automation if command.automation is None else command.automation
        )
        if requires_provider(recipe.steps, self.registry, automation):
            if command.selection is None:
                raise InvalidRequest(
                    "AI recipe needs a connection", code="pipeline.selection_required"
                )
            validate_selection(command.selection)
            require_selection_route(
                command.selection, settings.project.connection_policy
            )
        documents = await _preparation_documents(
            settings, scope, thread, command, recipe, reused, documents
        )
        carried = {
            step_id: await resolver.lookup(reference, scope)
            for step_id, reference in context.results.items()
        }
        instruction = InstructionContext(
            intent=context.intent,
            previous_results={key: value.result for key, value in carried.items()},
            previous_reports=context.reports,
            previous_decisions=context.decisions,
        )
        context_choice = (
            command.context_choice
            if command.context_choice is not None
            else thread.context_choice
        )
        if reused is not None:
            context_choice = reused.choice
        execution = execution_configuration(settings, recipe, self.registry)
        snapshot, providers = await build_context(
            settings,
            scope,
            documents,
            intent=context.intent,
            context_choice=context_choice,
            bound_inputs=inputs,
            branch=thread.branch,
            instruction=instruction,
            release=release,
            validation_policy=execution.policy if execution else None,
            recorded=reused,
        )
        for alias, stored in recorded.items():
            inputs[alias] = await resolver.resolve(
                stored.result.reference,
                scope,
                snapshot.closure_sha256,
                stored.documents,
            )
        for stored in carried.values():
            await resolver.resolve(
                stored.result.reference,
                scope,
                snapshot.closure_sha256,
                stored.documents,
            )
        limits, temperature = generation_choices(
            command, self._configured_limits(settings, execution), release
        )
        prepared = await prepare(
            recipe,
            documents,
            inputs,
            command.automation,
            scope,
            snapshot,
            command.selection,
            limits,
            providers,
            registry=self.registry,
            temperature=temperature,
            project_configuration=configuration,
            context_choice=context_choice,
            context_reference=command.context_reference,
        )
        if isinstance(release, PublishedCandidate):
            await self.release.check_candidate_preparation(prepared, release)
        if (
            command.expected_prepared_sha256 is not None
            and command.expected_prepared_sha256 != prepared.input_sha256
        ):
            raise InvalidRequest(
                "Preparation changed since preview", code="pipeline.preview_changed"
            )
        return prepared

    def _configured_limits(
        self, settings: ApplicationSettings, extraction: ExtractionConfig | None
    ) -> RunLimits:
        workflow = settings.workflow
        if extraction is not None:
            return extraction.run_limits
        return RunLimits(
            feedback_limit=workflow.feedback_limit,
            request_token_budget=workflow.request_token_budget,
            max_output_tokens=workflow.max_output_tokens,
            estimated_output_tokens=workflow.estimated_output_tokens
            if workflow.max_output_tokens is None
            else None,
            deadline_seconds=workflow.worker.run_timeout_seconds,
            max_total_provider_calls=workflow.modelling.max_total_provider_calls
            if workflow.modelling
            else RunLimits().max_total_provider_calls,
            max_total_estimated_tokens=workflow.modelling.max_total_estimated_tokens
            if workflow.modelling
            else RunLimits().max_total_estimated_tokens,
        )

    async def _pinned_recipe(
        self,
        thread: RecipeThread,
        command: PrepareCommand,
        settings: ApplicationSettings,
        *,
        release: ExtractionAuthority | None = None,
    ) -> Recipe:
        source: PromptSource | None = command.recipe_source or thread.recipe_source
        if release is not None and (
            isinstance(release, ExtractionRelease) or source is None
        ):
            pinned = release.recipe_source
            if pinned is None:
                raise InvalidRequest(
                    "The reviewed release has no frozen recipe",
                    code="pipeline.release_recipe",
                )
            source = PromptSource(
                repository=pinned.repository,
                commit_sha=pinned.commit_sha,
                path=pinned.path,
                scope="personal"
                if pinned.path.startswith("prompts/personal/")
                else "default",
                owner_id=thread.owner_id
                if pinned.path.startswith("prompts/personal/")
                else None,
            )
            if command.recipe_source is not None and command.recipe_source != source:
                raise InvalidRequest(
                    "Recipe source differs from the reviewed release",
                    code="pipeline.release_recipe",
                )
            content = pinned.content.decode("utf-8")
        else:
            if source is None:
                source = await asyncio.to_thread(
                    self.recipe_source_for,
                    None,
                    thread.recipe_id,
                    scope=thread,
                    settings=settings,
                )
            require_recipe_source_owner(source, thread)
            require_installed_prompt_source(source, settings.workflow.recipe_sources)
            content = await asyncio.to_thread(read_pinned_prompt, source)
        require_recipe_source_owner(source, thread)
        recipe = load_recipe(content, source)
        if command.recipe is not None and command.recipe != recipe:
            raise InvalidRequest(
                "Recipe bytes differ from pinned source", code="recipe.pinned_mismatch"
            )
        if recipe.id != thread.recipe_id or recipe.id != command.recipe_id:
            raise InvalidRequest(
                "Recipe differs from thread", code="thread.recipe_identity"
            )
        return recipe

    async def preview_batch(
        self,
        scope: ThreadScope,
        command: PrepareCommand,
        *,
        branch: str,
        document_ids: tuple[str, ...],
    ) -> tuple[PreparedRun, ...]:
        async def identity(prepared: PreparedRun) -> PreparedRun:
            return prepared

        return await self._batch(
            scope, command, branch=branch, document_ids=document_ids, start=identity
        )

    async def _batch[Result](
        self,
        scope: ThreadScope,
        command: PrepareCommand,
        *,
        branch: str,
        document_ids: tuple[str, ...],
        start: Callable[[PreparedRun], Awaitable[Result]],
    ) -> tuple[Result, ...]:
        require_batch_limit(document_ids, self.settings.workflow.max_batch_documents)
        require_batch_members(document_ids, command.document_bound_inputs)
        documents = tuple(
            source_document(reference, sections)
            for reference, sections in await load_thread_documents(
                document_ids, scope, self.settings
            )
        )
        template = RecipeThread(
            **scope.model_dump(),
            thread_id=uuid4().hex,
            branch=branch,
            recipe_id=command.recipe_id,
            revision=1,
            status="draft",
            items=(),
            intent=command.intent or "",
        )
        member_ids = {
            source.document: identifier
            for identifier, source in zip(document_ids, documents, strict=True)
        }

        first = await self._prepare_for(
            template, batch_member_command(command, document_ids[0]), (documents[0],)
        )
        staged = {documents[0].document: first}

        async def prepare_document(
            recipe: Recipe,
            sources: tuple[SourceDocument, ...],
            automation: AutomationPolicy,
        ) -> PreparedRun:
            if sources[0].document in staged:
                return staged.pop(sources[0].document)
            return await self._prepare_for(
                template,
                batch_member_command(
                    command, member_ids[sources[0].document]
                ).model_copy(update={"recipe": recipe, "automation": automation}),
                sources,
            )

        async def validate(values: tuple[PreparedRun, ...]) -> None:
            require_batch_preview(values, command.expected_prepared_sha256)

        return await BatchService(
            BatchPorts(prepare_document, start, validate_prepared=validate)
        ).start_batch(first.recipe, documents, first.automation)

    async def start_batch(
        self,
        scope: ThreadScope,
        command: PrepareCommand,
        *,
        branch: str,
        document_ids: tuple[str, ...],
        batch_id: str | None = None,
    ) -> tuple[RecipeThread, ...]:
        identifier = batch_id or uuid4().hex
        async with (
            self.store.database.client.start_session() as session,
            await session.start_transaction(),
        ):

            async def start(prepared: PreparedRun) -> RecipeThread:
                return await self.store.enqueue(
                    prepared,
                    branch=branch,
                    intent=command.intent or "",
                    batch_id=identifier,
                    session=session,
                )

            return await self._batch(
                scope, command, branch=branch, document_ids=document_ids, start=start
            )


@dataclass(frozen=True)
class DispatchContext:
    owner_id: str
    project_id: str
    thread_id: str
    attempt_id: str
    claim_token: str
    batch_id: str | None
    batch_work: bool


class AccessCheckedAdapter:
    def __init__(
        self, adapter: CompletionAdapter, check: Callable[[], Awaitable[None]]
    ) -> None:
        self.adapter, self.check = adapter, check

    async def complete(
        self, request: CompletionRequest, credentials: Credentials | None = None
    ) -> CompletionResponse:
        await self.check()
        return await self.adapter.complete(request, credentials)

    async def close(self) -> None:
        await self.adapter.close()


class PipelineExecutor:
    """Provider connections and usage adapt to the same generic run ports."""

    def __init__(
        self,
        registry: StepRegistry,
        *,
        project: ProjectConfig,
        connections: ConnectionService,
        usage: ConnectionUsageService,
        access: CurrentCorpusAccess,
        dispatch: DispatchStore | None = None,
        installation: Mapping[Provider, Credentials] | None = None,
        acceptance: Callable[..., Awaitable[Any]] | None = None,
        tools: Callable[[PreparedRun, PreparedStep], ToolRuntime | None] | None = None,
        concurrency: int = 4,
        completion_factory: Callable[[PreparedRun, int], CompletionService | None]
        | None = None,
    ) -> None:
        self.registry, self.project = registry, project
        self.connections, self.usage, self.access = connections, usage, access
        self.dispatch, self.installation = dispatch, installation or {}
        self.acceptance, self.tools = acceptance, tools
        self.limiter = CompletionLimiter(concurrency)
        self.completion_factory = completion_factory

    async def __call__(
        self,
        prepared: PreparedRun,
        thread: RecipeThread,
        checkpoint: Callable[[Checkpoint], Awaitable[None]],
    ) -> RunPorts:
        from .pipeline_tools import PipelineTools

        tool_builder = PipelineTools(self.access, thread.branch)
        resume = await PipelineStore(self.access.database).checkpoints(thread)
        tool_builder.restore(prepared, resume)
        database = self.access.database
        if database is None:
            raise InvalidRequest(
                "Pipeline database is unavailable", code="pipeline.database"
            )
        project = await pinned_project_configuration(
            prepared, PipelineStore(database), self.project
        )
        if (
            prepared.project_configuration is not None
            and self.access.settings is not None
        ):
            validate_configuration(
                project, self.access.settings.installation.current().project, project
            )
        results, _ = build_result_resolver(
            PipelineStore(database), self.registry, self.access
        )

        async def check_access() -> None:
            await self._check_access(prepared, thread, tool_builder, results, database)

        async def require_task(permission: Permission) -> None:
            if self.access.settings is not None:
                await require_project_permission(
                    self.access.settings, database, thread.owner_id, permission
                )

        async def model_access() -> None:
            await require_task(Permission.WORKFLOW_RUN)
            await check_access()

        async def before_step(step: PreparedStep, request: HumanInput | None) -> None:
            spec = self.registry.get(step.kind)
            permission = spec.task_permission if request is not None else None
            await require_task(permission or Permission.WORKFLOW_RUN)

        await check_access()
        try:
            store = await asyncio.to_thread(
                configured_store_selection, project.store_check, prepared.scope
            )
        except InvalidRequest as error:
            raise RunNeedsInput(error.code) from error
        needs_provider = requires_provider(
            prepared.steps[len(resume) :], self.registry, prepared.automation
        )
        service = None
        credentials = None
        if needs_provider:
            try:
                service, credentials = await self._provider(
                    prepared,
                    thread,
                    model_access,
                    project=project,
                    completed_calls=resume[-1].calls_used if resume else 0,
                )
            except ConnectionUnavailable as error:
                raise RunNeedsInput("connection_unavailable") from error
            except RunnerNotReady as error:
                raise RunNeedsInput("runner_unavailable") from error
        return RunPorts(
            self.registry,
            build_provider_execution(service, credentials, check_access),
            StepServices(
                run_bounded,
                store_selection=store,
                result_check=results.checker(prepared.scope),
                accept=self.acceptance
                or PipelineAcceptance(
                    self.access.database,
                    prepared,
                    branch=thread.branch,
                    thread_id=thread.thread_id,
                    access=self.access,
                ),
            ),
            checkpoint,
            software=observed_software_revision(),
            before_step=before_step,
            tools=(lambda step: (self.tools or tool_builder)(prepared, step)),
            discovered_sources=lambda: (
                tool_builder.sessions[prepared.run_id].sources
                if prepared.run_id in tool_builder.sessions
                else ()
            ),
            origin=lambda step, sha256: SavedArtifactOrigin(
                thread_id=thread.thread_id,
                attempt_id=prepared.run_id,
                item_id=f"{prepared.run_id}:{step.id}",
                stage_id=step.id,
                sha256=sha256,
                draft_revision=next(
                    index + 1
                    for index, value in enumerate(prepared.steps)
                    if value.id == step.id
                ),
            ),
        )

    async def _check_access(
        self,
        prepared: PreparedRun,
        thread: RecipeThread,
        tool_builder: Any,
        results: Any,
        database: Any,
    ) -> None:
        try:
            await results.check_bound_results(prepared)
            if prepared.context_reference is not None:
                reused = await results.recorded_context(
                    prepared.context_reference, prepared.scope
                )
                current_settings = (
                    await effective_application_settings(self.access.settings, database)
                    if self.access.settings is not None
                    else None
                )
                if current_settings is None:
                    raise InvalidRequest(
                        "Current context policy is unavailable",
                        code="pipeline.context_unavailable",
                    )
                from .pipeline_context import build_context

                execution = execution_configuration(
                    current_settings, prepared.recipe, self.registry
                )
                await build_context(
                    current_settings,
                    prepared.scope,
                    prepared.documents,
                    context_choice=prepared.context_choice,
                    validation_policy=execution.policy if execution else None,
                    recorded=reused,
                )
        except (ResultGrantUnavailable, CorpusReadAccessDenied) as error:
            raise RunNeedsInput("result_unavailable") from error
        except InvalidRequest as error:
            if error.code != "pipeline.grant_disabled":
                raise
            raise RunNeedsInput("result_unavailable") from error
        await self.access.require_frozen_sources(
            thread.owner_id,
            (*frozen_source_references(prepared), *tool_builder.discovered),
        )
        row = await database["threads"].find_one(
            {
                "_id": thread.thread_id,
                "owner_id": thread.owner_id,
                "project_id": thread.project_id,
                "claim_token": thread.claim_token,
                "status": "running",
            }
        )
        if row is None:
            raise InvalidRequest(
                "Run claim is no longer current", code="pipeline.claim_changed"
            )

    async def _provider(
        self,
        prepared: PreparedRun,
        thread: RecipeThread,
        check_access: Callable[[], Awaitable[None]],
        *,
        completed_calls: int = 0,
        project: ProjectConfig | None = None,
    ) -> tuple[CompletionService, Credentials | None]:
        """The run's stored selection names its connection; keys stay here."""
        selection = prepared.selection
        if selection is None:
            raise InvalidRequest(
                "AI recipe needs a connection", code="pipeline.selection_required"
            )
        credentials: Credentials | None = None
        configuration = project or self.project
        route = require_selection_route(selection, configuration.connection_policy)
        if self.completion_factory is not None:
            scripted = self.completion_factory(prepared, completed_calls)
            if scripted is not None:
                return CompletionService(
                    AccessCheckedAdapter(scripted.adapter, check_access),
                    limiter=scripted.limiter,
                    policy=scripted.policy,
                ), None
        context = DispatchContext(
            thread.owner_id,
            thread.project_id,
            thread.thread_id,
            prepared.run_id,
            thread.claim_token or "",
            thread.batch_id,
            thread.batch_id is not None,
        )

        def wrap_adapter(adapter: CompletionAdapter) -> CompletionAdapter:
            return AccessCheckedAdapter(
                MeteredAdapter(
                    adapter,
                    ConnectionUsageService(
                        self.usage.database, resource_policy=configuration.usage_limits
                    )
                    if prepared.project_configuration is not None
                    else self.usage,
                    thread.owner_id,
                    selection.connection_id,
                    estimated_output_tokens=prepared.limits.estimated_output_tokens,
                    context=UsageContext(
                        project_id=thread.project_id,
                        thread_id=thread.thread_id,
                        batch_id=thread.batch_id,
                        attempt_id=prepared.run_id,
                        batch_work=thread.batch_id is not None,
                    ),
                ),
                check_access,
            )

        if route == "local":
            if self.dispatch is None:
                raise RunnerNotReady("runner_dispatch_unavailable")
            adapter = RemoteCompletionAdapter(
                self.dispatch, context=context, device_id=selection.connection_id
            )
            service = CompletionService(
                wrap_adapter(adapter),
                limiter=self.limiter,
                policy=RetryPolicy(
                    max_attempts=1,
                    timeout_seconds=self.dispatch.policy.completion_deadline_seconds,
                ),
            )
        else:
            credentials = (
                self.installation.get(cast(Provider, selection.provider))
                if selection.connection_id == "installation"
                else await self.connections.credentials(
                    thread.owner_id,
                    selection.connection_id,
                    cast(Provider, selection.provider),
                )
            )
            if credentials is None:
                raise ConnectionUnavailable(
                    "Credentials unavailable",
                    code="connection.installation.unavailable",
                )
            try:
                service = create_api_completion_service(
                    selection.provider, wrap=wrap_adapter
                )
            except GTAInvalidRequestError as error:
                raise ConnectionUnavailable(
                    "Provider unavailable", code="connection.provider.unavailable"
                ) from error
        return service, credentials


async def pinned_project_configuration(
    prepared: PreparedRun, store: PipelineStore, fallback: ProjectConfig
) -> ProjectConfig:
    reference = prepared.project_configuration
    if reference is None:
        return fallback
    if reference.project_id != prepared.scope.project_id:
        raise IntegrityViolation("Pinned project differs from run scope")
    content = await store.blobs.get_blob(reference.sha256)
    if content is None:
        raise IntegrityViolation("Pinned project configuration bytes are missing")
    project = ProjectConfig.model_validate_json(content)
    if project.project_id != reference.project_id:
        raise IntegrityViolation("Pinned project configuration identity differs")
    return project


async def build_pipeline_runtime(
    settings: ApplicationSettings, database: Any = None
) -> PipelineRuntime:
    from datamodel_workflow.steps.kinds.installed import REGISTRY

    if database is None:
        from MongoDBAPI.database_connector import get_db
        from datamodel_workflow.runtime.settings.deployment import (
            load_database_settings,
        )

        database = await get_db(load_database_settings().name)
    settings = await effective_application_settings(settings, database)
    store = PipelineStore(database, worker_policy=settings.workflow.worker)
    await store.ensure_indexes()
    return PipelineRuntime(store, settings, REGISTRY)
