"""Server preparation for one authorized, pinned Mode A modelling attempt."""

from __future__ import annotations

import asyncio
import hashlib
import json
from dataclasses import dataclass

from fastapi import HTTPException
from pydantic import TypeAdapter
from rdflib import Graph, URIRef

from .application_settings import ApplicationSettings
from .content_hash import utf8_sha256
from .datamodel_snapshots.builder import SnapshotBuild
from .datamodel_snapshots.models import ManifestSource
from .datamodel_snapshots.resolver import SnapshotResolver
from .generation.context import CompletionSelection, PromptSource, SourceSection
from .generation.engine import parse_annotation_guidelines
from .generation.examples import Example
from .generation.modelling import (
    AnnotationSourceInput,
    ModellingInput,
    PreparedModellingRun,
    prepare_modelling,
)
from .generation.prompts import prepare_prompt
from .generation.request_tools import RequestToolContext
from .generation.stages.modelling import SourceDocument
from .knowledge.loading import knowledge_from_frozen_inputs
from .projects.context import DatamodelSnapshotRef
from .snapshot_runtime import get_snapshot_source
from .text_references import DocumentRef, segment_reference
from .threads.models import ThreadScope
from .threads.prepared import prepared_payload
from .validation import (
    CompetencyQuestion,
    ContentInput,
    RdfInput,
    ValidationInput,
    ValidationPolicy,
)
from .validation.identity import report_identity

_CQS = TypeAdapter(tuple[CompetencyQuestion, ...])
_EMPTY_ABOX = b""


@dataclass(frozen=True)
class _ArtifactInputs:
    base: ValidationInput
    shapes: tuple[RdfInput, ...]
    guidelines: str


def _read_exact(resolver: SnapshotResolver, source: ManifestSource) -> bytes:
    pinned = resolver.source.read_pinned_file(
        source.repository, source.commit_sha, source.path,
    )
    if (pinned.expected_blob_sha != source.blob_sha
            or hashlib.sha256(pinned.content).hexdigest() != source.sha256):
        raise ValueError(f"pinned source differs from verified closure: {source.path}")
    return pinned.content


def _catalogue(content: bytes, module_id: str) -> tuple[CompetencyQuestion, ...]:
    try:
        payload = json.loads(content.decode("utf-8"))
        if (not isinstance(payload, dict)
                or set(payload) != {"schema_version", "module_id", "cqs"}
                or type(payload["schema_version"]) is not int
                or payload["schema_version"] != 1
                or payload["module_id"] != module_id):
            raise ValueError("invalid CQ catalogue envelope")
        questions = _CQS.validate_python(payload["cqs"])
        if any(item.module_id != module_id for item in questions):
            raise ValueError("CQ catalogue contains another module's question")
        return questions
    except (UnicodeError, ValueError) as error:
        raise ValueError(f"invalid pinned CQ catalogue for {module_id}") from error


def _artifact_inputs(resolver: SnapshotResolver, build: SnapshotBuild) -> _ArtifactInputs:
    modules: list[RdfInput] = []
    shapes: list[RdfInput] = []
    catalogues: dict[str, ContentInput] = {}
    cqs: list[CompetencyQuestion] = []
    guidelines: list[str] = []
    for module in build.manifest.modules:
        content = _read_exact(resolver, module.tbox)
        modules.append(RdfInput(
            module.tbox.path, content, module.tbox.sha256,
        ))
        for artifact in module.artifacts:
            source = artifact.source
            content = _read_exact(resolver, source)
            if artifact.role == "shapes":
                shapes.append(RdfInput(source.path, content, source.sha256))
            elif artifact.role == "cqs":
                if module.module_id in catalogues:
                    raise ValueError(f"multiple CQ catalogues for {module.module_id}")
                catalogues[module.module_id] = ContentInput(
                    source.path, content, source.sha256,
                )
                cqs.extend(_catalogue(content, module.module_id))
            elif artifact.role == "guidelines":
                guidelines.append(content.decode("utf-8"))
    base = ValidationInput(
        closure_sha256=build.closure_sha256,
        modules=tuple(modules),
        abox=RdfInput("@pinned/empty-abox.ttl", _EMPTY_ABOX, hashlib.sha256(_EMPTY_ABOX).hexdigest()),
        shapes=None,
        cqs=tuple(cqs),
        policy=ValidationPolicy(require_reviewed=False),
        manifest_json=build.manifest.model_dump_json().encode("utf-8"),
        cq_catalogues=catalogues,
    )
    report_identity(base)
    return _ArtifactInputs(base, tuple(shapes), "\n\n".join(guidelines))


