"""Pure projection of frozen guidelines, source sections and ontology references."""

from collections.abc import Mapping, Sequence

from datamodel_workflow.annotation.guidelines import (
    GuidelinesContext,
    guideline_label_classes,
)
from datamodel_workflow.core.content_hash import utf8_sha256
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.core.source import SourceDocument
from datamodel_workflow.core.text_references import segment_text
from datamodel_workflow.datamodel.snapshots.models import SnapshotManifest
from datamodel_workflow.knowledge.selection import (
    FrozenOntology,
    OntologyPartReference,
    ResolvedOntologyPart,
)
from datamodel_workflow.steps.kinds.context import SourcesContext
from datamodel_workflow.datamodel.validation.models import ValidationInput


def guidelines_context(
    manifest: SnapshotManifest,
    text: str,
    ontology_contents: Mapping[str, str] | Sequence[str] = (),
) -> GuidelinesContext:
    from datamodel_workflow.annotation.parsing import parse_annotation_guidelines

    labels, categories = parse_annotation_guidelines(text) if text else ((), ())
    sources = (
        tuple(
            artifact.source
            for module in manifest.modules
            for artifact in module.artifacts
            if artifact.role == "guidelines"
        )
        if text
        else ()
    )
    return GuidelinesContext(
        text=text,
        allowed_labels=labels,
        label_classes=guideline_label_classes(text, ontology_contents),
        category_names=categories,
        sources=sources,
    )


def resolve_ontology_part(
    rule: OntologyPartReference,
    base: ValidationInput,
    manifest: SnapshotManifest,
    index: FrozenOntology,
    *,
    max_characters: int,
) -> ResolvedOntologyPart:
    if rule.revision not in {"run", base.closure_sha256}:
        raise InvalidRequest(
            "Ontology reference revision differs from selected run",
            code="pipeline.ontology_part_revision",
        )
    modules = {module.module_id: module.tbox.path for module in manifest.modules}
    if set(rule.modules) - modules.keys():
        raise InvalidRequest(
            "Unknown ontology module", code="recipe.ontology_module_unknown"
        )
    selected = index.select(
        paths=tuple(modules[module_id] for module_id in rule.modules),
        iris=rule.iris,
        max_characters=max_characters,
    )
    if selected.omitted_triples:
        raise InvalidRequest(
            "Ontology reference exceeds the template size limit",
            code="recipe.ontology_part_limit",
        )
    hashes = {source.path: source.sha256 for source in base.modules}
    return ResolvedOntologyPart(
        rule=rule,
        closure_sha256=base.closure_sha256,
        content=selected.content,
        sha256=utf8_sha256(selected.content),
        source_hashes={path: hashes[path] for path in selected.paths},
        total_triples=selected.total_triples,
    )


def sources_context(
    documents: tuple[SourceDocument, ...], materials: tuple[SourceDocument, ...]
) -> SourcesContext:
    sections = (
        tuple(
            segment_text(segment, documents[0].text)
            for segment in documents[0].segments
        )
        if len(documents) == 1
        else ()
    )
    return SourcesContext(
        documents=documents,
        materials=materials,
        header_text=sections[0] if sections else "",
        subentry_texts=sections[1:],
    )
