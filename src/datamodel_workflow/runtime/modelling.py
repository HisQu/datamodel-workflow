"""Server preparation for one authorized, pinned Mode A modelling attempt."""

from __future__ import annotations

from .prompt_repository import read_pinned_prompt
from datamodel_workflow.runtime.bounded_execution import run_bounded

from ..generation.connection_policy import require_selection_route

import asyncio
import json

from fastapi import HTTPException
from rdflib import Graph, URIRef

from ..application_settings import ApplicationSettings, load_database_settings
from datamodel_workflow.core.content_hash import json_sha256, utf8_sha256
from ..datamodel_snapshots.resolver import SnapshotResolver
from ..datamodel_snapshots.config import SnapshotCatalog
from ..datamodel_snapshots.models import ManifestModule, SnapshotManifest
from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    stored_data_errors,
)
from ..generation.context import SourceSection, WorkflowContextChoice
from ..generation.limits import RunLimits, resolve_output_choice
from ..generation.engine import parse_annotation_guidelines, validate_annotation_example
from ..generation.examples import (
    AcceptedExampleGroup,
    ExampleTask,
    ExampleValidator,
    validate_cq_example,
    validate_model_example,
)
from ..generation.modelling import (
    AnnotationSourceInput,
    ModellingInput,
    PreparedModellingRun,
    prepare_modelling,
)
from ..generation.checking import DraftEditScope, EvidenceRequirements
from ..generation.modelling_inputs import (
    ModellingScope,
    ModellingEvidence,
    ModellingReuse,
    ModellingContext,
    ModellingInstruction,
    ModellingTarget,
    ModellingExecution,
    SelectedSourceAnnotation,
    evidence_sources,
    prepared_prompt_set,
)
from datamodel_workflow.core.result_kinds import PREPARED_ANNOTATIONS
from datamodel_workflow.generation.prompts import (
    PromptSet,
    example_markers,
    prepare_prompt,
    selected_prompt_source,
)
from ..generation.request_tools import RequestToolContext
from ..generation.saved_artifacts import SelectedSavedArtifact
from ..generation.search import merge_evidence_sources
from ..knowledge.loading import knowledge_from_frozen_inputs
from ..knowledge.config import KnowledgeConfig, ModuleOwnership
from datamodel_workflow.core.context import DatamodelSnapshotRef
from datamodel_workflow.core.text_references import DocumentRef
from datamodel_workflow.core.source import SourceDocument
from .modelling_requests import ModellingRequest
from .snapshots import get_snapshot_source, load_snapshot_artifacts
from ..threads.acceptance import AcceptanceService
from ..threads.config import ModellingConfig
from datamodel_workflow.core.scopes import AcceptedScope, ThreadScope
from ..threads.prepared import prepared_payload
from ..threads.repository import ThreadRepository
from ..threads.saved_artifacts import (
    SavedArtifactContext,
    SavedArtifactSelector,
    resolve_saved_artifact,
)
from datamodel_workflow.validation.models import ValidationPolicy
from .inputs import (
    CurrentCorpusAccess,
    WorkflowExampleRequest,
    load_reference_materials,
    load_thread_documents,
    load_workflow_examples,
    source_document,
)


def _annotation_source(
    source_id: str,
    texts: tuple[str, ...],
    labels: tuple[str, ...],
    categories: tuple[str, ...],
) -> AnnotationSourceInput:
    sections: list[SourceSection] = []
    offset = 0
    for part in texts:
        sections.append(SourceSection(text=part, start=offset, end=offset + len(part)))
        offset += len(part) + 1
    return AnnotationSourceInput(
        source_id=source_id,
        header=sections[0],
        subentries=tuple(sections[1:]),
        allowed_labels=labels,
        category_names=categories,
    )


