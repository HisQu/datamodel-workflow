"""Explicit runtime assembly for annotation and modelling workers."""

from __future__ import annotations

import asyncio
import os
from collections.abc import Callable, Sequence
from dataclasses import replace
from typing import Any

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
from .generation.examples import (
    Example,
    ExampleSelection,
    load_document_index,
    select_examples,
)
from .generation.modelling import PreparedModellingRun, run_modelling
from .generation.modelling_output import encode_modelling_result
from .generation.prompts import personal_prompt_path, read_pinned_prompt
from .knowledge.loading import full_context_from_snapshot
from .modelling_runtime import rebuild_modelling_tool_context
from .projects.context import DatamodelSnapshotRef
from .projects.corpus_sources import (
    CorpusSource,
    accepted_current_texts,
    installed_corpus_source,
    load_current_documents,
)
from .routes.threads import StartAnnotation
from .snapshot_runtime import get_snapshot_source
from .text_references import DocumentRef, require_document_text
from .threads.acceptance import AcceptanceService
from .threads.models import AcceptedScope, ThreadScope
from .threads.prepared import prepared_run
from .threads.repository import MongoDocument, ThreadRepository
from .threads.service import ThreadService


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


def _runtime_corpus_source(
    settings: ApplicationSettings, database: Any,
) -> CorpusSource:
    try:
        return installed_corpus_source(settings.project, database)
    except ValueError as error:
        raise HTTPException(409, str(error)) from error


async def load_thread_document(
    document_id: str, scope: ThreadScope, settings: ApplicationSettings
) -> tuple[DocumentRef, tuple[str, ...]]:
    """Resolve one current source through the installed corpus boundary."""
    return (await load_thread_documents((document_id,), scope, settings))[0]


async def load_thread_documents(
    document_ids: Sequence[str], scope: ThreadScope, settings: ApplicationSettings,
) -> tuple[tuple[DocumentRef, tuple[str, ...]], ...]:
    """Resolve selected sources in one bounded query, preserving selection order."""
    if not 1 <= len(document_ids) <= 20 or len(set(document_ids)) != len(document_ids):
        raise ValueError("select one to twenty distinct source documents")
    if scope.project_id != settings.project.project_id:
        raise HTTPException(403, "Project access denied")
    if not settings.project.corpus_policy.allows_read(scope.owner_id):
        raise HTTPException(403, "Corpus read access denied")
    from MongoDBAPI.database_connector import get_db

    database = await get_db(os.environ.get("MONGO_DB", "UserData"))
    source = _runtime_corpus_source(settings, database)
    loaded = await load_current_documents(
        source, document_ids, project_id=scope.project_id,
        corpus_id=settings.project.corpus_id,
        max_characters=settings.workflow.max_source_characters,
    )
    if len(loaded) != len(document_ids):
        raise LookupError("source document not found")
    return tuple(loaded[identifier] for identifier in document_ids)


async def load_thread_references(
    document_ids: list[str], scope: ThreadScope, settings: ApplicationSettings
) -> tuple[DocumentRef, ...]:
    """Resolve bounded linked documents through the same source path as generation."""
    if scope.project_id != settings.project.project_id:
        raise HTTPException(403, "Project access denied")
    if not document_ids:
        return ()
    found = await load_thread_documents(document_ids, scope, settings)
    return tuple(document for document, _ in found)


