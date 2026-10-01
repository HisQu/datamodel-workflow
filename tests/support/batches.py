"""Atomic batch publication and exact owner-scoped replay on replica Mongo."""

from __future__ import annotations

from datamodel_workflow.runtime.bounded_execution import run_bounded

from datamodel_workflow.runtime.modelling_requests import ModellingRequest

from datamodel_workflow.routes.thread_dependencies import (
    ExtractionPreparations,
    ThreadPreparations,
    ThreadServices,
)

from types import SimpleNamespace
from typing import Any

import pytest_asyncio
import yaml
from fastapi import FastAPI, Header, HTTPException
from gta.completion import Message
from httpx import ASGITransport, AsyncClient

from datamodel_workflow.auth import get_authorized_user
from datamodel_workflow.corpus.models import CorpusReadAccessDenied
from datamodel_workflow.extraction.candidate import prepare_candidate
from datamodel_workflow.extraction.prepared import prepare_extraction
from datamodel_workflow.extraction.release import ExtractionReleaseRef
from datamodel_workflow.core.errors import ResourceNotFound
from datamodel_workflow.generation.context import AnnotationInput, SourceSection
from datamodel_workflow.generation.engine import prepare_annotation
from datamodel_workflow.generation.limits import resolve_output_choice
from datamodel_workflow.extraction.config import ExtractionLimits
from datamodel_workflow.generation.examples import AcceptedExampleGroup
from datamodel_workflow.generation.modelling import (
    AnnotationSourceInput,
    prepare_modelling,
)
from datamodel_workflow.generation.prompts import (
    PromptSource,
    bundled_annotation_prompt,
    example_markers,
    parse_prompt_set,
)
from datamodel_workflow.core.source import SourceDocument
from datamodel_workflow.core.context import DatamodelSnapshotRef
from datamodel_workflow.runtime.corpus.sources import reprocessing_source_references
from datamodel_workflow.routes.thread_batches import create_batch_router
from datamodel_workflow.core.text_references import (
    document_reference,
    segment_reference,
)
from datamodel_workflow.threads.acceptance import AcceptanceService
from datamodel_workflow.threads.batches import BatchService
from datamodel_workflow.threads.models import ModellingDraftRef
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.threads.config import WorkerPolicy
from datamodel_workflow.threads.repository import ThreadRepository
from datamodel_workflow.threads.service import ThreadService
from datamodel_workflow.threads.config import WorkflowConfig
from tests.support.extraction import PROMPT, SOURCE, extraction_contract
from datamodel_workflow.generation.checking import DraftEditScope
from datamodel_workflow.generation.limits import RunLimits
from tests.support.modelling import (
    modelling_scope,
    modelling_evidence,
    modelling_reuse,
    modelling_context,
    modelling_instruction,
    modelling_target,
    modelling_execution,
    SOURCE as MODEL_SOURCE,
    cq_only_recipe,
    modelling_inputs,
    source_document as model_source_document,
)


def scope() -> ThreadScope:
    return ThreadScope(project_id="rg", owner_id="alice")


def source(document_id: str, revision: str = "v1", text: str | None = None):
    return document_reference(
        project_id="rg",
        corpus_id="rg",
        document_id=document_id,
        revision=revision,
        text=text or f"Person {document_id}\nPlace",
    )


def request(batch_id: str, document_ids: list[str] | None = None) -> dict[str, Any]:
    return {
        "batch_id": batch_id,
        "branch": "review",
        "task": "annotation",
        "document_ids": document_ids or ["source1", "source2"],
        "intent": "Find persons",
        "selection": {"provider": "test", "model": "test"},
    }