def _source_document(
    source_id: str, document: DocumentRef, texts: tuple[str, ...],
) -> SourceDocument:
    text = "\n".join(texts)
    segments = []
    offset = 0
    for index, part in enumerate(texts):
        if part:
            segments.append(segment_reference(
                document=document,
                segment_id="header" if index == 0 else f"subentry-{index}",
                text=text, start=offset, end=offset + len(part),
            ))
        offset += len(part) + 1
    if not segments:
        raise ValueError(f"selected source has no text: {document.document_id}")
    return SourceDocument(
        source_id=source_id, document=document, text=text, segments=tuple(segments),
    )


def _source_id(document: DocumentRef) -> str:
    """Keep evidence aliases bound to one exact document revision across turns."""
    return "source-" + utf8_sha256(document.model_dump_json())[:32]


def _annotation_source(
    source_id: str, texts: tuple[str, ...],
    labels: tuple[str, ...], categories: tuple[str, ...],
) -> AnnotationSourceInput:
    sections: list[SourceSection] = []
    offset = 0
    for part in texts:
        sections.append(SourceSection(text=part, start=offset, end=offset + len(part)))
        offset += len(part) + 1
    return AnnotationSourceInput(
        source_id=source_id, header=sections[0],
        subentries=tuple(sections[1:]),
        allowed_labels=labels, category_names=categories,
    )


async def prepare_modelling_request(
    *,
    document_ids: tuple[str, ...],
    intent: str,
    branch: str,
    selection: CompletionSelection,
    scope: ThreadScope,
    settings: ApplicationSettings,
) -> PreparedModellingRun:
    """Authorize sources and freeze exact Core, prompt, and knowledge inputs."""
    if scope.project_id != settings.project.project_id:
        raise HTTPException(403, "Project access denied")
    config = settings.workflow.modelling
    catalog = settings.snapshot_catalog
    knowledge_config = settings.workflow.knowledge
    if config is None or catalog is None or knowledge_config is None:
        raise HTTPException(409, "Configure Core, module ownership and modelling before execution.")
    prompt = config.prompt_source
    if prompt.ref_type != "commit":
        raise HTTPException(409, "Configure the modelling prompt at an exact Git commit.")
    if not document_ids or len(document_ids) > 20 or len(set(document_ids)) != len(document_ids):
        raise ValueError("select one to twenty distinct source documents")
    if not intent.strip() or not branch.strip():
        raise ValueError("modelling needs explicit intent and branch")
    # Deferred import avoids generation_runtime -> service -> modelling_runtime cycles.
    from .generation_runtime import load_thread_document, load_workflow_examples

    loaded = await asyncio.gather(*(
        load_thread_document(item, scope, settings) for item in document_ids
    ))
    sources = tuple(
        _source_document(_source_id(document), document, texts)
        for document, texts in loaded
    )
    resolver = SnapshotResolver(get_snapshot_source())
    resolution = await asyncio.to_thread(
        resolver.resolve,
        root_module_ids=catalog.root_module_ids,
        modules=catalog.modules,
        import_map=catalog.import_map,
    )
    build = resolution.build
    target = next(
        (item for item in build.manifest.modules if item.module_id == config.target_module_id),
        None,
    )
    owner = next(
        (item for item in knowledge_config.modules if item.module_id == config.target_module_id),
        None,
    )
    if (target is None or owner is None
            or (owner.ontology_iri, owner.repository, owner.path) != (
                target.ontology_iri, target.tbox.repository, target.tbox.path
            )):
        raise HTTPException(409, "Writable module lacks matching pinned ownership.")
    artifacts = await asyncio.to_thread(_artifact_inputs, resolver, build)
    knowledge = await asyncio.to_thread(
        knowledge_from_frozen_inputs,
        build.manifest, artifacts.base.modules, knowledge_config,
        token_budget=settings.workflow.context_token_budget,
    )
    if config.target_shapes_path is not None:
        existing = [
            (module.module_id, artifact.role)
            for module in build.manifest.modules
            for artifact in module.artifacts
            if artifact.source.path == config.target_shapes_path
        ]
        if (any(module.tbox.path == config.target_shapes_path
                for module in build.manifest.modules)
                or any(module_id != target.module_id or role != "shapes"
                       for module_id, role in existing)):
            raise HTTPException(409, "Writable shape path conflicts with pinned Core artifacts.")
    source = PromptSource(
        repository=prompt.repository, commit_sha=prompt.ref_name,
        path=prompt.path, scope="default",
    )
    prompt_bytes = await asyncio.to_thread(
        resolver.source.read_pinned_file,
        prompt.repository, prompt.ref_name, prompt.path,
    )
    prompt_yaml = prompt_bytes.content.decode("utf-8")
    prompt_set = prepare_prompt(prompt_yaml, source)
    annotation_sources: tuple[AnnotationSourceInput, ...] = ()
    if prompt_set.stages[0].parser == "annotation":
        labels, categories = parse_annotation_guidelines(artifacts.guidelines)
        annotation_sources = tuple(
            _annotation_source(item.source_id, texts, labels, categories)
            for item, (_, texts) in zip(sources, loaded)
        )
    examples: tuple[Example, ...] = ()
    example_reason = "no_accepted_examples_requested"
    if any("similar_examples" in stage.tools for stage in prompt_set.stages):
        if config.example_task is None:
            example_reason = "accepted_example_task_unconfigured"
        else:
            selected = await load_workflow_examples(
                queries=tuple((item.document, item.text) for item in sources),
                branch=branch, task=config.example_task,
                snapshot_sha256=build.closure_sha256,
                scope=scope, settings=settings,
            )
            examples, example_reason = selected.examples, selected.reason or "selected"
    inputs = ModellingInput(
        project_id=scope.project_id, branch=branch, intent=intent,
        sources=sources,
        annotation_sources=annotation_sources,
        snapshot=DatamodelSnapshotRef(
            commit_sha=target.tbox.commit_sha,
            closure_sha256=build.closure_sha256,
        ),
        selection=selection,
        configuration_sha256=utf8_sha256(settings.model_dump_json()),
        base=artifacts.base,
        target_module_path=target.tbox.path,
        target_module_id=target.module_id,
        owned_namespaces=owner.owned_namespaces,
        shape_modules=artifacts.shapes,
        target_shapes_path=config.target_shapes_path,
        guidelines=artifacts.guidelines,
        context_text=knowledge.context.text,
        index_identity_sha256=knowledge.index.identity_sha256,
        knowledge_config=knowledge_config,
        examples=examples,
        example_task=config.example_task,
        example_selection_reason=example_reason,
        interpretation_allowed=config.interpretation_allowed,
        feedback_limit=settings.workflow.feedback_limit,
        max_output_tokens=settings.workflow.max_output_tokens,
        request_token_budget=settings.workflow.request_token_budget,
        max_total_provider_calls=config.max_total_provider_calls,
        max_total_estimated_tokens=config.max_total_estimated_tokens,
    )
    prepared = prepare_modelling(inputs, prompt_yaml=prompt_yaml, source=source)
    prepared_payload(prepared)
    return prepared


