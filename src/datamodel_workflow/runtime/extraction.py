"""Server-owned preparation of a pinned, one-record extraction draft pilot."""

from __future__ import annotations

import asyncio
from dataclasses import replace

from fastapi import HTTPException

from ..application_settings import ApplicationSettings
from ..bounded_execution import run_bounded
from ..datamodel_snapshots.resolver import SnapshotResolver
from ..extraction.candidate import ExtractionCandidate, prepare_candidate
from ..extraction.draft_bundle import candidate_from_modelling
from ..extraction.prepared import PreparedExtractionRun, prepare_extraction
from ..generation.context import CompletionSelection
from ..generation.prompts import prepare_prompt, selected_prompt_source
from ..rdf import combined_rdf_input
from ..threads.models import ModellingDraftRef, ThreadScope
from ..threads.modelling_drafts import load_saved_modelling_draft
from ..threads.prepared import CheckFrozenSources
from ..threads.service import ThreadService
from .inputs import load_thread_document, source_document
from .snapshots import get_snapshot_source, load_snapshot_artifacts


def extraction_reasons(settings: ApplicationSettings) -> list[str]:
    """Cheap readiness hints; the candidate command still resolves exact bytes."""
    reasons: list[str] = []
    catalog = settings.snapshot_catalog
    config = settings.workflow.extraction
    if catalog is None:
        reasons.append("core_snapshot_unconfigured")
    if config is None:
        reasons.append("extraction_unconfigured")
    elif config.prompt_source.ref_type != "commit":
        reasons.append("extraction_prompt_unpinned")
    if catalog is not None and not {"shapes", "cqs"} <= {
        artifact.role for module in catalog.modules for artifact in module.artifacts
    }:
        reasons.append("extraction_contract_unconfigured")
    return reasons


def saved_extraction_reasons(settings: ApplicationSettings) -> list[str]:
    """A saved draft supplies model, SHACL and CQs; only the prompt is configured."""
    config = settings.workflow.extraction
    if config is None:
        return ["extraction_unconfigured"]
    if config.prompt_source.ref_type != "commit":
        return ["extraction_prompt_unpinned"]
    return []


async def prepare_extraction_candidate(
    settings: ApplicationSettings, scope: ThreadScope,
) -> ExtractionCandidate:
    """Resolve only configured Core and prompt bytes to one draft candidate hash."""
    if scope.project_id != settings.project.project_id:
        raise HTTPException(403, "Project access denied")
    config = settings.workflow.extraction
    catalog = settings.snapshot_catalog
    if config is None or catalog is None:
        raise HTTPException(409, "Configure the Core snapshot and extraction prompt before a draft pilot.")
    if config.prompt_source.ref_type != "commit":
        raise HTTPException(409, "Configure the extraction prompt at an exact Git commit.")

    resolver = SnapshotResolver(get_snapshot_source())
    resolution = await asyncio.to_thread(
        resolver.resolve,
        root_module_ids=catalog.root_module_ids,
        modules=catalog.modules,
        import_map=catalog.import_map,
        linked_data_policy=catalog.linked_data,
    )
    policy = config.policy
    artifacts = await asyncio.to_thread(
        load_snapshot_artifacts, resolver, resolution.build, policy=policy,
    )
    if not artifacts.shapes or not artifacts.base.cqs:
        raise HTTPException(409, "The Core snapshot needs pinned SHACL shapes and competency questions for extraction.")
    shapes = await asyncio.to_thread(
        run_bounded, combined_rdf_input,
        ("@extraction/combined-shapes.nt", artifacts.shapes),
        kwargs={"max_triples": policy.max_triples, "format": "nt"},
        seconds=policy.max_seconds, label="extraction SHACL union",
    )
    contract = replace(
        artifacts.base, shapes=shapes, candidate_shape_modules=artifacts.shapes,
    )
    prompt_source = selected_prompt_source(config.prompt_source)
    prompt_file = await asyncio.to_thread(
        resolver.source.read_pinned_file,
        prompt_source.repository, prompt_source.commit_sha, prompt_source.path,
    )
    return await asyncio.to_thread(prepare_candidate,
        prompt_source=prompt_source,
        prompt_text=prompt_file.content.decode("utf-8"), contract=contract,
    )


async def prepare_saved_modelling_candidate(
    settings: ApplicationSettings, service: ThreadService, scope: ThreadScope,
    draft: ModellingDraftRef, branch: str,
    *, check_frozen_sources: CheckFrozenSources | None = None,
) -> ExtractionCandidate:
    """Load an exact owner draft and freeze its proposed sources for extraction."""
    if scope.project_id != settings.project.project_id:
        raise HTTPException(403, "Project access denied")
    config = settings.workflow.extraction
    if config is None or config.prompt_source.ref_type != "commit":
        raise HTTPException(409, "Configure a pinned extraction prompt before a draft pilot.")
    loaded = await load_saved_modelling_draft(
        service.repository, scope, draft, branch,
        check_frozen_sources=check_frozen_sources,
    )
    prepared, output = loaded.prepared, loaded.output
    source = selected_prompt_source(config.prompt_source)
    prompt_file = await asyncio.to_thread(
        get_snapshot_source().read_pinned_file,
        source.repository, source.commit_sha, source.path,
    )
    prompt_text = prompt_file.content.decode("utf-8")
    frozen_prompt = await asyncio.to_thread(prepare_prompt, prompt_text, source)
    return await asyncio.to_thread(
        run_bounded, candidate_from_modelling, (prepared, output),
        kwargs={"prompt_source": source, "prompt_text": prompt_text,
                "policy": config.policy, "model_draft": draft, "frozen_prompt": frozen_prompt},
        seconds=config.policy.max_seconds, label="saved draft extraction candidate",
    )


async def prepare_extraction_request(
    settings: ApplicationSettings, scope: ThreadScope,
    candidate: ExtractionCandidate, document_id: str, intent: str,
    selection: CompletionSelection,
) -> PreparedExtractionRun:
    """Bind an authorized current source revision to the exact server candidate."""
    config = settings.workflow.extraction
    if config is None:
        raise HTTPException(409, "Configure extraction before a draft pilot.")
    document, texts = await load_thread_document(document_id, scope, settings)
    return prepare_extraction(
        candidate, source=source_document(document, texts), intent=intent,
        selection=selection, limits=config,
    )