@pytest_asyncio.fixture
async def batch_env(disposable_mongo, request):
    workflow = WorkflowConfig(**getattr(request, "param", {}))
    repository = ThreadRepository(disposable_mongo)
    service = ThreadService(
        repository,
        AcceptanceService(disposable_mongo, bounded_executor=run_bounded),
        policy=WorkerPolicy(),
    )
    await repository.ensure_indexes()
    await BatchService(
        service, max_batch_documents=workflow.max_batch_documents
    ).ensure_indexes()
    prepared_calls: list[str] = []
    padding = [0]
    draft = ModellingDraftRef(
        model_thread_id="model", draft_item_id="draft", draft_revision=1
    )
    candidate = prepare_candidate(
        prompt_source=SOURCE,
        prompt_text=PROMPT,
        contract=extraction_contract(),
        model_draft=draft,
    )
    candidate_calls: list[str] = []
    extraction_calls: list[str] = []
    released_calls: list[tuple[str, str, str]] = []
    release_ref = ExtractionReleaseRef(
        release_sha256="e" * 64,
        candidate_sha256=candidate.candidate_sha256,
        publication_commit_sha="a" * 40,
        policy_sha256="b" * 64,
        mapping_sha256="c" * 64,
    )
    model_calls: list[str] = []
    frozen_calls: list[tuple[str, ...]] = []
    frozen_denied = [False]
    model_suffix = [""]
    model_material = [False]
    saved_model_prompts: dict[tuple[str, str, str], str] = {}
    allowed_branches = {"review"}

    async def prepare(body, owner):
        prepared_calls.append(body.document_id)
        output = resolve_output_choice(
            body.output_choice, max_output_tokens=4096, estimated_output_tokens=4096
        )
        text = f"Person {body.document_id}\nPlace"
        inputs = AnnotationInput(
            document=source(body.document_id),
            document_text=text,
            intent=body.intent,
            header=SourceSection(
                text=f"Person {body.document_id}", start=0, end=len(text) - 6
            ),
            subentries=(
                SourceSection(text="Place", start=len(text) - 5, end=len(text)),
            ),
            snapshot=DatamodelSnapshotRef(commit_sha="a" * 40, closure_sha256="b" * 64),
            selection=body.selection,
            configuration_sha256="d" * 64,
            guidelines="### Kategorie: Names\n#### Label: Person",
            feedback_limit=0,
            max_output_tokens=output.max_output_tokens,
            estimated_output_tokens=output.estimated_output_tokens,
        )
        run = prepare_annotation(
            inputs,
            prompt_yaml=bundled_annotation_prompt(),
            source=PromptSource(
                repository="HisQu/Prompts",
                commit_sha="c" * 40,
                path="prompts/rg_annotation_v1.yaml",
                scope="default",
            ),
        )
        if padding[0]:
            run = run.model_copy(
                update={"messages": (Message(role="user", content="x" * padding[0]),)}
            )
        return run

    async def check_branch(branch):
        if branch not in allowed_branches:
            raise HTTPException(403, "branch access denied")

    async def service_factory():
        return service

    async def check_frozen_sources(_service, owner, references):
        assert owner == scope() and references
        frozen_calls.append(tuple(reference.document_id for reference in references))
        if frozen_denied[0]:
            raise CorpusReadAccessDenied("current source access denied")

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
        assert scope == ThreadScope(project_id="rg", owner_id="alice")
        assert len(document_ids) == 1 and selected_cqs is None
        document_id = document_ids[0]
        model_calls.append(document_id)
        primary = model_source_document(
            document_id, f"Person {document_id}{model_suffix[0]}"
        )
        pinned_bob = model_source_document(
            "source2", f"Person source2{model_suffix[0]}"
        )
        recipe = cq_only_recipe()
        if personal_prompt is not None:
            recipe = saved_model_prompts[
                (
                    personal_prompt.owner_id,
                    personal_prompt.set_id,
                    personal_prompt.commit_sha,
                )
            ]
        if model_material[0]:
            content = yaml.safe_load(recipe)
            content["materials"] = {"bob": pinned_bob.document.model_dump(mode="json")}
            content["stages"][0]["messages"][0]["template"] += (
                "\nReference: {material.bob}"
            )
            recipe = yaml.safe_dump(content)
        prompt_set = parse_prompt_set(recipe)
        output = resolve_output_choice(
            output_choice, max_output_tokens=4096, estimated_output_tokens=4096
        )
        markers = example_markers(prompt_set)
        inputs = modelling_inputs(
            evidence=modelling_evidence(
                sources=(primary,),
                reference_materials=(pinned_bob,)
                if model_material[0] and document_id != "source2"
                else (),
                annotation_sources=(
                    AnnotationSourceInput(
                        source_id=primary.source_id,
                        header=SourceSection(
                            text=primary.text, start=0, end=len(primary.text)
                        ),
                        allowed_labels=("Person",),
                    ),
                )
                if any(stage.parser == "annotation" for stage in prompt_set.stages)
                else (),
            ),
            reuse=modelling_reuse(
                example_groups=tuple(
                    AcceptedExampleGroup(
                        task=task,
                        examples=(),
                        requested_count=max(
                            count for count in counts if count is not None
                        ),
                        selection_reason="no_accepted_examples",
                    )
                    for task, counts in markers.items()
                )
            ),
            scope=modelling_scope(branch=branch),
            instruction=modelling_instruction(intent=intent),
            execution=modelling_execution(
                selection=selection,
                limits=RunLimits(
                    **{
                        **modelling_execution().limits.model_dump(),
                        "max_output_tokens": output.max_output_tokens,
                        "estimated_output_tokens": output.estimated_output_tokens,
                    }
                ),
            ),
            context=modelling_context(context_choice=context_choice),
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
        prompt_source = MODEL_SOURCE
        if personal_prompt is not None:
            prompt_source = MODEL_SOURCE.model_copy(
                update={
                    "scope": "personal",
                    "owner_id": personal_prompt.owner_id,
                    "commit_sha": personal_prompt.commit_sha,
                    "path": f"prompts/personal/{personal_prompt.owner_id}/{personal_prompt.set_id}.yaml",
                }
            )
        return prepare_modelling(inputs, prompt_yaml=recipe, source=prompt_source)

    async def saved_candidate(_service, owner, selected_draft, branch):
        assert owner == scope() and selected_draft == draft and branch == "review"
        candidate_calls.append(branch)
        return candidate

    async def prepare_extraction_item(
        owner, selected_candidate, document_id, intent, selection, *, output_choice=None
    ):
        assert owner == scope() and selected_candidate == candidate
        extraction_calls.append(document_id)
        text = f"Person {document_id}"
        document = source(document_id, text=text)
        item_source = SourceDocument(
            source_id=document_id,
            document=document,
            text=text,
            segments=(
                segment_reference(
                    document=document,
                    segment_id="whole",
                    text=text,
                    start=0,
                    end=len(text),
                ),
            ),
        )
        return prepare_extraction(
            candidate,
            source=item_source,
            intent=intent,
            selection=selection,
            limits=ExtractionLimits(
                **resolve_output_choice(
                    output_choice, max_output_tokens=4096, estimated_output_tokens=4096
                ).model_dump()
            ),
        )

    async def prepare_released_run(
        owner,
        release_sha256,
        document_id,
        intent,
        selection,
        *,
        branch,
        output_choice=None,
    ):
        if (
            owner != scope()
            or branch != "review"
            or release_sha256 != release_ref.release_sha256
        ):
            raise ResourceNotFound("release not found in requested scope")
        released_calls.append((release_sha256, document_id, branch))
        original = await prepare_extraction_item(
            owner,
            candidate,
            document_id,
            intent,
            selection,
            output_choice=output_choice,
        )
        return prepare_extraction(
            original.candidate,
            source=original.source,
            intent=intent,
            selection=selection,
            release=release_ref,
            limits=original,
        )

    async def authorized(x_test_owner: str = Header(default="alice")):
        return {"_id": x_test_owner}

    app = FastAPI()
    app.dependency_overrides[get_authorized_user] = authorized
    app.include_router(
        create_batch_router(
            source_references=reprocessing_source_references,
            project_id="rg",
            max_batch_documents=workflow.max_batch_documents,
            services=ThreadServices(
                service_factory=service_factory,
                check_branch=check_branch,
                check_frozen_sources=check_frozen_sources,
            ),
            preparations=ThreadPreparations(
                annotation=prepare, modelling=prepare_model
            ),
            extraction=ExtractionPreparations(
                saved_candidate=saved_candidate,
                run=prepare_extraction_item,
                released=prepare_released_run,
            ),
        )
    )
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        yield SimpleNamespace(
            db=disposable_mongo,
            repository=repository,
            service=service,
            client=client,
            prepared_calls=prepared_calls,
            allowed_branches=allowed_branches,
            padding=padding,
            draft=draft,
            candidate=candidate,
            candidate_calls=candidate_calls,
            release_ref=release_ref,
            released_calls=released_calls,
            extraction_calls=extraction_calls,
            model_calls=model_calls,
            frozen_calls=frozen_calls,
            frozen_denied=frozen_denied,
            model_suffix=model_suffix,
            model_material=model_material,
            saved_model_prompts=saved_model_prompts,
        )
