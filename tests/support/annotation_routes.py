"""Shared HTTP harness for saved annotation thread route tests."""

from __future__ import annotations

from datamodel_workflow.runtime.bounded_execution import run_bounded

import pytest_asyncio
from datamodel_workflow.routes.thread_dependencies import (
    ThreadPreparations,
    ThreadServices,
    ThreadSources,
)

from fastapi import FastAPI, Header, HTTPException
from httpx import ASGITransport, AsyncClient

from datamodel_workflow.auth import get_authorized_user
from datamodel_workflow.core.errors import ResourceNotFound
from datamodel_workflow.generation.context import AnnotationInput, SourceSection
from datamodel_workflow.generation.engine import prepare_annotation
from datamodel_workflow.generation.limits import resolve_output_choice
from datamodel_workflow.generation.prompts import (
    PromptSource,
    bundled_annotation_prompt,
)
from datamodel_workflow.core.context import DatamodelSnapshotRef
from datamodel_workflow.threads.commands import StartAnnotation
from datamodel_workflow.routes.threads import create_thread_router
from datamodel_workflow.core.text_references import document_reference
from datamodel_workflow.threads.acceptance import AcceptanceService
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.threads.config import WorkerPolicy, WorkflowConfig
from datamodel_workflow.threads.repository import ThreadRepository
from datamodel_workflow.threads.service import ThreadService

POLICY = WorkerPolicy(poll_seconds=0.01)
WORKFLOW = WorkflowConfig()
SNAPSHOT = DatamodelSnapshotRef(commit_sha="a" * 40, closure_sha256="b" * 64)
PROMPT = PromptSource(
    repository="HisQu/Prompts",
    commit_sha="c" * 40,
    path="prompts/rg_annotation_v1.yaml",
    scope="default",
)


@pytest_asyncio.fixture
async def http_workflow(disposable_mongo):
    repository = ThreadRepository(disposable_mongo)
    acceptance = AcceptanceService(disposable_mongo, bounded_executor=run_bounded)
    service = ThreadService(repository, acceptance, policy=POLICY)
    service.source_versions = {}
    await acceptance.ensure_indexes()
    prepared_count = []

    async def prepare(body: StartAnnotation, scope: ThreadScope):
        prepared_count.append(body.thread_id)
        output = resolve_output_choice(
            body.output_choice,
            max_output_tokens=WORKFLOW.max_output_tokens,
            estimated_output_tokens=WORKFLOW.estimated_output_tokens,
        )
        header = "😀 Abardus"
        subentry = "Roma"
        source_text = f"{header}\n{subentry}"
        inputs = AnnotationInput(
            document=document_reference(
                project_id=scope.project_id,
                corpus_id="rg",
                document_id=body.document_id,
                revision="source-v1",
                text=source_text,
            ),
            document_text=source_text,
            intent=body.intent,
            header=SourceSection(text=header, start=0, end=len(header)),
            subentries=(
                SourceSection(
                    text=subentry,
                    start=len(header) + 1,
                    end=len(source_text),
                ),
            ),
            snapshot=SNAPSHOT,
            selection=body.selection,
            context_choice=body.context_choice,
            configuration_sha256="d" * 64,
            guidelines="### Kategorie: Names\n#### Label: Person\n#### Label: Place",
            feedback_limit=0,
            max_output_tokens=output.max_output_tokens,
            estimated_output_tokens=output.estimated_output_tokens,
        )
        return prepare_annotation(
            inputs,
            prompt_yaml=bundled_annotation_prompt(),
            source=PROMPT,
        )

    async def check_branch(branch: str):
        if branch not in {"main", "review"}:
            raise HTTPException(403, "branch access denied")

    async def service_factory():
        return service

    async def load_documents(document_ids: list[str], scope: ThreadScope):
        if "missing" in document_ids:
            raise ResourceNotFound("source document not found")
        return tuple(
            document_reference(
                project_id=scope.project_id,
                corpus_id="rg",
                document_id=document_id,
                revision=service.source_versions.get(document_id, "source-v1"),
                text="😀 Abardus\nRoma" + service.source_versions.get(document_id, ""),
            )
            for document_id in document_ids
        )

    async def authorized(x_test_owner: str = Header(default="alice")):
        return {"_id": x_test_owner}

    app = FastAPI()
    app.dependency_overrides[get_authorized_user] = authorized
    app.include_router(
        create_thread_router(
            project_id="rg",
            capabilities=lambda: {
                "can_save_intent": True,
                "annotation_ready": False,
                "datamodel_generation_ready": False,
                "reasons": ["core_snapshot_unconfigured"],
                "stages": {"intent": True, "annotation": False, "datamodel": False},
            },
            services=ThreadServices(
                service_factory=service_factory, check_branch=check_branch
            ),
            preparations=ThreadPreparations(annotation=prepare),
            sources=ThreadSources(corpus_id="rg", load_documents=load_documents),
        )
    )
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        yield client, service, disposable_mongo, prepared_count