async def load_workflow_examples(
    *,
    queries: tuple[tuple[DocumentRef, str], ...],
    branch: str,
    task: str,
    snapshot_sha256: str,
    scope: ThreadScope,
    settings: ApplicationSettings,
) -> ExampleSelection:
    """Select a bounded accepted set for one or more exact source revisions."""
    if not 1 <= len(queries) <= 20:
        raise ValueError("select one to twenty example queries")
    if scope.project_id != settings.project.project_id:
        raise HTTPException(403, "Project access denied")
    for document, text in queries:
        if (document.project_id != scope.project_id
                or document.corpus_id != settings.project.corpus_id):
            raise HTTPException(403, "Example query is outside the project corpus")
        require_document_text(document, text)
    if not settings.project.corpus_policy.allows_read(scope.owner_id):
        raise HTTPException(403, "Corpus read access denied")
    index_path, index_revision = settings.workflow.index_path, settings.workflow.index_revision
    if (index_path is None) != (index_revision is None):
        raise HTTPException(409, "Configure both example index path and revision.")
    ranker = None
    configured_index_missing = False
    if index_path is not None and index_revision is not None:
        try:
            ranker = await asyncio.to_thread(load_document_index, index_path, index_revision)
        except FileNotFoundError:
            configured_index_missing = True
    from MongoDBAPI.database_connector import get_db

    database = await get_db(os.environ.get("MONGO_DB", "UserData"))
    accepted = AcceptanceService(database)

    class CachedAccepted:
        eligible: list[DocumentRef] | None = None

        async def eligible_document_refs(
            self, *, project_id: str, branch: str, task: str,
            snapshot_sha256: str, corpus_id: str, limit: int,
        ) -> list[DocumentRef]:
            if self.eligible is None:
                self.eligible = await accepted.eligible_document_refs(
                    project_id=project_id, branch=branch, task=task,
                    snapshot_sha256=snapshot_sha256, corpus_id=corpus_id, limit=limit,
                )
            return self.eligible

        async def accepted_many(
            self, scopes: Sequence[AcceptedScope],
        ) -> list[dict[str, Any] | None]:
            return await accepted.accepted_many(scopes)

    source = _runtime_corpus_source(settings, database)
    current: dict[DocumentRef, str] = {}
    checked: set[DocumentRef] = set()

    async def current_sources(references: Sequence[DocumentRef]) -> dict[DocumentRef, str]:
        missing = [reference for reference in references if reference not in checked]
        if missing:
            current.update(await accepted_current_texts(
                source, missing,
                project_id=scope.project_id, corpus_id=settings.project.corpus_id,
            ))
            checked.update(missing)
        return {reference: current[reference] for reference in references if reference in current}

    cached = CachedAccepted()
    selections = []
    for document, text in queries:
        selected = await select_examples(
            accepted=cached, ranker=ranker, current_loader=current_sources,
            query=document, query_text=text, branch=branch, task=task,
            snapshot_sha256=snapshot_sha256,
            max_examples=settings.workflow.max_examples,
            candidate_limit=settings.workflow.example_candidate_limit,
        )
        if configured_index_missing and selected.reason == "missing_index":
            selected = replace(selected, reason="configured_index_missing")
        selections.append(selected)
    selected_sources = {document for document, _ in queries}
    best: dict[DocumentRef, Example] = {}
    for selection in selections:
        for example in selection.examples:
            if example.document not in selected_sources and (
                example.document not in best or example.score > best[example.document].score
            ):
                best[example.document] = example
    chosen = tuple(sorted(
        best.values(), key=lambda item: (-item.score, item.document.document_id,
                                         item.document.revision),
    )[:settings.workflow.max_examples])
    reasons = tuple(dict.fromkeys(item.reason for item in selections if item.reason))
    warnings = tuple(warning for item in selections for warning in item.warnings)
    return ExampleSelection(chosen, None if chosen else "; ".join(reasons) or "no_accepted_examples", warnings)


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
    modelling_reasons: list[str] = []
    if settings.snapshot_catalog is None:
        modelling_reasons.append("core_snapshot_unconfigured")
    if settings.workflow.knowledge is None:
        modelling_reasons.append("knowledge_ownership_unconfigured")
    modelling = settings.workflow.modelling
    if modelling is None:
        modelling_reasons.append("modelling_unconfigured")
    else:
        if modelling.prompt_source.ref_type != "commit":
            modelling_reasons.append("modelling_prompt_unpinned")
        catalog = settings.snapshot_catalog
        knowledge = settings.workflow.knowledge
        target = next(
            (item for item in catalog.modules if item.module_id == modelling.target_module_id),
            None,
        ) if catalog is not None else None
        owner = next(
            (item for item in knowledge.modules if item.module_id == modelling.target_module_id),
            None,
        ) if knowledge is not None else None
        if (target is None or owner is None
                or (target.ontology_iri, target.tbox.repository, target.tbox.path) != (
                    owner.ontology_iri, owner.repository, owner.path
                )):
            modelling_reasons.append("modelling_target_unconfigured")
    modelling_ready = not modelling_reasons
    return {
        "can_save_intent": True,
        "annotation_ready": ready,
        "datamodel_generation_ready": modelling_ready,
        "datamodel_reasons": modelling_reasons,
        "publication_ready": settings.workflow.publication_repository is not None,
        "publication_reason": (
            None if settings.workflow.publication_repository is not None
            else "publication_repository_unconfigured"
        ),
        "reasons": reasons,
        "stages": {"intent": True, "annotation": ready, "datamodel": modelling_ready},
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
    examples = await load_workflow_examples(
        queries=((document, text),),
        branch=body.branch,
        task="annotation",
        snapshot_sha256=build.closure_sha256,
        scope=scope,
        settings=settings,
    )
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


class WorkflowExecutor:
    """One limiter shared by all worker tasks. GTA owns provider SDKs and transport retries."""

    def __init__(self, concurrency: int) -> None:
        self.limiter = CompletionLimiter(concurrency)

    async def __call__(self, payload: MongoDocument) -> tuple[MongoDocument, bool]:
        prepared = prepared_run(payload)
        selection = (
            prepared.inputs.selection
            if isinstance(prepared, PreparedModellingRun) else prepared.selection
        )
        provider = selection.provider
        factories: dict[str, Callable[[], CompletionAdapter]] = {
            "openai": OpenAIAdapter,
            "google": GeminiAdapter,
            "kisski": KISSKIAdapter,
            "anthropic": AnthropicAdapter,
        }
        credentials = None
        adapter: CompletionAdapter
        if provider == "test":
            if isinstance(prepared, PreparedModellingRun):
                # Deterministic invalid proposal exercises durable review, not history.
                output = "{}"
                responses = prepared.inputs.feedback_limit + 1
            else:
                # Synthetic no-entity annotation exercises persistence only.
                output = "Header:\nEntities:\nSubentries:\n" + "\n".join(
                    f"Subentry {number}:\nEntities:"
                    for number in range(1, len(prepared.subentries) + 1)
                )
                responses = 1
            adapter = MockAdapter(
                [CompletionResponse(message=Message(role="assistant", content=output))
                 for _ in range(responses)]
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
            if isinstance(prepared, PreparedModellingRun):
                result = await run_modelling(
                    prepared, service=service, credentials=credentials,
                    tool_context=rebuild_modelling_tool_context(prepared),
                )
                durable = encode_modelling_result(prepared, result)
                return durable.model_dump(mode="json"), durable.report.valid
            annotation = await run_annotation(prepared, service=service, credentials=credentials)
            return annotation.model_dump(mode="json"), annotation.report.valid


# Keep the existing import name for annotation-only deployments and tests.
AnnotationExecutor = WorkflowExecutor
