"""Explicit runtime assembly; engine, queue and validation never bootstrap the app."""

from __future__ import annotations

import asyncio
import os
from collections.abc import Callable, Sequence
from dataclasses import replace

from fastapi import HTTPException
from gta.completion import (
    CompletionLimiter,
    CompletionResponse,
    CompletionService,
    Credentials,
    Message,
    RetryPolicy,
)
from gta.completion.mock import MockAdapter
from gta.completion.providers import (
    AnthropicAdapter,
    GeminiAdapter,
    KISSKIAdapter,
    OpenAIAdapter,
)
from gta.completion.service import CompletionAdapter

from .application_settings import ApplicationSettings
from .content_hash import utf8_sha256
from .datamodel_snapshots.resolver import SnapshotResolver
from .generation.context import (
    AnnotationInput,
    PreparedRun,
    PromptSource,
    SourceSection,
)
from .generation.engine import prepare_annotation, run_annotation
from .generation.examples import load_document_index, select_examples
from .generation.prompts import personal_prompt_path, read_pinned_prompt
from .generation.source_texts import current_rg_texts
from .knowledge.loading import full_context_from_snapshot
from .projects.context import DatamodelSnapshotRef
from .routes.threads import StartAnnotation
from .snapshot_runtime import get_snapshot_source
from .text_references import DocumentRef, document_reference
from .threads.acceptance import AcceptanceService
from .threads.models import ThreadScope
from .threads.repository import MongoDocument, ThreadRepository
from .threads.service import ThreadService, prepared_run


async def thread_service(settings: ApplicationSettings) -> ThreadService:
    from MongoDBAPI.database_connector import get_db  # type: ignore[import-untyped]

    database = await get_db(os.environ.get("MONGO_DB", "UserData"))
    return ThreadService(
        ThreadRepository(database),
        AcceptanceService(database),
        policy=settings.workflow.worker,
    )


async def check_branch(branch: str) -> None:
    from .branch_storage import resolve_branch_context

    await resolve_branch_context(branch)


async def load_thread_document(
    document_id: str, scope: ThreadScope, settings: ApplicationSettings
) -> tuple[DocumentRef, tuple[str, ...]]:
    """Resolve the current RG source once for both inbox intent and preparation."""
    from MongoDBAPI import RG_raw  # type: ignore[import-untyped]

    if scope.project_id != settings.project.project_id:
        raise HTTPException(403, "Project access denied")
    raw = await RG_raw.get_regest_raw_by_regest_id(document_id)
    if raw is None:
        raise LookupError("source document not found")
    texts = (raw.header or "", *(raw.subentries or []))
    text = "\n".join(texts)
    if len(text) > settings.workflow.max_source_characters:
        raise ValueError("source exceeds the configured annotation size limit")
    return document_reference(
        project_id=scope.project_id,
        corpus_id=settings.project.corpus_id,
        document_id=document_id,
        revision=utf8_sha256(text),
        text=text,
    ), texts


async def load_thread_references(
    document_ids: list[str], scope: ThreadScope, settings: ApplicationSettings
) -> tuple[DocumentRef, ...]:
    """Resolve bounded linked documents through the same source path as generation."""
    if len(document_ids) > 20:
        raise ValueError("thread supports at most 20 linked documents")
    found = await asyncio.gather(*(
        load_thread_document(identifier, scope, settings)
        for identifier in document_ids
    ))
    return tuple(document for document, _ in found)


def thread_capabilities(settings: ApplicationSettings) -> dict[str, object]:
    """Cheap configuration preflight; preparation still verifies pinned source closure."""
    reasons: list[str] = []
    if settings.snapshot_catalog is None:
        reasons.append("core_snapshot_unconfigured")
    prompt = settings.workflow.prompt_source
    if prompt is None or prompt.ref_type != "commit":
        reasons.append("annotation_prompt_unconfigured")
    if settings.workflow.knowledge is None:
        reasons.append("knowledge_ownership_unconfigured")
    ready = not reasons
    return {
        "can_save_intent": True,
        "annotation_ready": ready,
        "datamodel_generation_ready": False,
        "reasons": reasons,
        "stages": {"intent": True, "annotation": ready, "datamodel": False},
    }