async def _selected_source_annotations(
    sources: tuple[SourceDocument, ...],
    *,
    branch: str,
    snapshot_sha256: str,
    scope: ThreadScope,
    settings: ApplicationSettings,
) -> tuple[SelectedSourceAnnotation, ...]:
    """Freeze only the public current accepted output of each selected source."""
    from MongoDBAPI.database_connector import get_db

    database = await get_db(load_database_settings().name)
    access = CurrentCorpusAccess(settings, database)
    await access.require_frozen_sources(
        scope.owner_id, tuple(item.document for item in sources)
    )
    scopes = tuple(
        AcceptedScope(
            project_id=scope.project_id,
            branch=branch,
            task="annotation",
            snapshot_sha256=snapshot_sha256,
            document=item.document,
        )
        for item in sources
    )
    records = await AcceptanceService(
        database, bounded_executor=run_bounded
    ).accepted_many(scopes)
    selected: list[SelectedSourceAnnotation] = []
    for source, record in zip(sources, records, strict=True):
        if record is None:
            raise InvalidRequest(
                f"no accepted annotation for selected source {source.document.document_id}",
                code="modelling.annotation.missing",
            )
        content = record.get("content")
        if not isinstance(content, dict) or set(content) != {
            "draft",
            "report",
            "section_spans",
        }:
            raise IntegrityViolation(
                "accepted source annotation has no reviewed public content"
            )
        provenance = record.get("provenance")
        snapshot = provenance.get("snapshot") if isinstance(provenance, dict) else None
        if (
            not isinstance(snapshot, dict)
            or snapshot.get("closure_sha256") != snapshot_sha256
        ):
            raise IntegrityViolation(
                "accepted source annotation differs from pinned snapshot"
            )
        with stored_data_errors():
            selected.append(
                SelectedSourceAnnotation.model_validate_json(
                    json.dumps(
                        {
                            "source_id": source.source_id,
                            "document": source.document.model_dump(mode="json"),
                            "snapshot_sha256": snapshot_sha256,
                            "accepted_revision": record["revision"],
                            "content_sha256": json_sha256(content),
                            **content,
                        }
                    )
                )
            )
    return tuple(selected)


def _example_counts(
    prompt_set: PromptSet,
    choice: WorkflowContextChoice | None,
    limit: int,
    *,
    annotation_examples_enabled: bool,
) -> tuple[dict[ExampleTask, int], bool]:
    """Reserve explicit task counts, then give automatic annotation selection the remainder."""
    markers = example_markers(prompt_set)
    if not markers and any(
        "similar_examples" in stage.tools for stage in prompt_set.stages
    ):
        markers = {"annotation": (None,)}
    chosen = choice.example_count if choice else None
    if chosen is not None and not markers and chosen > 0:
        raise InvalidRequest(
            "selected modelling recipe does not request accepted examples",
            code="modelling.examples.not_requested",
        )
    counts = {
        task: max((count for count in values if count is not None), default=0)
        for task, values in markers.items()
    }
    variable_annotation = "annotation" in markers and (None in markers["annotation"])
    if chosen is not None and markers and not variable_annotation:
        raise InvalidRequest(
            "recipe controls the accepted example count",
            code="modelling.examples.recipe_controlled",
        )
    if variable_annotation:
        counts["annotation"] = max(
            counts["annotation"],
            (
                chosen
                if chosen is not None
                else limit
                - sum(count for task, count in counts.items() if task != "annotation")
            )
            if annotation_examples_enabled
            else 0,
        )
    if sum(counts.values()) > limit:
        raise InvalidRequest(
            "recipe example count exceeds installed workflow limit",
            code="modelling.examples.recipe_limit",
        )
    return counts, variable_annotation


