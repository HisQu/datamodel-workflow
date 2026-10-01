"""Shared HTTP and worker harness for modelling thread behavior tests."""

from __future__ import annotations

from datamodel_workflow.runtime.bounded_execution import run_bounded

from datamodel_workflow.runtime.modelling_requests import ModellingRequest

from datamodel_workflow.routes.thread_dependencies import (
    ExtractionPreparations,
    ThreadPreparations,
    ThreadServices,
    ThreadSources,
)
from datamodel_workflow.threads.saved_artifacts import SavedArtifactContext

from collections.abc import AsyncIterator

import pytest_asyncio
from fastapi import FastAPI, Header, HTTPException
from httpx import ASGITransport, AsyncClient

from datamodel_workflow.auth import get_authorized_user
from datamodel_workflow.corpus.models import CorpusReadAccessDenied
from datamodel_workflow.core.errors import InvalidRequest, ResourceNotFound
from datamodel_workflow.extraction.draft_bundle import candidate_from_modelling
from datamodel_workflow.extraction.config import ExtractionLimits
from datamodel_workflow.extraction.prepared import prepare_extraction
from datamodel_workflow.generation.context import (
    SourceSection,
)
from datamodel_workflow.generation.modelling import (
    AnnotationSourceInput,
    ModellingInput,
    prepare_modelling,
)
from datamodel_workflow.generation.prompts import (
    bundled_modelling_prompt,
    example_markers,
    parse_prompt_set,
)
from datamodel_workflow.generation.examples import AcceptedExampleGroup
from datamodel_workflow.generation.limits import OutputChoice, resolve_output_choice
from datamodel_workflow.generation.search import merge_evidence_sources
from datamodel_workflow.threads.commands import StartAnnotation
from datamodel_workflow.routes.threads import create_thread_router
from datamodel_workflow.runtime.corpus.sources import reprocessing_source_references
from datamodel_workflow.routes.thread_batches import create_batch_router
from datamodel_workflow.threads.config import WorkflowConfig
from datamodel_workflow.runtime.corpus.sources import RgCorpusSource
from datamodel_workflow.threads.acceptance import AcceptanceService
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.threads.modelling_drafts import load_saved_modelling_draft
from datamodel_workflow.threads.repository import ThreadRepository
from datamodel_workflow.threads.service import ThreadService
from datamodel_workflow.threads.saved_artifacts import resolve_saved_artifact
from tests.support.modelling import SOURCE, modelling_inputs, source_document
from tests.support.modelling import (
    modelling_scope,
    modelling_evidence,
    modelling_reuse,
    modelling_context,
    modelling_instruction,
    modelling_target,
    modelling_execution,
)
from datamodel_workflow.generation.checking import DraftEditScope
from tests.support.modelling_actions import POLICY
from tests.support.extraction import (
    PROMPT as EXTRACTION_PROMPT,
    SOURCE as EXTRACTION_SOURCE,
)
from datamodel_workflow.validation.models import ValidationPolicy