async def prepare_request(
    body: StartAnnotation, scope: ThreadScope, settings: ApplicationSettings
) -> PreparedRun:
    """Only server-loaded documents, prompt bytes and complete configured snapshots enter a run."""
    catalog = settings.snapshot_catalog
    prompt = settings.workflow.prompt_source
    if catalog is None:
        raise HTTPException(
            409,
            "Configure the complete Core snapshot before starting new annotation work.",
        )
    if prompt is None or prompt.ref_type != "commit":
        raise HTTPException(
            409, "Configure an annotation prompt at an exact Git commit."
        )
    if settings.workflow.knowledge is None:
        raise HTTPException(
            409, "Configure knowledge module ownership before new annotation work."
        )
    document, texts = await load_thread_document(body.document_id, scope, settings)
    text = "\n".join(texts)
    sections: list[SourceSection] = []
    offset = 0
    for part in texts:
        sections.append(SourceSection(text=part, start=offset, end=offset + len(part)))
        offset += len(part) + 1
    resolver = SnapshotResolver(get_snapshot_source())
    resolution = await asyncio.to_thread(
        resolver.resolve,
        root_module_ids=catalog.root_module_ids,
        modules=catalog.modules,
        import_map=catalog.import_map,
    )
    build = resolution.build
    guidelines: list[str] = []
    for module in build.manifest.modules:
        for artifact in module.artifacts:
            if artifact.role == "guidelines":
                source = artifact.source
                pinned = await asyncio.to_thread(
                    resolver.source.read_pinned_file,
                    source.repository,
                    source.commit_sha,
                    source.path,
                )
                guidelines.append(pinned.content.decode("utf-8"))
    if not guidelines:
        raise HTTPException(
            409,
            "The selected snapshot needs annotation guidelines with explicit labels.",
        )
    if body.personal_prompt is None:
        prompt_source = PromptSource(
            repository=prompt.repository,
            commit_sha=prompt.ref_name,
            path=prompt.path,
            scope="default",
        )
    else:
        choice = body.personal_prompt
        prompt_source = PromptSource(
            repository=prompt.repository,
            commit_sha=choice.commit_sha,
            path=personal_prompt_path(choice.owner_id, choice.set_id),
            scope="personal",
            owner_id=choice.owner_id,
        )
    prompt_yaml = await asyncio.to_thread(read_pinned_prompt, prompt_source)
    root = next(
        module
        for module in build.manifest.modules
        if module.module_id == catalog.root_module_ids[0]
    )
    try:
        context = await asyncio.to_thread(
            full_context_from_snapshot,
            resolver,
            build,
            settings.workflow.knowledge,
            token_budget=settings.workflow.context_token_budget,
        )
    except ValueError as error:
        raise HTTPException(409, str(error)) from error
    index_path, index_revision = (
        settings.workflow.index_path,
        settings.workflow.index_revision,
    )
    if (index_path is None) != (index_revision is None):
        raise HTTPException(409, "Configure both example index path and revision.")
    ranker = None
    configured_index_missing = False
    if index_path is not None and index_revision is not None:
        try:
            ranker = await asyncio.to_thread(
                load_document_index, index_path, index_revision
            )
        except FileNotFoundError:
            configured_index_missing = True
    from MongoDBAPI.database_connector import get_db

    database = await get_db(os.environ.get("MONGO_DB", "UserData"))
    accepted = AcceptanceService(database)

    async def current_sources(
        references: Sequence[DocumentRef],
    ) -> dict[DocumentRef, str]:
        return await current_rg_texts(
            database[os.environ.get("RG_RAW_COLLECTION", "RG_raw")],
            references,
            project_id=scope.project_id,
            corpus_id=settings.project.corpus_id,
        )

    examples = await select_examples(
        accepted=accepted,
        ranker=ranker,
        current_loader=current_sources,
        query=document,
        query_text=text,
        branch=body.branch,
        task="annotation",
        snapshot_sha256=build.closure_sha256,
        max_examples=settings.workflow.max_examples,
        candidate_limit=settings.workflow.example_candidate_limit,
    )
    if configured_index_missing and examples.reason == "missing_index":
        examples = replace(examples, reason="configured_index_missing")
    inputs = AnnotationInput(
        document=document,
        document_text=text,
        intent=body.intent,
        header=sections[0],
        subentries=tuple(sections[1:]),
        snapshot=DatamodelSnapshotRef(
            commit_sha=root.tbox.commit_sha, closure_sha256=build.closure_sha256
        ),
        selection=body.selection,
        configuration_sha256=utf8_sha256(settings.model_dump_json()),
        guidelines="\n\n".join(guidelines),
        context_text=context.text,
        context_identity_sha256=context.identity_sha256,
        examples=examples.examples,
        example_selection_reason=examples.reason,
        request_token_budget=settings.workflow.request_token_budget,
        feedback_limit=settings.workflow.feedback_limit,
        max_output_tokens=settings.workflow.max_output_tokens,
    )
    return prepare_annotation(inputs, prompt_yaml=prompt_yaml, source=prompt_source)


class AnnotationExecutor:
    """One limiter shared by all worker tasks. GTA owns provider SDKs and transport retries."""

    def __init__(self, concurrency: int) -> None:
        self.limiter = CompletionLimiter(concurrency)

    async def __call__(self, payload: MongoDocument) -> tuple[MongoDocument, bool]:
        prepared = prepared_run(payload)
        provider = prepared.selection.provider
        factories: dict[str, Callable[[], CompletionAdapter]] = {
            "openai": OpenAIAdapter,
            "google": GeminiAdapter,
            "kisski": KISSKIAdapter,
            "anthropic": AnthropicAdapter,
        }
        credentials = None
        adapter: CompletionAdapter
        if provider == "test":
            # Explicit synthetic no-entity output exercises persistence, never historical accuracy.
            output = "Header:\nEntities:\nSubentries:\n" + "\n".join(
                f"Subentry {number}:\nEntities:"
                for number in range(1, len(prepared.subentries) + 1)
            )
            adapter = MockAdapter(
                [CompletionResponse(message=Message(role="assistant", content=output))]
            )
        else:
            key_names = {
                "openai": ("OPENAI_API_KEY",),
                "google": ("GOOGLE_API_KEY", "GEMINI_API_KEY"),
                "kisski": ("KISSKI_API_KEY", "OPENAI_API_KEY_KISSKI"),
                "anthropic": ("ANTHROPIC_API_KEY",),
            }
            key = next(
                (
                    os.environ[name]
                    for name in key_names[provider]
                    if os.environ.get(name)
                ),
                None,
            )
            if not key:
                raise ValueError("provider_credentials_missing")
            credentials = Credentials(
                api_key=key,
                base_url=(
                    os.environ.get("KISSKI_BASE_URL")
                    or os.environ.get("OPENAI_BASE_URL_KISSKI")
                )
                if provider == "kisski"
                else None,
            )
            adapter = factories[provider]()
        async with CompletionService(
            adapter, limiter=self.limiter, policy=RetryPolicy()
        ) as service:
            result = await run_annotation(
                prepared, service=service, credentials=credentials
            )
        return result.model_dump(mode="json"), result.report.valid