def rebuild_modelling_tool_context(
    prepared: PreparedModellingRun,
) -> RequestToolContext | None:
    """Rebuild only from persisted exact inputs; worker replay never fetches sources."""
    prompt = prepare_prompt(prepared.prompt_yaml, prepared.prompt_source)
    if not any(stage.tools for stage in prompt.stages):
        return None
    inputs = prepared.inputs
    if (utf8_sha256(inputs.model_dump_json()) != prepared.input_sha256
            or utf8_sha256(prepared.prompt_yaml) != prepared.prompt_sha256):
        raise ValueError("prepared modelling inputs changed after preparation")
    ModellingInput.model_validate_json(inputs.model_dump_json())
    config = inputs.knowledge_config
    if config is None or inputs.base.manifest_json is None:
        raise ValueError("request tools need frozen knowledge configuration and manifest")
    from .datamodel_snapshots.models import SnapshotManifest

    manifest = SnapshotManifest.model_validate_json(inputs.base.manifest_json)
    knowledge = knowledge_from_frozen_inputs(
        manifest, inputs.base.modules, config,
        token_budget=2_000_000,
    )
    if knowledge.index.identity_sha256 != inputs.index_identity_sha256:
        raise ValueError("frozen request tool index differs from prepared identity")
    cqs_by_term = {
        iri: tuple(cq for cq in inputs.base.cqs if cq.query and f"<{iri}>" in cq.query)
        for iri in knowledge.index.terms
    }
    shape_graph = Graph()
    for shape in inputs.shape_modules:
        shape_graph.parse(data=shape.content.decode("utf-8"), format="turtle")
    shape_lines: dict[str, list[str]] = {iri: [] for iri in knowledge.index.terms}
    for subject, predicate, obj in shape_graph:
        line = f"{subject.n3()} {predicate.n3()} {obj.n3()} ."
        for term in (subject, predicate, obj):
            if isinstance(term, URIRef) and str(term) in shape_lines:
                shape_lines[str(term)].append(line)
    return RequestToolContext(
        project_id=inputs.project_id, branch=inputs.branch,
        snapshot_sha256=inputs.snapshot.closure_sha256,
        index=knowledge.index,
        enabled_tools=(), sources=inputs.sources,
        examples=inputs.examples,
        example_task=inputs.example_task,
        example_selection_reason=inputs.example_selection_reason,
        resolved_references={
            item.document.document_id: item.source_id for item in inputs.sources
        },
        cqs_by_term={iri: values for iri, values in cqs_by_term.items() if values},
        shapes_by_term={iri: tuple(sorted(set(lines))) for iri, lines in shape_lines.items() if lines},
    )