def _modelling_configuration(
    settings: ApplicationSettings,
    scope: ThreadScope,
    context_choice: WorkflowContextChoice | None,
    document_ids: tuple[str, ...],
    intent: str,
    branch: str,
) -> tuple[ModellingConfig, SnapshotCatalog, KnowledgeConfig]:
    """Validate request choices against installed policy before loading any source."""
    if scope.project_id != settings.project.project_id:
        raise HTTPException(403, "Project access denied")
    config = settings.workflow.modelling
    catalog = settings.snapshot_catalog
    knowledge_config = settings.workflow.knowledge
    if config is None or catalog is None or knowledge_config is None:
        raise HTTPException(
            409, "Configure Core, module ownership and modelling before execution."
        )
    if context_choice is not None:
        if (
            context_choice.example_count is not None
            and context_choice.example_count > settings.workflow.max_examples
        ):
            raise InvalidRequest(
                "example count exceeds installed workflow limit",
                code="modelling.examples.limit",
            )
        if (
            context_choice.interpretation_allowed is True
            and not config.interpretation_allowed
        ):
            raise InvalidRequest(
                "interpretation is not allowed by installed modelling policy",
                code="modelling.interpretation.forbidden",
            )
    prompt = config.prompt_source
    if prompt.ref_type != "commit":
        raise HTTPException(
            409, "Configure the modelling prompt at an exact Git commit."
        )
    if not document_ids or len(document_ids) > 20:
        raise InvalidRequest(
            "select one to twenty source documents", code="workflow.sources.count"
        )
    if len(set(document_ids)) != len(document_ids):
        raise InvalidRequest(
            "select distinct source documents", code="thread.sources.id_duplicate"
        )
    if not intent.strip() or not branch.strip():
        raise InvalidRequest(
            "modelling needs explicit intent and branch",
            code="modelling.intent.required",
        )
    return config, catalog, knowledge_config


def _owned_module(
    manifest: SnapshotManifest,
    knowledge_config: KnowledgeConfig,
    module_id: str,
) -> tuple[ManifestModule, ModuleOwnership]:
    """Bind writable ownership to the module actually resolved into the snapshot."""
    target = next(
        (item for item in manifest.modules if item.module_id == module_id),
        None,
    )
    owner = next(
        (item for item in knowledge_config.modules if item.module_id == module_id),
        None,
    )
    if (
        target is None
        or owner is None
        or (owner.ontology_iri, owner.repository, owner.path)
        != (target.ontology_iri, target.tbox.repository, target.tbox.path)
    ):
        raise HTTPException(409, "Writable module lacks matching pinned ownership.")
    return target, owner


async def _approved_example_groups(
    prompt_set: PromptSet,
    request: ModellingRequest,
    config: ModellingConfig,
    sources: tuple[SourceDocument, ...],
    guidelines: str,
    *,
    snapshot_sha256: str,
    scope: ThreadScope,
    settings: ApplicationSettings,
) -> tuple[AcceptedExampleGroup, ...]:
    """Allocate recipe task counts and freeze only authorized reviewed example selections."""
    counts, variable_annotation = _example_counts(
        prompt_set,
        request.context_choice,
        settings.workflow.max_examples,
        annotation_examples_enabled=config.example_task == "annotation",
    )
    unavailable_annotation = (
        variable_annotation
        and config.example_task is None
        and counts.get("annotation", 0) == 0
    )
    if variable_annotation and config.example_task not in (None, "annotation"):
        raise InvalidRequest(
            "modelling recipes require accepted annotation examples",
            code="modelling.examples.annotation_required",
        )
    requests: list[WorkflowExampleRequest] = []
    if counts.get("annotation", 0) and not unavailable_annotation:
        with stored_data_errors():
            allowed_labels, _ = parse_annotation_guidelines(guidelines)
        requests.append(
            WorkflowExampleRequest(
                "annotation",
                counts["annotation"],
                lambda example: validate_annotation_example(example, allowed_labels),
            )
        )
    validators: dict[ExampleTask, ExampleValidator] = {
        "datamodel": validate_model_example,
        "cq": validate_cq_example,
    }
    for task, validate in validators.items():
        if counts.get(task, 0):
            requests.append(WorkflowExampleRequest(task, counts[task], validate))
    example_selections = (
        (
            await load_workflow_examples(
                queries=tuple((item.document, item.text) for item in sources),
                branch=request.branch,
                snapshot_sha256=snapshot_sha256,
                scope=scope,
                settings=settings,
                requests=tuple(requests),
            )
        )
        if requests
        else {}
    )
    example_groups = tuple(
        AcceptedExampleGroup(
            task=task,
            examples=example_selections[task].examples
            if task in example_selections
            else (),
            requested_count=count,
            selection_reason=(example_selections[task].reason or "selected")
            if task in example_selections
            else (
                "disabled_by_context_choice"
                if request.context_choice is not None
                and request.context_choice.example_count == 0
                else "accepted_example_task_unconfigured"
                if unavailable_annotation and task == "annotation"
                else "example_budget_allocated"
            ),
            selection_warnings=example_selections[task].warnings
            if task in example_selections
            else (),
        )
        for task, count in counts.items()
    )
    return example_groups


