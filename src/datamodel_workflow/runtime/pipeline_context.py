"""Runtime adapters that resolve exact data for declared pipeline contexts."""

from __future__ import annotations

import asyncio
import json
from gta.completion import Message, estimate_tokens
from collections.abc import Mapping

from pydantic import JsonValue

from datamodel_workflow.application_settings import ApplicationSettings
from datamodel_workflow.core.context import DatamodelSnapshotRef
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.core.source import SourceDocument
from datamodel_workflow.core.text_references import segment_text
from datamodel_workflow.corpus.mapping import MappingRecipe
from datamodel_workflow.datamodel_snapshots.models import (
    ManifestModule,
    SnapshotManifest,
)
from datamodel_workflow.runtime.snapshots import snapshot_resolver
from datamodel_workflow.datamodel_snapshots.resolver import SnapshotResolver
from datamodel_workflow.extraction.release import ExtractionRelease, verify_release
from datamodel_workflow.ontology_design.checking import (
    DraftEditScope,
    EvidenceRequirements,
)
from datamodel_workflow.generation.context import WorkflowContextChoice
from datamodel_workflow.knowledge.loading import knowledge_from_frozen_inputs
from datamodel_workflow.pipeline.context import ContextProvider, ContextRequest
from datamodel_workflow.steps.kinds.context import (
    GuidelinesContext,
    InstructionContext,
    OntologyContext,
    SourcesContext,
)
from datamodel_workflow.steps.models import StepResult
from datamodel_workflow.validation.models import (
    RdfInput,
    ValidationInput,
    ValidationPolicy,
)
from datamodel_workflow.validation.identity import report_identity
from .snapshots import get_snapshot_source, load_snapshot_artifacts


Base = tuple[ValidationInput, SnapshotManifest, tuple[RdfInput, ...], str]


def _released_base(
    scope: ThreadScope, bound_inputs: Mapping[str, StepResult]
) -> Base | None:
    """A bound release fixes the frozen model; the result type, not the name, decides."""
    releases = [
        ExtractionRelease.model_validate_json(json.dumps(result.payload))
        for result in bound_inputs.values()
        if result.reference.kind == "release"
    ]
    if not releases:
        return None
    if len({release.release_sha256 for release in releases}) != 1:
        raise InvalidRequest(
            "Inputs name different extraction releases",
            code="pipeline.release_conflict",
        )
    release = releases[0]
    verify_release(release)
    if release.project_id != scope.project_id or release.owner_id != scope.owner_id:
        raise InvalidRequest(
            "Release is outside the run scope", code="pipeline.release_scope"
        )
    base = release.candidate.contract
    if base.manifest_json is None:
        raise InvalidRequest(
            "Release has no frozen snapshot manifest",
            code="pipeline.snapshot_manifest",
        )
    manifest = SnapshotManifest.model_validate_json(base.manifest_json)
    return base, manifest, base.candidate_shape_modules, ""


async def _catalog_base(
    settings: ApplicationSettings, resolver: SnapshotResolver
) -> Base:
    catalog = settings.snapshot_catalog
    if catalog is None:
        raise InvalidRequest(
            "Configure a pinned snapshot", code="pipeline.snapshot_configuration"
        )
    resolution = await asyncio.to_thread(
        resolver.resolve,
        root_module_ids=catalog.root_module_ids,
        modules=catalog.modules,
        import_map=catalog.import_map,
        linked_data_policy=catalog.linked_data,
    )
    artifacts = await asyncio.to_thread(
        load_snapshot_artifacts,
        resolver,
        resolution.build,
        policy=ValidationPolicy(require_reviewed=False),
    )
    return (
        artifacts.base,
        resolution.build.manifest,
        artifacts.shapes,
        artifacts.guidelines,
    )


def _edit_scope(
    settings: ApplicationSettings,
    manifest: SnapshotManifest,
    context_choice: WorkflowContextChoice | None,
) -> tuple[ManifestModule, DraftEditScope]:
    """The writable target and owned namespaces come from installed ownership."""
    modelling = settings.workflow.modelling
    target_id = (
        modelling.target_module_id
        if modelling is not None
        else manifest.root_module_ids[0]
    )
    target = next(
        (module for module in manifest.modules if module.module_id == target_id), None
    )
    if target is None:
        raise InvalidRequest(
            "Writable target is absent from the snapshot", code="pipeline.target_module"
        )
    knowledge_config = settings.workflow.knowledge
    owner = (
        next(
            (item for item in knowledge_config.modules if item.module_id == target_id),
            None,
        )
        if knowledge_config
        else None
    )
    if owner is not None and (owner.ontology_iri, owner.repository, owner.path) != (
        target.ontology_iri,
        target.tbox.repository,
        target.tbox.path,
    ):
        raise InvalidRequest(
            "Writable ownership differs from the snapshot",
            code="pipeline.target_ownership",
        )
    return target, DraftEditScope(
        target_module_path=target.tbox.path,
        owned_namespaces=owner.owned_namespaces if owner else (),
        target_shapes_path=modelling.target_shapes_path if modelling else None,
        target_cqs_path=modelling.target_cqs_path if modelling else None,
        schema_term_mode=context_choice.schema_term_mode
        if context_choice
        else (None if owner else "existing_only"),
    )