@pytest_asyncio.fixture
async def model_http(
    disposable_mongo,
) -> AsyncIterator[tuple[AsyncClient, ThreadService, object, dict[str, object]]]:
    repository = ThreadRepository(disposable_mongo)
    acceptance = AcceptanceService(disposable_mongo, bounded_executor=run_bounded)
    service = ThreadService(repository, acceptance, policy=POLICY)
    await acceptance.ensure_indexes()
    state: dict[str, object] = {
        "sources": {
            "s1": source_document("s1", "Alice petitioned."),
            "s2": source_document("s2", "Bob petitioned."),
        },
        "fixtures": [],
        "calls": [],
        "preparations": [],
        "choices": [],
        "allowed_branches": {"proposal"},
    }

    async def prepare_annotation(_body: StartAnnotation, _scope: ThreadScope):
        raise AssertionError(
            "annotation preparation must not run for a modelling thread"
        )

    async def check_branch(branch: str) -> None:
        if branch not in state["allowed_branches"]:
            raise HTTPException(403, "branch access denied")

    async def load_documents(document_ids: list[str], scope: ThreadScope):
        if scope.project_id != "rg":
            raise HTTPException(403, "project access denied")
        sources = state["sources"]
        assert isinstance(sources, dict)
        try:
            return tuple(sources[item].document for item in document_ids)
        except KeyError:
            raise ResourceNotFound("source not found") from None

    async def prepare_model(request: ModellingRequest, *, scope: ThreadScope):
        document_ids, intent, branch, selection = (
            request.document_ids,
            request.intent,
            request.branch,
            request.selection,
        )
        personal_prompt, context_choice, selected_cqs = (
            request.personal_prompt,
            request.context_choice,
            request.selected_cqs,
        )
        output_choice = request.output_choice
        artifact_inputs = request.artifact_inputs
        preparations = state["preparations"]
        assert isinstance(preparations, list)
        preparations.append((document_ids, intent, branch, scope.owner_id))
        choices = state["choices"]
        assert isinstance(choices, list)
        choices.append(personal_prompt)
        sources = state["sources"]
        assert isinstance(sources, dict)
        selected_sources = tuple(sources[item] for item in document_ids)
        select_annotations = state.get("select_annotations")
        selected_annotations = (
            await select_annotations(selected_sources, branch, scope)
            if select_annotations is not None
            else ()
        )
        labels = state.get("annotation_labels")
        annotation_sources = (
            tuple(
                AnnotationSourceInput(
                    source_id=item.source_id,
                    header=SourceSection(text=item.text, start=0, end=len(item.text)),
                    allowed_labels=labels,
                )
                for item in selected_sources
            )
            if labels
            else ()
        )
        inputs: ModellingInput = modelling_inputs(
            instruction=modelling_instruction(intent=intent),
            scope=modelling_scope(branch=branch),
            execution=modelling_execution(selection=selection),
            evidence=modelling_evidence(
                sources=selected_sources, annotation_sources=annotation_sources
            ),
            context=modelling_context(
                context_choice=context_choice,
                guidelines="### Kategorie: Names\n#### Label: Person"
                if selected_annotations
                else "",
            ),
            reuse=modelling_reuse(
                selected_cqs=selected_cqs, selected_annotations=selected_annotations
            ),
            target=modelling_target(
                edit=DraftEditScope(
                    **{
                        **modelling_target().edit.model_dump(),
                        "schema_term_mode": context_choice.schema_term_mode
                        if context_choice
                        else None,
                    }
                )
            ),
        )
        inputs = ModellingInput.model_validate(
            {
                **{name: getattr(inputs, name) for name in ModellingInput.model_fields},
                **state.get("modelling_input_overrides", {}),
            }
        )
        if output_choice is not None:
            output = resolve_output_choice(
                output_choice,
                max_output_tokens=inputs.execution.limits.max_output_tokens,
                estimated_output_tokens=inputs.execution.limits.estimated_output_tokens,
            )
            inputs = inputs.model_copy(
                update={
                    "execution": inputs.execution.model_copy(
                        update={
                            "limits": inputs.execution.limits.model_copy(
                                update=output.model_dump()
                            ),
                        }
                    ),
                }
            )
        source = SOURCE
        prompt_yaml = state.get("prompt_yaml") or bundled_modelling_prompt()
        if personal_prompt is not None:
            source = SOURCE.model_copy(
                update={
                    "scope": "personal",
                    "owner_id": personal_prompt.owner_id,
                    "repository": state.get(
                        "personal_prompt_repository", SOURCE.repository
                    ),
                    "path": f"prompts/personal/{personal_prompt.owner_id}/{personal_prompt.set_id}.yaml",
                    "commit_sha": personal_prompt.commit_sha,
                }
            )
            prompt_yaml = state.get("personal_prompt_bytes") or prompt_yaml.replace(
                "Help a historian develop a model",
                "Help a researcher develop a model",
            )
        marker_groups = example_markers(parse_prompt_set(prompt_yaml))
        prompt_set = parse_prompt_set(prompt_yaml)
        selections = artifact_inputs or {}
        if set(selections) != set(prompt_set.external_inputs):
            raise InvalidRequest(
                "selected saved artifacts must match the recipe aliases",
                code="recipe.saved_artifact_bindings_mismatch",
            )
        if selections:
            resolved_artifacts = [
                await resolve_saved_artifact(
                    repository,
                    scope,
                    SavedArtifactContext(
                        branch=branch,
                        snapshot_sha256=inputs.scope.snapshot.closure_sha256,
                        primary_sources=tuple(
                            item.document for item in selected_sources
                        ),
                    ),
                    alias=alias,
                    kind=kind,
                    selector=selections[alias],
                    check_frozen_sources=check_frozen_sources,
                )
                for alias, kind in prompt_set.external_inputs.items()
            ]
            inherited_sources = tuple(
                source
                for item in resolved_artifacts
                for source in item.evidence_sources
            )
            merged_sources = merge_evidence_sources(
                (*selected_sources, *inputs.evidence.reference_materials),
                inherited_sources,
            )
            primary_documents = {source.document for source in selected_sources}
            inputs = inputs.model_copy(
                update={
                    "reuse": inputs.reuse.model_copy(
                        update={
                            "selected_artifacts": tuple(
                                item.selected for item in resolved_artifacts
                            ),
                        }
                    ),
                    "evidence": inputs.evidence.model_copy(
                        update={
                            "reference_materials": tuple(
                                source
                                for source in merged_sources
                                if source.document not in primary_documents
                            ),
                        }
                    ),
                }
            )
        if marker_groups:
            inputs = inputs.model_copy(
                update={
                    "reuse": inputs.reuse.model_copy(
                        update={
                            "example_groups": tuple(
                                AcceptedExampleGroup(
                                    task=task,
                                    examples=(),
                                    requested_count=max(
                                        count for count in counts if count is not None
                                    ),
                                    selection_reason="no_accepted_examples",
                                )
                                for task, counts in marker_groups.items()
                            )
                        }
                    )
                }
            )
        return prepare_modelling(inputs, prompt_yaml=prompt_yaml, source=source)

    async def factory() -> ThreadService:
        return service

    async def check_frozen_sources(_service, _scope, references):
        excluded = state.get("excluded_sources", set())
        if any(reference in excluded for reference in references):
            raise CorpusReadAccessDenied("discovered source excluded")

    async def configured_candidate(_scope: ThreadScope):
        raise HTTPException(409, "select a saved modelling draft")

    async def saved_candidate(_service, scope, draft, branch):
        loaded = await load_saved_modelling_draft(
            _service.repository,
            scope,
            draft,
            branch,
            check_frozen_sources=check_frozen_sources,
        )
        prepared, output = loaded.prepared, loaded.output
        return candidate_from_modelling(
            prepared,
            output,
            prompt_source=EXTRACTION_SOURCE,
            prompt_text=EXTRACTION_PROMPT,
            policy=ValidationPolicy(
                require_reviewed=False, require_shapes=True, scope="document"
            ),
            model_draft=draft,
        )

    async def prepare_extraction_run(
        scope,
        candidate,
        document_id,
        intent,
        selection,
        *,
        output_choice: OutputChoice | None = None,
    ):
        sources = state["sources"]
        assert isinstance(sources, dict)
        if scope.project_id != "rg" or document_id not in sources:
            raise HTTPException(404, "source not found")
        defaults = ExtractionLimits()
        output = resolve_output_choice(
            output_choice,
            max_output_tokens=defaults.max_output_tokens,
            estimated_output_tokens=defaults.estimated_output_tokens,
        )
        limits = defaults.model_copy(update=output.model_dump())
        return prepare_extraction(
            candidate,
            source=sources[document_id],
            intent=intent,
            selection=selection,
            limits=limits,
        )

    async def authorized(x_test_owner: str = Header(default="alice")) -> dict[str, str]:
        return {"_id": x_test_owner}

    app = FastAPI()
    app.dependency_overrides[get_authorized_user] = authorized
    app.include_router(
        create_thread_router(
            project_id="rg",
            services=ThreadServices(
                service_factory=factory,
                check_branch=check_branch,
                check_frozen_sources=check_frozen_sources,
            ),
            preparations=ThreadPreparations(
                annotation=prepare_annotation, modelling=prepare_model
            ),
            extraction=ExtractionPreparations(
                candidate=configured_candidate,
                saved_candidate=saved_candidate,
                run=prepare_extraction_run,
            ),
            sources=ThreadSources(
                load_documents=load_documents,
                normalize_document_id=RgCorpusSource.normalize_document_id,
            ),
        )
    )
    app.include_router(
        create_batch_router(
            source_references=reprocessing_source_references,
            project_id="rg",
            max_batch_documents=WorkflowConfig().max_batch_documents,
            services=ThreadServices(
                service_factory=factory,
                check_branch=check_branch,
                check_frozen_sources=check_frozen_sources,
            ),
            preparations=ThreadPreparations(
                annotation=prepare_annotation, modelling=prepare_model
            ),
        )
    )
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        yield client, service, disposable_mongo, state