async def _saved_artifact_inputs(
    prompt_set: PromptSet,
    artifact_selections: dict[str, SavedArtifactSelector],
    sources: tuple[SourceDocument, ...],
    *,
    branch: str,
    snapshot_sha256: str,
    scope: ThreadScope,
    settings: ApplicationSettings,
) -> tuple[tuple[SelectedSavedArtifact, ...], tuple[SourceDocument, ...]]:
    """Resolve exact owned producers with fresh grants before inheriting their evidence."""
    selected_artifacts: tuple[SelectedSavedArtifact, ...] = ()
    inherited_sources: tuple[SourceDocument, ...] = ()
    if artifact_selections:
        from MongoDBAPI.database_connector import get_db

        database = await get_db(load_database_settings().name)
        repository = ThreadRepository(database)
        access = CurrentCorpusAccess(settings, database)

        async def check_sources(
            _repository: ThreadRepository,
            selected_scope: ThreadScope,
            references: tuple[DocumentRef, ...],
        ) -> None:
            await access.require_frozen_sources(selected_scope.owner_id, references)

        resolved_artifacts = [
            await resolve_saved_artifact(
                repository,
                scope,
                SavedArtifactContext(
                    branch,
                    snapshot_sha256,
                    tuple(item.document for item in sources),
                ),
                alias=alias,
                kind=kind,
                selector=artifact_selections[alias],
                check_frozen_sources=check_sources,
            )
            for alias, kind in prompt_set.external_inputs.items()
        ]
        selected_artifacts = tuple(item.selected for item in resolved_artifacts)
        inherited_sources = tuple(
            source for item in resolved_artifacts for source in item.evidence_sources
        )
    return selected_artifacts, inherited_sources


