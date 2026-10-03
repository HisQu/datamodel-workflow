"""Bounded, pure request tools over already scoped and pinned modelling inputs.

The application resolves permissions, source aliases and catalogue versions before
constructing this context. A tool call cannot fetch new data or select its own scope.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, cast

from datamodel_workflow.core.completion import ToolDefinition

from ..corpus.config import CorpusSearchPolicy
from datamodel_workflow.core.errors import InvalidRequest
from ..knowledge.index import KnowledgeIndex, Term
from ..knowledge.ranking import rank_terms
from ..knowledge.selection import FrozenOntology
from ..annotation.guidelines import GuidelinesContext, guideline_lookup
from datamodel_workflow.core.text_references import require_document_text
from datamodel_workflow.datamodel.validation.models import CompetencyQuestion
from datamodel_workflow.knowledge.examples import (
    EXAMPLE_TYPES,
    AcceptedExampleGroup,
    ExampleResultType,
)
from datamodel_workflow.core.source import SourceDocument


class ToolInputError(ValueError):
    """A model supplied an unknown tool, argument, term or prepared reference."""


class ToolContextError(RuntimeError):
    """The caller supplied inconsistent scoped inputs; do not downgrade this."""


MAX_TOOL_REPLY_BYTES = 64_000
MAX_TOOL_QUERY_CHARACTERS = 200
MAX_TOOL_CALL_ID_CHARACTERS = 120
MAX_TOOL_CALL_NAME_CHARACTERS = 120
MAX_TOOL_ARGUMENT_CHARACTERS = 4096


_TOOLS = {
    "term_axioms": (
        "Exact RDF axioms and blank-node restrictions of one pinned term.",
        "iri",
        ("ontology",),
    ),
    "guideline_lookup": (
        "Search the exact consumed annotation guideline revision.",
        "query",
        ("guidelines",),
    ),
    "term_details": (
        "Full details and directed relations of one known term.",
        "iri",
        ("ontology",),
    ),
    "term_neighbors": (
        "Bounded graph neighbors of one known term.",
        "iri",
        ("ontology",),
    ),
    "term_search": (
        "Search known terms by name or definition.",
        "query",
        ("ontology",),
    ),
    "term_contracts": (
        "Prepared CQ and SHACL summaries involving one term.",
        "iri",
        ("ontology",),
    ),
    "similar_examples": (
        "Already authorized accepted examples selected for this run.",
        None,
        ("ontology", "examples"),
    ),
    "source_reference": (
        "One exact prepared source or pre-resolved reference.",
        "reference",
        ("ontology", "sources"),
    ),
    "corpus_search": (
        "Search current managed corpus sources for exact citable evidence.",
        "query",
        ("ontology", "sources"),
    ),
}


def validate_tool_names(enabled: tuple[str, ...]) -> None:
    """Validate recipe names without inventing run-specific policy bounds."""
    if len(set(enabled)) != len(enabled) or set(enabled) - _TOOLS.keys():
        raise ToolContextError("unknown or repeated enabled request tool")


def validate_recipe_tools(enabled: tuple[str, ...], needs: tuple[str, ...]) -> None:
    """Reject every authored tool before execution using the installed catalogue."""
    try:
        validate_tool_names(enabled)
    except ToolContextError:
        raise InvalidRequest(
            "Recipe tools must be known and unique", code="recipe.tool_unknown"
        ) from None
    if any(set(_TOOLS[name][2]) - set(needs) for name in enabled):
        raise InvalidRequest(
            "Tool requires context the step does not declare",
            code="recipe.tool_context",
        )


def validate_frozen_tool_context(
    enabled: tuple[str, ...], context: Mapping[str, Any]
) -> None:
    """Preflight run-specific facts before the first provider step can execute."""
    validate_recipe_tools(enabled, tuple(context))
    if set(enabled) <= {"guideline_lookup"}:
        return
    ontology = context.get("ontology", {})
    base = ontology.get("base", {})
    if any(
        value is None
        for value in (
            ontology.get("knowledge_config"),
            base.get("manifest_json"),
            ontology.get("tool_context_budget"),
        )
    ):
        raise InvalidRequest(
            "Request tools need frozen knowledge configuration and manifest",
            code="pipeline.tool_knowledge",
        )
    if "corpus_search" in enabled:
        sources = context.get("sources", {})
        documents = (
            *sources.get("documents", ()),
            *sources.get("materials", ()),
            *context.get("materials", {}).get("documents", ()),
        )
        if (
            ontology.get("corpus_search_policy") is None
            or not documents
            or len({item["document"]["corpus_id"] for item in documents}) != 1
        ):
            raise InvalidRequest(
                "Corpus search needs frozen policy and one scoped corpus",
                code="pipeline.tool_search_scope",
            )


def tool_definitions(
    enabled: tuple[str, ...],
    *,
    search_policy: CorpusSearchPolicy | None = None,
) -> tuple[ToolDefinition, ...]:
    """Advertise tools under this attempt's frozen installed search policy."""
    validate_tool_names(enabled)
    definitions: list[ToolDefinition] = []
    for name in enabled:
        description, required, _ = _TOOLS[name]
        properties: dict[str, Any] = {}
        if name == "corpus_search":
            if search_policy is None:
                raise ToolContextError("corpus search needs frozen installed policy")
            properties["query"] = {
                "type": "string",
                "minLength": 1,
                "maxLength": search_policy.max_query_characters,
            }
            properties["limit"] = {
                "type": "integer",
                "minimum": 1,
                "maximum": search_policy.max_results,
            }
        elif required:
            properties[required] = {
                "type": "string",
                "minLength": 1,
                "maxLength": MAX_TOOL_QUERY_CHARACTERS,
            }
        if name in {
            "guideline_lookup",
            "term_neighbors",
            "term_search",
            "term_contracts",
            "similar_examples",
        }:
            properties["limit"] = {
                "type": "integer",
                "minimum": 1,
                "maximum": 3 if name == "similar_examples" else 10,
            }
        if name == "similar_examples":
            properties["result_type"] = {"type": "string", "enum": list(EXAMPLE_TYPES)}
        definitions.append(
            ToolDefinition(
                name=name,
                description=description,
                parameters={
                    "type": "object",
                    "properties": properties,
                    "required": [required] if required else [],
                    "additionalProperties": False,
                },
            )
        )
    return tuple(definitions)


