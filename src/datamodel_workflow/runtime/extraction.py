"""Server-owned preparation of a pinned, one-record extraction draft pilot."""

from __future__ import annotations

from .prompt_repository import read_pinned_prompt

from ..generation.connection_policy import require_selection_route

import asyncio
from dataclasses import replace

from fastapi import HTTPException

from ..application_settings import ApplicationSettings
from .bounded_execution import run_bounded
from ..datamodel_snapshots.resolver import SnapshotResolver
from ..extraction.candidate import (
    ExtractionCandidate,
    ExtractionContract,
    MappingCandidate,
    prepare_candidate,
    prepare_mapping_candidate,
)
from ..extraction.config import ExtractionConfig, ExtractionLimits
from ..extraction.draft_bundle import candidate_from_modelling
from ..extraction.prepared import PreparedExtractionRun, prepare_extraction
from ..extraction.release import release_reference
from ..corpus.mapping import MappingRecipe
from ..extraction.release import require_current_provenance_mapping
from datamodel_workflow.core.errors import InvalidRequest
from ..generation.context import CompletionSelection
from ..generation.limits import OutputChoice, resolve_output_choice
from ..generation.prompts import prepare_prompt, selected_prompt_source
from ..rdf import combined_rdf_input
from datamodel_workflow.threads.models import ModellingDraftRef
from datamodel_workflow.core.scopes import ThreadScope
from ..threads.modelling_drafts import load_saved_modelling_draft
from ..threads.prepared import CheckFrozenSources
from ..threads.service import ThreadService
from ..threads.extraction_releases import ExtractionReleases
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
    elif config.mapping_recipe_source is None and (
        config.prompt_source is None or config.prompt_source.ref_type != "commit"
    ):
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
    if config.prompt_source is None or config.prompt_source.ref_type != "commit":
        return ["extraction_prompt_unpinned"]
    return []


async def prepare_extraction_candidate(
    settings: ApplicationSettings,
    scope: ThreadScope,
) -> ExtractionContract:
    """Resolve only configured Core and prompt bytes to one draft candidate hash."""
    if scope.project_id != settings.project.project_id:
        raise HTTPException(403, "Project access denied")
    config = settings.workflow.extraction
    catalog = settings.snapshot_catalog
    if config is None or catalog is None:
        raise HTTPException(
            409,
            "Configure the Core snapshot and extraction prompt before a draft pilot.",
        )
    configured_source = config.mapping_recipe_source or config.prompt_source
    if configured_source is None or configured_source.ref_type != "commit":
        raise HTTPException(
            409, "Configure the extraction prompt at an exact Git commit."
        )

    resolver = SnapshotResolver(get_snapshot_source(), bounded_executor=run_bounded)
    resolution = await asyncio.to_thread(
        resolver.resolve,
        root_module_ids=catalog.root_module_ids,
        modules=catalog.modules,
        import_map=catalog.import_map,
        linked_data_policy=catalog.linked_data,
    )
    policy = config.policy
    artifacts = await asyncio.to_thread(
        load_snapshot_artifacts,
        resolver,
        resolution.build,
        policy=policy,
    )
    if not artifacts.shapes or not artifacts.base.cqs:
        raise HTTPException(
            409,
            "The Core snapshot needs pinned SHACL shapes and competency questions for extraction.",
        )
    shapes = await asyncio.to_thread(
        run_bounded,
        combined_rdf_input,
        ("@extraction/combined-shapes.nt", artifacts.shapes),
        kwargs={"max_triples": policy.max_triples, "format": "nt"},
        seconds=policy.max_seconds,
        label="extraction SHACL union",
    )
    contract = replace(
        artifacts.base,
        shapes=shapes,
        candidate_shape_modules=artifacts.shapes,
    )
    if config.mapping_recipe_source is not None:
        recipe_source = await asyncio.to_thread(
            resolver.source.read_pinned_file,
            config.mapping_recipe_source.repository,
            config.mapping_recipe_source.ref_name,
            config.mapping_recipe_source.path,
        )
        recipe = MappingRecipe.model_validate_json(recipe_source.content)
        return await asyncio.to_thread(
            prepare_mapping_candidate,
            contract,
            recipe.sha256,
            recipe_source=recipe_source,
        )
    assert config.prompt_source is not None
    prompt_source = selected_prompt_source(config.prompt_source)
    prompt_file = await asyncio.to_thread(
        resolver.source.read_pinned_file,
        prompt_source.repository,
        prompt_source.commit_sha,
        prompt_source.path,
    )
    return await asyncio.to_thread(
        prepare_candidate,
        reader=read_pinned_prompt,
        prompt_source=prompt_source,
        prompt_text=prompt_file.content.decode("utf-8"),
        contract=contract,
    )