async def prepare_modelling_request(
    request: ModellingRequest,
    *,
    scope: ThreadScope,
    settings: ApplicationSettings,
) -> PreparedModellingRun:
    """Authorize sources and freeze exact Core, prompt, and knowledge inputs."""
    require_selection_route(request.selection, settings.project.connection_policy)
    output = resolve_output_choice(
        request.output_choice,
        max_output_tokens=settings.workflow.max_output_tokens,
        estimated_output_tokens=settings.workflow.estimated_output_tokens,
    )
    config, catalog, knowledge_config = _modelling_configuration(
        settings,
        scope,
        request.context_choice,
        request.document_ids,
        request.intent,
        request.branch,
    )
    prompt = config.prompt_source
    loaded = await load_thread_documents(request.document_ids, scope, settings)
    sources = tuple(source_document(document, texts) for document, texts in loaded)
    resolver = SnapshotResolver(get_snapshot_source(), bounded_executor=run_bounded)
    resolution = await asyncio.to_thread(
        resolver.resolve,
        root_module_ids=catalog.root_module_ids,
        modules=catalog.modules,
        import_map=catalog.import_map,
        linked_data_policy=catalog.linked_data,
    )
    build = resolution.build
    target, owner = _owned_module(
        build.manifest, knowledge_config, config.target_module_id
    )
    artifacts = await asyncio.to_thread(
        load_snapshot_artifacts,
        resolver,
        build,
        policy=ValidationPolicy(require_reviewed=False),
    )
    knowledge = await asyncio.to_thread(
        knowledge_from_frozen_inputs,
        build.manifest,
        artifacts.base.modules,
        knowledge_config,
        token_budget=settings.workflow.context_token_budget,
        mode=request.context_choice.knowledge_mode
        if request.context_choice
        else "full",
        query_text=(request.intent + "\n" + "\n".join(item.text for item in sources))
        if request.context_choice and request.context_choice.knowledge_mode == "ranked"
        else "",
    )
    if config.target_shapes_path is not None:
        existing = [
            (module.module_id, artifact.role)
            for module in build.manifest.modules
            for artifact in module.artifacts
            if artifact.source.path == config.target_shapes_path
        ]
        if any(
            module.tbox.path == config.target_shapes_path
            for module in build.manifest.modules
        ) or any(
            module_id != target.module_id or role != "shapes"
            for module_id, role in existing
        ):
            raise HTTPException(
                409, "Writable shape path conflicts with pinned Core artifacts."
            )
    source = selected_prompt_source(prompt, request.personal_prompt)
    prompt_bytes = await asyncio.to_thread(
        resolver.source.read_pinned_file,
        source.repository,
        source.commit_sha,
        source.path,
    )
    prompt_yaml = prompt_bytes.content.decode("utf-8")
    prompt_set = prepare_prompt(prompt_yaml, source, reader=read_pinned_prompt)
    artifact_selections = request.artifact_inputs or {}
    if set(artifact_selections) != set(prompt_set.external_inputs):
        raise InvalidRequest(
            "selected saved artifacts must match the recipe aliases",
            code="recipe.saved_artifact_bindings_mismatch",
        )
    uses_corpus_search = any(
        "corpus_search" in stage.tools for stage in prompt_set.stages
    )
    if uses_corpus_search and config.corpus_search is None:
        raise HTTPException(
            409, "Configure scoped corpus search before using this recipe tool."
        )
    annotation_sources: tuple[AnnotationSourceInput, ...] = ()
    if any(stage.parser == "annotation" for stage in prompt_set.stages):
        with stored_data_errors():
            labels, categories = parse_annotation_guidelines(artifacts.guidelines)
        annotation_sources = tuple(
            _annotation_source(item.source_id, texts, labels, categories)
            for item, (_, texts) in zip(sources, loaded, strict=True)
        )
    selected_annotations = (
        (
            await _selected_source_annotations(
                sources,
                branch=request.branch,
                snapshot_sha256=build.closure_sha256,
                scope=scope,
                settings=settings,
            )
        )
        if any(
            stage.inputs.get("annotations") == PREPARED_ANNOTATIONS
            for stage in prompt_set.stages
        )
        else ()
    )
    selected_artifacts, inherited_sources = await _saved_artifact_inputs(
        prompt_set,
        artifact_selections,
        sources,
        branch=request.branch,
        snapshot_sha256=build.closure_sha256,
        scope=scope,
        settings=settings,
    )
    material_sources = merge_evidence_sources(sources, inherited_sources)
    reference_materials = await load_reference_materials(
        prompt_set.materials,
        material_sources,
        scope,
        settings,
    )
    merged_sources = merge_evidence_sources(material_sources, reference_materials)
    primary_documents = {source.document for source in sources}
    reference_materials = tuple(
        source for source in merged_sources if source.document not in primary_documents
    )
    example_groups = await _approved_example_groups(
        prompt_set,
        request,
        config,
        sources,
        artifacts.guidelines,
        snapshot_sha256=build.closure_sha256,
        scope=scope,
        settings=settings,
    )
    inputs = ModellingInput(
        scope=ModellingScope(
            project_id=scope.project_id,
            branch=request.branch,
            snapshot=DatamodelSnapshotRef(
                commit_sha=target.tbox.commit_sha,
                closure_sha256=build.closure_sha256,
            ),
            configuration_sha256=utf8_sha256(settings.model_dump_json()),
        ),
        evidence=ModellingEvidence(
            sources=sources,
            reference_materials=reference_materials,
            corpus_search_policy=config.corpus_search if uses_corpus_search else None,
            annotation_sources=annotation_sources,
        ),
        reuse=ModellingReuse(
            example_groups=example_groups,
            selected_cqs=request.selected_cqs,
            selected_annotations=selected_annotations,
            selected_artifacts=selected_artifacts,
        ),
        context=ModellingContext(
            knowledge_config=knowledge_config,
            context_choice=request.context_choice,
            guidelines=artifacts.guidelines,
            context_text=knowledge.context.text,
            index_identity_sha256=knowledge.index.identity_sha256,
        ),
        instruction=ModellingInstruction(
            intent=request.intent,
            evidence=EvidenceRequirements(
                interpretation_allowed=(
                    config.interpretation_allowed
                    if request.context_choice is None
                    or request.context_choice.interpretation_allowed is None
                    else request.context_choice.interpretation_allowed
                )
            ),
        ),
        target=ModellingTarget(
            base=artifacts.base,
            target_module_id=target.module_id,
            shape_modules=artifacts.shapes,
            edit=DraftEditScope(
                target_module_path=target.tbox.path,
                owned_namespaces=owner.owned_namespaces,
                target_shapes_path=config.target_shapes_path,
                target_cqs_path=config.target_cqs_path,
                schema_term_mode=request.context_choice.schema_term_mode
                if request.context_choice
                else None,
            ),
        ),
        execution=ModellingExecution(
            selection=request.selection,
            # GTA's text tool protocol supports configurable API and local models.
            tool_mode="emulated"
            if any(stage.tools for stage in prompt_set.stages)
            else "native",
            limits=RunLimits(
                feedback_limit=settings.workflow.feedback_limit,
                max_output_tokens=output.max_output_tokens,
                estimated_output_tokens=output.estimated_output_tokens,
                request_token_budget=settings.workflow.request_token_budget,
                max_total_provider_calls=config.max_total_provider_calls,
                max_total_estimated_tokens=config.max_total_estimated_tokens,
            ),
        ),
    )
    prepared = prepare_modelling(
        inputs, prompt_yaml=prompt_yaml, source=source, reader=read_pinned_prompt
    )
    prepared_payload(prepared)
    return prepared


