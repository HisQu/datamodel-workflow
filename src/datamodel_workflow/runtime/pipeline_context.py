"""Runtime adapters that resolve exact data for declared pipeline contexts."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, replace
from gta.completion import Message, estimate_tokens
from collections.abc import Mapping

from pydantic import JsonValue

from datamodel_workflow.runtime.settings.application import ApplicationSettings
from datamodel_workflow.core.context import DatamodelSnapshotRef
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.core.source import SourceDocument
from datamodel_workflow.corpus.mapping import MappingRecipe
from datamodel_workflow.datamodel.snapshots.models import (
    ManifestModule,
    SnapshotManifest,
)
from datamodel_workflow.runtime.snapshots import snapshot_resolver
from datamodel_workflow.datamodel.snapshots.resolver import SnapshotResolver
from datamodel_workflow.extraction.release import (
    ExtractionAuthority,
    AUTHORITY_KINDS,
    decode_authority,
)
from datamodel_workflow.extraction.candidate import (
    ExtractionExecutionPolicy,
    require_mapping_recipe,
)
from datamodel_workflow.datamodel.design.checking import (
    DraftEditScope,
    EvidenceRequirements,
)
from datamodel_workflow.generation.context import WorkflowContextChoice
from datamodel_workflow.knowledge.loading import knowledge_from_frozen_inputs
from datamodel_workflow.knowledge.selection import (
    FrozenOntology,
    frozen_ontology,
)
from datamodel_workflow.generation.prompts import MAX_PROMPT_BYTES
from datamodel_workflow.pipeline.context import ContextProvider, ContextRequest
from datamodel_workflow.pipeline.context_reuse import (
    RecordedContext,
    ContextCeilings,
    require_context_ceilings,
)
from datamodel_workflow.annotation.guidelines import GuidelinesContext
from datamodel_workflow.pipeline.context_data import (
    guidelines_context,
    resolve_ontology_part,
)
from datamodel_workflow.steps.kinds.context import (
    InstructionContext,
    OntologyContext,
)
from datamodel_workflow.steps.models import StepResult
from datamodel_workflow.datamodel.validation.models import (
    RdfInput,
    ValidationInput,
    ValidationPolicy,
)
from datamodel_workflow.datamodel.validation.identity import report_identity
from .snapshots import get_snapshot_source, load_snapshot_artifacts
from .bounded_execution import run_bounded
from .pipeline_materials import FrozenMaterialContext


Base = tuple[ValidationInput, SnapshotManifest, tuple[RdfInput, ...], str]


@dataclass(frozen=True)
class _RecordedFactProvider:
    context: RecordedContext
    name: str

    async def __call__(self, request: ContextRequest) -> JsonValue:
        return self.context.value(self.name)


@dataclass
class _OntologyProvider:
    ontology: OntologyContext
    manifest: SnapshotManifest
    index: FrozenOntology | None = None
    recorded: bool = False

    async def __call__(self, request: ContextRequest) -> JsonValue:
        from .demo import freeze_demo_expectations

        ontology = (
            self.ontology
            if self.recorded
            else freeze_demo_expectations(self.ontology, request)
        )
        if not request.step.ontology_parts:
            return ontology.model_dump(mode="json")
        base = self.ontology.base
        if self.index is None:
            self.index = await asyncio.to_thread(
                run_bounded,
                frozen_ontology,
                (base.modules, base.policy.max_triples),
                seconds=base.policy.max_seconds,
                label="template ontology references",
                kwargs={
                    "bases": {
                        module.tbox.path: module.ontology_iri
                        for module in self.manifest.modules
                    }
                },
            )
        parts = {
            alias: resolve_ontology_part(
                rule, base, self.manifest, self.index, max_characters=MAX_PROMPT_BYTES
            )
            for alias, rule in request.step.ontology_parts.items()
        }
        return ontology.model_copy(update={"parts": parts}).model_dump(mode="json")


def selected_authority(
    scope: ThreadScope, bound_inputs: Mapping[str, StepResult]
) -> ExtractionAuthority | None:
    """A bound authority fixes the frozen model independently of its recipe alias."""
    authorities = [
        decode_authority(result.payload)
        for result in bound_inputs.values()
        if result.reference.kind in AUTHORITY_KINDS
    ]
    if not authorities:
        return None
    if any(value != authorities[0] for value in authorities[1:]):
        raise InvalidRequest(
            "Inputs name different extraction releases",
            code="pipeline.release_conflict",
        )
    release = authorities[0]
    if release.project_id != scope.project_id or release.owner_id != scope.owner_id:
        raise InvalidRequest(
            "Release is outside the run scope", code="pipeline.release_scope"
        )
    return release


def _authority_base(release: ExtractionAuthority) -> Base:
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


async def _frozen_ontology(
    settings: ApplicationSettings,
    base: ValidationInput,
    manifest: SnapshotManifest,
    shape_modules: tuple[RdfInput, ...],
    context_choice: WorkflowContextChoice | None,
    documents: tuple[SourceDocument, ...],
    intent: str,
    execution_policy: ExtractionExecutionPolicy | None,
) -> tuple[OntologyContext, ManifestModule]:
    """Resolve the selected ontology text under the frozen context policy."""
    modelling = settings.workflow.modelling
    knowledge_config = (
        execution_policy.knowledge_config
        if execution_policy
        else settings.workflow.knowledge
    )
    tool_budget = (
        execution_policy.tool_context_budget
        if execution_policy
        else settings.workflow.context_token_budget
    )
    knowledge_mode = (
        execution_policy.knowledge_mode
        if execution_policy
        else (context_choice.knowledge_mode if context_choice else "full")
    )
    if (
        execution_policy
        and context_choice
        and (
            context_choice.knowledge_mode != knowledge_mode
            or (
                context_choice.interpretation_allowed is not None
                and context_choice.interpretation_allowed
                != execution_policy.evidence.interpretation_allowed
            )
        )
    ):
        raise InvalidRequest(
            "Context choices differ from the reviewed release policy",
            code="pipeline.release_policy",
        )
    target, edit = _edit_scope(settings, manifest, context_choice)
    target_id = target.module_id
    text = "\n\n".join(module.content.decode("utf-8") for module in base.modules)
    if knowledge_config is not None:
        loaded = await asyncio.to_thread(
            knowledge_from_frozen_inputs,
            manifest,
            base.modules,
            knowledge_config,
            token_budget=tool_budget or settings.workflow.context_token_budget,
            token_counter=lambda text: (
                estimate_tokens((Message(role="user", content=text),)).tokens
            ),
            mode=knowledge_mode,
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
        knowledge_mode=knowledge_mode,
        corpus_search_policy=(
            execution_policy.corpus_search_policy
            if execution_policy
            else (modelling.corpus_search if modelling else None)
        ),
        tool_context_budget=tool_budget,
    )
    return ontology, target


async def _acquire_context_facts(
    settings: ApplicationSettings,
    documents: tuple[SourceDocument, ...],
    *,
    intent: str,
    context_choice: WorkflowContextChoice | None,
    release: ExtractionAuthority | None,
    validation_policy: ValidationPolicy | None,
    recorded: RecordedContext | None,
    resolver: SnapshotResolver | None,
) -> tuple[
    OntologyContext,
    SnapshotManifest,
    ManifestModule,
    GuidelinesContext | None,
    EvidenceRequirements | None,
    ExtractionExecutionPolicy | None,
]:
    """Acquire frozen checking facts from the one explicitly selected authority."""
    execution_policy = release.candidate.execution_policy if release else None
    if recorded is not None:
        if release is not None:
            raise InvalidRequest(
                "Choose either model authority or recorded context",
                code="pipeline.context_conflict",
            )
        ontology = recorded.ontology
        if ontology.base.manifest_json is None:
            raise InvalidRequest(
                "Recorded snapshot manifest is unavailable",
                code="pipeline.context_unavailable",
            )
        manifest = SnapshotManifest.model_validate_json(ontology.base.manifest_json)
        target, current_edit = _edit_scope(settings, manifest, recorded.choice)
        modelling = settings.workflow.modelling
        require_context_ceilings(
            recorded,
            ContextCeilings(
                settings.workflow.max_batch_documents,
                settings.workflow.max_source_characters,
                settings.workflow.context_token_budget,
                modelling.interpretation_allowed if modelling else False,
                current_edit,
                modelling.corpus_search if modelling else None,
                validation_policy or ValidationPolicy(),
            ),
        )
        guideline_context = None
        policy = None
        base = ontology.base
    elif release is not None:
        if execution_policy is None:
            raise InvalidRequest(
                "Release has no reviewed execution policy",
                code="pipeline.release_policy",
            )
        base, manifest, shape_modules, guidelines = _authority_base(release)
    else:
        assert resolver is not None
        base, manifest, shape_modules, guidelines = await _catalog_base(
            settings, resolver
        )
        if validation_policy is not None:
            base = replace(base, policy=validation_policy)
    report_identity(base)
    if recorded is None:
        ontology, target = await _frozen_ontology(
            settings,
            base,
            manifest,
            shape_modules,
            context_choice,
            documents,
            intent,
            execution_policy,
        )
        modelling = settings.workflow.modelling
        interpretation = modelling.interpretation_allowed if modelling else False
        if (
            context_choice is not None
            and context_choice.interpretation_allowed is not None
        ):
            interpretation = context_choice.interpretation_allowed
        policy = (
            execution_policy.evidence
            if execution_policy
            else EvidenceRequirements(interpretation_allowed=interpretation)
        )
        guideline_context = (
            execution_policy.guidelines
            if execution_policy
            else guidelines_context(
                manifest,
                guidelines,
                tuple(module.content.decode("utf-8") for module in base.modules),
            )
        )
    return ontology, manifest, target, guideline_context, policy, execution_policy


async def build_context(
    settings: ApplicationSettings,
    scope: ThreadScope,
    documents: tuple[SourceDocument, ...],
    *,
    intent: str = "",
    context_choice: WorkflowContextChoice | None = None,
    bound_inputs: Mapping[str, StepResult] | None = None,
    branch: str = "main",
    instruction: InstructionContext | None = None,
    release: ExtractionAuthority | None = None,
    validation_policy: ValidationPolicy | None = None,
    recorded: RecordedContext | None = None,
) -> tuple[DatamodelSnapshotRef, Mapping[str, ContextProvider]]:
    """Resolve one snapshot, then provide only explicitly requested context slices."""
    if scope.project_id != settings.project.project_id:
        raise InvalidRequest(
            "Sources are outside the configured project", code="pipeline.source_scope"
        )
    resolver = snapshot_resolver(get_snapshot_source()) if recorded is None else None
    release = release or selected_authority(scope, bound_inputs or {})
    (
        ontology,
        manifest,
        target,
        guideline_context,
        policy,
        execution_policy,
    ) = await _acquire_context_facts(
        settings,
        documents,
        intent=intent,
        context_choice=context_choice,
        release=release,
        validation_policy=validation_policy,
        recorded=recorded,
        resolver=resolver,
    )
    frozen_instruction = instruction or InstructionContext(intent=intent)

    materials = FrozenMaterialContext(
        settings,
        scope,
        documents,
        context_choice.materials if context_choice else None,
        frozen_sources=recorded.sources
        if recorded and "sources" in recorded.values
        else None,
    )

    async def sources_provider(request: ContextRequest) -> JsonValue:
        if recorded is not None:
            recorded.value("sources")
        return await materials.sources(request)

    async def materials_provider(request: ContextRequest) -> JsonValue:
        if recorded is not None:
            recorded.value("sources")
        return await materials.materials(request)

    async def guidelines_provider(request: ContextRequest) -> JsonValue:
        assert guideline_context is not None
        return guideline_context.model_dump(mode="json")

    async def instruction_provider(request: ContextRequest) -> JsonValue:
        return frozen_instruction.model_dump(mode="json")

    async def policy_provider(request: ContextRequest) -> JsonValue:
        assert policy is not None
        return policy.model_dump(mode="json")

    async def mapping_provider(request: ContextRequest) -> JsonValue:
        if execution_policy is not None:
            return require_mapping_recipe(execution_policy).model_dump(mode="json")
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
        assert resolver is not None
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
            settings,
            request,
            branch=branch,
            context_choice=context_choice,
            guidelines=guideline_context,
        )

    snapshot = (
        recorded.snapshot
        if recorded
        else DatamodelSnapshotRef(
            commit_sha=target.tbox.commit_sha,
            closure_sha256=ontology.base.closure_sha256,
        )
    )
    providers: dict[str, ContextProvider] = {
        "sources": sources_provider,
        "ontology": _OntologyProvider(
            ontology, manifest, recorded=recorded is not None
        ),
        "guidelines": guidelines_provider,
        "instruction": instruction_provider,
        "policy": policy_provider,
        "materials": materials_provider,
        "mapping": mapping_provider,
        "examples": examples_provider,
    }
    if recorded is not None:
        providers.update(
            {
                name: _RecordedFactProvider(recorded, name)
                for name in ("guidelines", "policy", "mapping", "examples")
            }
        )
    return snapshot, providers