@dataclass(frozen=True)
class RequestToolContext:
    """A transient view assembled only from this actor's resolved run inputs."""

    project_id: str
    branch: str
    snapshot_sha256: str
    index: KnowledgeIndex | None
    enabled_tools: tuple[str, ...]
    ontology: FrozenOntology | None = None
    guidelines: GuidelinesContext | None = None
    sources: tuple[SourceDocument, ...] = ()
    example_groups: tuple[AcceptedExampleGroup, ...] = ()
    cqs_by_term: Mapping[str, tuple[CompetencyQuestion, ...]] = field(
        default_factory=dict
    )
    shapes_by_term: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    resolved_references: Mapping[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        validate_tool_names(self.enabled_tools)
        if (
            not self.project_id
            or not self.branch
            or (
                self.index is not None
                and self.index.closure_sha256 != self.snapshot_sha256
            )
        ):
            raise ToolContextError(
                "request tool context has an invalid scope or snapshot"
            )
        if (
            any(name.startswith("term_") for name in self.enabled_tools)
            and self.index is None
        ):
            raise ToolContextError("ontology lookup needs its pinned knowledge index")
        if "term_axioms" in self.enabled_tools and self.ontology is None:
            raise ToolContextError("axiom lookup needs its frozen RDF closure")
        source_ids = {source.source_id for source in self.sources}
        if len(source_ids) != len(self.sources):
            raise ToolContextError("duplicate prepared source ID")
        for source in self.sources:
            if source.document.project_id != self.project_id:
                raise ToolContextError("prepared source is outside project scope")
            try:
                require_document_text(source.document, source.text)
            except (ValueError, InvalidRequest) as error:
                raise ToolContextError(
                    "prepared source text does not match its revision"
                ) from error
        for alias, source_id in self.resolved_references.items():
            if not alias or source_id not in source_ids:
                raise ToolContextError("resolved reference is not a prepared source")
        self._validate_examples()
        if (self.cqs_by_term or self.shapes_by_term) and (
            self.index is None
            or set(self.cqs_by_term) - self.index.terms.keys()
            or set(self.shapes_by_term) - self.index.terms.keys()
        ):
            raise ToolContextError("contract lookup references an unknown pinned term")

    def _validate_examples(self) -> None:
        """Check each frozen example and its evidence against this pinned scope."""
        if len({group.result_type for group in self.example_groups}) != len(
            self.example_groups
        ):
            raise ToolContextError("request example result types must be unique")
        for example in (
            example for group in self.example_groups for example in group.examples
        ):
            if (
                example.document.project_id != self.project_id
                or example.snapshot_sha256 != self.snapshot_sha256
            ):
                raise ToolContextError("accepted example is outside pinned scope")
            try:
                require_document_text(example.document, example.source_text)
                json.dumps(example.accepted_output, ensure_ascii=False, sort_keys=True)
            except (TypeError, ValueError, InvalidRequest) as error:
                raise ToolContextError(
                    "accepted example is not valid pinned JSON/text"
                ) from error
            if any(
                (reference.project_id, reference.corpus_id)
                != (self.project_id, example.document.corpus_id)
                for reference in example.evidence_documents
            ):
                raise ToolContextError(
                    "accepted example evidence is outside pinned scope"
                )


def _args(
    arguments: Mapping[str, Any],
    required: str | None,
    *,
    limit: bool,
    max_limit: int = 10,
) -> tuple[str | None, int]:
    allowed = {required} if required else set()
    if limit:
        allowed.add("limit")
    if set(arguments) - allowed or (required and required not in arguments):
        raise ToolInputError("unexpected or missing request tool argument")
    value = arguments.get(required) if required else None
    if required and (
        not isinstance(value, str)
        or not value.strip()
        or len(value) > MAX_TOOL_QUERY_CHARACTERS
    ):
        raise ToolInputError(
            f"{required} must be a nonempty string of at most {MAX_TOOL_QUERY_CHARACTERS} characters"
        )
    count = arguments.get("limit", min(5, max_limit))
    if type(count) is not int or not 1 <= count <= max_limit:
        raise ToolInputError(f"limit must be an integer between 1 and {max_limit}")
    return value, count


def _clip(value: str, size: int) -> dict[str, Any]:
    return {
        "text": value[:size],
        "truncated": len(value) > size,
        "total_characters": len(value),
    }


def _term(context: RequestToolContext, iri: str) -> Term:
    if context.index is None:
        raise ToolContextError("ontology lookup needs its pinned knowledge index")
    term = context.index.terms.get(iri)
    if term is None:
        raise ToolInputError("term is absent from the pinned knowledge index")
    return term


def _similar_examples(
    arguments: Mapping[str, Any],
    context: RequestToolContext,
) -> dict[str, Any]:
    """Select one frozen result group and return its deterministic bounded ranking."""
    requested_type: ExampleResultType | None = None
    if "result_type" in arguments:
        raw_type = arguments["result_type"]
        if raw_type not in EXAMPLE_TYPES:
            raise ToolInputError("example result type is unavailable")
        requested_type = cast(ExampleResultType, raw_type)
        arguments = {
            key: value for key, value in arguments.items() if key != "result_type"
        }
    _, limit = _args(arguments, None, limit=True, max_limit=3)
    groups = context.example_groups
    if requested_type is None:
        if len(groups) != 1:
            raise ToolInputError(
                "example result type is required when the frozen group is ambiguous"
            )
        group = groups[0]
    else:
        selected_group = next(
            (item for item in groups if item.result_type == requested_type), None
        )
        if selected_group is None:
            raise ToolInputError("example result type is absent from this frozen run")
        group = selected_group
    ranked_examples = sorted(
        group.examples,
        key=lambda item: (-item.score, item.document.document_id),
    )
    return {
        "result_type": group.result_type,
        "reason": group.selection_reason,
        "examples": [
            {
                "document": example.document.model_dump(mode="json"),
                "score": example.score,
                "source": _clip(example.source_text, 2000),
                "accepted_output": _clip(
                    json.dumps(
                        example.accepted_output, ensure_ascii=False, sort_keys=True
                    ),
                    3000,
                ),
                "explanation": _clip(example.explanation or "", 1000),
            }
            for example in ranked_examples[:limit]
        ],
        "omitted": max(0, len(ranked_examples) - limit),
    }


def ontology_axioms(
    iri: str, snapshot: str, ontology: FrozenOntology
) -> dict[str, Any]:
    selected = ontology.select(iris=(iri,), max_characters=12_000)
    return {
        "iri": iri,
        "snapshot_sha256": snapshot,
        "format": "nt",
        "content": selected.content,
        "total_triples": selected.total_triples,
        "omitted_triples": selected.omitted_triples,
    }


def execute_request_tool(
    name: str,
    arguments: Mapping[str, Any],
    context: RequestToolContext,
) -> dict[str, Any]:
    """Return stable JSON data; callers handle tool transport and budget policy."""
    if name not in context.enabled_tools or name not in _TOOLS:
        raise ToolInputError("request tool is unavailable in this stage")
    if name == "corpus_search":
        raise ToolContextError("corpus search requires the injected server adapter")
    if not isinstance(arguments, Mapping):
        raise ToolInputError("request tool arguments must be an object")
    _, required, _ = _TOOLS[name]
    if name == "similar_examples":
        return _similar_examples(arguments, context)
    value, limit = _args(
        arguments,
        required,
        limit=name
        in {
            "guideline_lookup",
            "term_neighbors",
            "term_search",
            "term_contracts",
        },
    )
    if name == "guideline_lookup":
        assert value is not None
        return guideline_lookup(value, limit, context.guidelines, _clip, 1000)
    if name == "term_axioms":
        assert value is not None
        _term(context, value)
        assert context.ontology is not None
        return ontology_axioms(value, context.snapshot_sha256, context.ontology)
    if name == "term_details":
        assert value is not None
        term = _term(context, value)
        assert context.index is not None
        relations = context.index.relations.get(value, ())
        return {
            "iri": value,
            "label": term.label,
            "kind": term.kind,
            "module_id": term.module_id,
            "owned": term.owned,
            "definition": _clip(term.definition or "", 4000),
            "examples": [_clip(example, 1000) for example in term.examples[:5]],
            "examples_omitted": max(0, len(term.examples) - 5),
            "relations": [
                {"predicate": predicate, "target_iri": target}
                for target, predicate in relations[:20]
            ],
            "relations_omitted": max(0, len(relations) - 20),
        }
    if name == "term_neighbors":
        assert value is not None
        _term(context, value)
        assert context.index is not None
        neighbors = context.index.neighbors.get(value, ())
        return {
            "iri": value,
            "neighbors": [
                {
                    "iri": target,
                    "label": context.index.terms[target].label,
                    "predicate": predicate,
                }
                for target, predicate in neighbors[:limit]
            ],
            "omitted": max(0, len(neighbors) - limit),
        }
    if name == "term_search":
        assert value is not None
        assert context.index is not None
        ranked = rank_terms(context.index, value)
        return {
            "query": value,
            "terms": [
                {
                    "iri": item.term.iri,
                    "label": item.term.label,
                    "kind": item.term.kind,
                    "reason": item.reason,
                }
                for item in ranked[:limit]
            ],
            "omitted": max(0, len(ranked) - limit),
        }
    if name == "term_contracts":
        assert value is not None
        _term(context, value)
        cqs = context.cqs_by_term.get(value, ())
        shapes = context.shapes_by_term.get(value, ())
        return {
            "iri": value,
            "cqs": [
                {
                    "id": cq.cq_id,
                    "question": _clip(cq.question, 1000),
                    "revision": cq.revision,
                    "reviewed": cq.reviewed_revision is not None,
                }
                for cq in cqs[:limit]
            ],
            "cqs_omitted": max(0, len(cqs) - limit),
            "shapes": [_clip(shape, 2000) for shape in shapes[:limit]],
            "shapes_omitted": max(0, len(shapes) - limit),
        }
    assert name == "source_reference" and value is not None
    source_id = context.resolved_references.get(value, value)
    source = next(
        (item for item in context.sources if item.source_id == source_id), None
    )
    if source is None:
        raise ToolInputError("reference is not among prepared authorized sources")
    return {
        "source_id": source.source_id,
        "document": source.document.model_dump(mode="json"),
        "text": _clip(source.text, 6000),
        "segments": [
            {"id": segment.segment_id, "start": segment.start, "end": segment.end}
            for segment in source.segments[:20]
        ],
        "segments_omitted": max(0, len(source.segments) - 20),
    }