async def prepare_saved_modelling_candidate(
    settings: ApplicationSettings,
    service: ThreadService,
    scope: ThreadScope,
    draft: ModellingDraftRef,
    branch: str,
    *,
    check_frozen_sources: CheckFrozenSources | None = None,
) -> ExtractionCandidate:
    """Load an exact owner draft and freeze its proposed sources for extraction."""
    if scope.project_id != settings.project.project_id:
        raise HTTPException(403, "Project access denied")
    config = settings.workflow.extraction
    if (
        config is None
        or config.prompt_source is None
        or config.prompt_source.ref_type != "commit"
    ):
        raise HTTPException(
            409, "Configure a pinned extraction prompt before a draft pilot."
        )
    loaded = await load_saved_modelling_draft(
        service.repository,
        scope,
        draft,
        branch,
        check_frozen_sources=check_frozen_sources,
    )
    prepared, output = loaded.prepared, loaded.output
    source = selected_prompt_source(config.prompt_source)
    prompt_file = await asyncio.to_thread(
        get_snapshot_source().read_pinned_file,
        source.repository,
        source.commit_sha,
        source.path,
    )
    prompt_text = prompt_file.content.decode("utf-8")
    frozen_prompt = await asyncio.to_thread(
        prepare_prompt, prompt_text, source, reader=read_pinned_prompt
    )
    return await asyncio.to_thread(
        run_bounded,
        candidate_from_modelling,
        (prepared, output),
        kwargs={
            "prompt_source": source,
            "prompt_text": prompt_text,
            "policy": config.policy,
            "model_draft": draft,
            "frozen_prompt": frozen_prompt,
        },
        seconds=config.policy.max_seconds,
        label="saved draft extraction candidate",
    )


def _output_limits(
    config: ExtractionConfig, choice: OutputChoice | None, candidate: ExtractionContract
) -> ExtractionLimits:
    if choice is None and isinstance(candidate, MappingCandidate):
        return ExtractionLimits.model_validate(
            config.model_dump(include=set(ExtractionLimits.model_fields))
        )
    output = resolve_output_choice(
        choice,
        max_output_tokens=config.max_output_tokens,
        estimated_output_tokens=config.estimated_output_tokens,
    )
    return ExtractionLimits.model_validate(
        {
            **config.model_dump(
                include=set(ExtractionLimits.model_fields),
                exclude={"estimated_output_tokens"},
            ),
            **output.model_dump(),
        }
    )


async def prepare_extraction_request(
    settings: ApplicationSettings,
    scope: ThreadScope,
    candidate: ExtractionContract,
    document_id: str,
    intent: str,
    selection: CompletionSelection | None,
    *,
    mapping_recipe: MappingRecipe | None = None,
    output_choice: OutputChoice | None = None,
) -> PreparedExtractionRun:
    """Bind an authorized current source revision to the exact server candidate."""
    if selection is not None:
        require_selection_route(selection, settings.project.connection_policy)
    config = settings.workflow.extraction
    if config is None:
        raise HTTPException(409, "Configure extraction before a draft pilot.")
    limits = _output_limits(config, output_choice, candidate)
    document, texts = await load_thread_document(document_id, scope, settings)
    return prepare_extraction(
        candidate,
        source=source_document(document, texts),
        intent=intent,
        selection=selection,
        mapping_recipe=mapping_recipe,
        limits=limits,
    )


async def prepare_released_extraction_request(
    settings: ApplicationSettings,
    scope: ThreadScope,
    release_sha256: str,
    document_id: str,
    intent: str,
    selection: CompletionSelection | None,
    *,
    branch: str,
    output_choice: OutputChoice | None = None,
) -> PreparedExtractionRun:
    """Use approved frozen bytes in the same extraction queue and source-access boundary."""
    require_selection_route(selection, settings.project.connection_policy)
    from .generation import thread_service

    config = settings.workflow.extraction
    if config is None:
        raise InvalidRequest(
            "Configure extraction before executing a released model",
            code="extraction.release.not_configured",
        )
    service = await thread_service(settings)
    release = await ExtractionReleases(service.repository.threads.database).get(
        scope,
        release_sha256,
        branch=branch,
    )
    limits = _output_limits(config, output_choice, release.candidate)
    require_current_provenance_mapping(release)
    document, texts = await load_thread_document(document_id, scope, settings)
    recipe = (
        MappingRecipe.model_validate_json(release.recipe_source.content)
        if release.recipe_source is not None
        else None
    )
    return prepare_extraction(
        release.candidate,
        source=source_document(document, texts),
        intent=intent,
        selection=selection,
        mapping_recipe=recipe,
        release=release_reference(release),
        limits=limits,
    )