def rebuild_modelling_tool_context(
    prepared: PreparedModellingRun,
) -> RequestToolContext | None:
    """Rebuild only from persisted exact inputs; worker replay never fetches sources."""
    prompt = prepared_prompt_set(prepared)
    if not any(stage.tools for stage in prompt.stages):
        return None
    inputs = prepared.inputs
    with stored_data_errors():
        ModellingInput.model_validate_json(inputs.model_dump_json())
    config = inputs.context.knowledge_config
    if config is None or inputs.target.base.manifest_json is None:
        raise IntegrityViolation(
            "request tools need frozen knowledge configuration and manifest"
        )
    with stored_data_errors():
        manifest = SnapshotManifest.model_validate_json(
            inputs.target.base.manifest_json
        )
    knowledge = knowledge_from_frozen_inputs(
        manifest,
        inputs.target.base.modules,
        config,
        token_budget=2_000_000,
    )
    if knowledge.index.identity_sha256 != inputs.context.index_identity_sha256:
        raise IntegrityViolation(
            "frozen request tool index differs from prepared identity"
        )
    cited_sources = evidence_sources(inputs)
    source_ids_by_document: dict[str, list[str]] = {}
    for item in cited_sources:
        source_ids_by_document.setdefault(item.document.document_id, []).append(
            item.source_id
        )
    aliases = {
        document_id: ids[0]
        for document_id, ids in source_ids_by_document.items()
        if len(ids) == 1
    }
    source_ids_by_ref = {item.document: item.source_id for item in cited_sources}
    aliases.update(
        {
            f"material.{alias}": source_ids_by_ref[reference]
            for alias, reference in prompt.materials.items()
        }
    )
    cqs_by_term = {
        iri: tuple(
            cq for cq in inputs.target.base.cqs if cq.query and f"<{iri}>" in cq.query
        )
        for iri in knowledge.index.terms
    }
    shape_graph = Graph()
    for shape in inputs.target.shape_modules:
        shape_graph.parse(data=shape.content.decode("utf-8"), format="turtle")
    shape_lines: dict[str, list[str]] = {iri: [] for iri in knowledge.index.terms}
    for subject, predicate, obj in shape_graph:
        line = f"{subject.n3()} {predicate.n3()} {obj.n3()} ."
        for term in (subject, predicate, obj):
            if isinstance(term, URIRef) and str(term) in shape_lines:
                shape_lines[str(term)].append(line)
    return RequestToolContext(
        project_id=inputs.scope.project_id,
        branch=inputs.scope.branch,
        snapshot_sha256=inputs.scope.snapshot.closure_sha256,
        index=knowledge.index,
        enabled_tools=(),
        sources=cited_sources,
        example_groups=inputs.reuse.example_groups,
        resolved_references=aliases,
        cqs_by_term={iri: values for iri, values in cqs_by_term.items() if values},
        shapes_by_term={
            iri: tuple(sorted(set(lines)))
            for iri, lines in shape_lines.items()
            if lines
        },
    )