async def build_context(
    settings: ApplicationSettings,
    scope: ThreadScope,
    documents: tuple[SourceDocument, ...],
    *,
    intent: str = "",
    context_choice: WorkflowContextChoice | None = None,
    bound_inputs: Mapping[str, StepResult] | None = None,
    branch: str = "main",
) -> tuple[DatamodelSnapshotRef, Mapping[str, ContextProvider]]:
    """Resolve one snapshot, then provide only explicitly requested context slices."""
    if scope.project_id != settings.project.project_id:
        raise InvalidRequest(
            "Sources are outside the configured project", code="pipeline.source_scope"
        )
    resolver = snapshot_resolver(get_snapshot_source())
    released = _released_base(scope, bound_inputs or {})
    if released is not None:
        base, manifest, shape_modules, guidelines = released
    else:
        base, manifest, shape_modules, guidelines = await _catalog_base(
            settings, resolver
        )
    report_identity(base)
    modelling = settings.workflow.modelling
    knowledge_config = settings.workflow.knowledge
    target, edit = _edit_scope(settings, manifest, context_choice)
    target_id = target.module_id
    text = "\n\n".join(module.content.decode("utf-8") for module in base.modules)
    if knowledge_config is not None:
        loaded = await asyncio.to_thread(
            knowledge_from_frozen_inputs,
            manifest,
            base.modules,
            knowledge_config,
            token_budget=settings.workflow.context_token_budget,
            token_counter=lambda text: (
                estimate_tokens((Message(role="user", content=text),)).tokens
            ),
            mode=context_choice.knowledge_mode if context_choice else "full",
            query_text=intent
            + "\n"
            + "\n".join(document.text for document in documents),
        )
        text = loaded.context.text
    ontology = OntologyContext(
        base=base,
        edit=edit,
        target_module_id=target_id,
        shape_modules=shape_modules,
        text=text,
        knowledge_config=knowledge_config,
        corpus_search_policy=modelling.corpus_search if modelling else None,
        tool_context_budget=settings.workflow.context_token_budget,
    )
    interpretation = modelling.interpretation_allowed if modelling else False
    if context_choice is not None and context_choice.interpretation_allowed is not None:
        interpretation = context_choice.interpretation_allowed
    policy = EvidenceRequirements(interpretation_allowed=interpretation)

    async def sources(request: ContextRequest) -> JsonValue:
        from .inputs import load_reference_materials

        materials = await load_reference_materials(
            request.materials, request.documents, request.scope, settings
        )
        sections = (
            tuple(
                segment_text(segment, request.documents[0].text)
                for segment in request.documents[0].segments
            )
            if len(request.documents) == 1
            else ()
        )
        return SourcesContext(
            documents=request.documents,
            materials=materials,
            header_text=sections[0] if sections else "",
            subentry_texts=sections[1:],
        ).model_dump(mode="json")

    async def ontology_provider(request: ContextRequest) -> JsonValue:
        return ontology.model_dump(mode="json")

    async def guidelines_provider(request: ContextRequest) -> JsonValue:
        from datamodel_workflow.annotation.parsing import (
            parse_annotation_guidelines,
        )

        labels, categories = (
            parse_annotation_guidelines(guidelines) if guidelines else ((), ())
        )
        sources = (
            tuple(
                artifact.source
                for module in manifest.modules
                for artifact in module.artifacts
                if artifact.role == "guidelines"
            )
            if guidelines
            else ()
        )
        return GuidelinesContext(
            text=guidelines,
            allowed_labels=labels,
            category_names=categories,
            sources=sources,
        ).model_dump(mode="json")

    async def instruction_provider(request: ContextRequest) -> JsonValue:
        return InstructionContext(intent=intent).model_dump(mode="json")

    async def policy_provider(request: ContextRequest) -> JsonValue:
        return policy.model_dump(mode="json")

    async def materials_provider(request: ContextRequest) -> JsonValue:
        from .inputs import load_reference_materials

        material_documents = await load_reference_materials(
            request.materials, request.documents, request.scope, settings
        )
        return {
            "documents": [
                document.model_dump(mode="json") for document in material_documents
            ]
        }

    async def mapping_provider(request: ContextRequest) -> JsonValue:
        config = settings.workflow.extraction
        if (
            config is None
            or config.mapping_recipe_source is None
            or config.mapping_recipe_source.ref_type != "commit"
        ):
            raise InvalidRequest(
                "Configure a pinned mapping recipe",
                code="pipeline.mapping_configuration",
            )
        source = config.mapping_recipe_source
        pinned = await asyncio.to_thread(
            resolver.source.read_pinned_file,
            source.repository,
            source.ref_name,
            source.path,
        )
        return MappingRecipe.model_validate_json(pinned.content).model_dump(mode="json")

    async def examples_provider(request: ContextRequest) -> JsonValue:
        from .pipeline_examples import load_example_context

        return await load_example_context(
            settings, request, branch=branch, context_choice=context_choice
        )

    snapshot = DatamodelSnapshotRef(
        commit_sha=target.tbox.commit_sha, closure_sha256=base.closure_sha256
    )
    return snapshot, {
        "sources": sources,
        "ontology": ontology_provider,
        "guidelines": guidelines_provider,
        "instruction": instruction_provider,
        "policy": policy_provider,
        "materials": materials_provider,
        "mapping": mapping_provider,
        "examples": examples_provider,
    }
