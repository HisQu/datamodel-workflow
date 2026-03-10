from __future__ import annotations

import os
import re
from collections import defaultdict
from typing import Any, Optional

from rdflib import Graph
from rdflib.namespace import OWL, RDF, RDFS


CONTEXT_MODE_RAG = "rag"
CONTEXT_MODE_FULL_ONTOLOGY = "full_ontology"
DEFAULT_FULL_ONTOLOGY_THRESHOLD_TOKENS = 250_000
DEFAULT_OPA_FULL_ONTOLOGY_MAX_CHARS = 2_000_000
OPA_FULL_ONTOLOGY_CHAR_HEADROOM = 50_000

MODEL_CONTEXT_WINDOWS = {
    "gpt-4o": 128_000,
    "o3-mini": 200_000,
    "gemini-2.5-flash": 1_048_576,
    "gemini-2.5-pro": 1_048_576,
    "gemini-3.0-flash": 1_048_576,
}

try:
    OPA_FULL_ONTOLOGY_MAX_CHARS = int(
        os.getenv("OPA_FULL_ONTOLOGY_MAX_CHARS", str(DEFAULT_OPA_FULL_ONTOLOGY_MAX_CHARS))
    )
except ValueError:
    OPA_FULL_ONTOLOGY_MAX_CHARS = DEFAULT_OPA_FULL_ONTOLOGY_MAX_CHARS

if OPA_FULL_ONTOLOGY_MAX_CHARS <= 0:
    OPA_FULL_ONTOLOGY_MAX_CHARS = DEFAULT_OPA_FULL_ONTOLOGY_MAX_CHARS


def merge_ontologies(base_ttl: str, snippet_ttl: str) -> tuple[str, dict]:
    return base_ttl, {"merged": False, "reason": "noop stub"}


def _term_label(term, primary_graph: Graph, fallback_graph: Graph) -> str:
    for graph in (primary_graph, fallback_graph):
        try:
            return graph.qname(term)
        except Exception:
            continue
    return str(term)


_TURTLE_AT_PREFIX_PATTERN = re.compile(
    r"^\s*@prefix\s+([^:\s]*)\s*:\s*<([^>]+)>\s*\.\s*$",
    re.IGNORECASE,
)
_TURTLE_PREFIX_PATTERN = re.compile(
    r"^\s*prefix\s+([^:\s]*)\s*:\s*<([^>]+)>\s*$",
    re.IGNORECASE,
)
_TURTLE_FENCE_PATTERN = re.compile(
    r"```(?:ttl|turtle)?\s*(.*?)```",
    re.IGNORECASE | re.DOTALL,
)
_USES_DEFAULT_PREFIX_PATTERN = re.compile(
    r"(^|[\s\(\[\{;,]):[A-Za-z_][\w\-]*",
    re.IGNORECASE,
)

_COMMON_FALLBACK_PREFIXES = {
    "owl": "http://www.w3.org/2002/07/owl#",
    "rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
    "rdfs": "http://www.w3.org/2000/01/rdf-schema#",
    "xsd": "http://www.w3.org/2001/XMLSchema#",
}
_STANDARD_PREFIXES = {"", "owl", "rdf", "rdfs", "xsd", "xml"}
_DEFAULT_ONTOLOGY_PREFIX_FALLBACK = "http://hisqu.de/rg_ontology/ontology/"


def _extract_turtle_prefixes(ttl_content: str) -> dict[str, str]:
    prefixes: dict[str, str] = {}
    for raw_line in (ttl_content or "").splitlines():
        line = raw_line.strip()
        if not line:
            continue

        match = _TURTLE_AT_PREFIX_PATTERN.match(line)
        if match:
            prefix_name = (match.group(1) or "").strip()
            iri = match.group(2).strip()
            prefixes[prefix_name] = iri
            continue

        match = _TURTLE_PREFIX_PATTERN.match(line)
        if match:
            prefix_name = (match.group(1) or "").strip()
            iri = match.group(2).strip()
            prefixes[prefix_name] = iri

    return prefixes


def _format_prefix_declaration(prefix_name: str, iri: str) -> str:
    if prefix_name:
        return f"@prefix {prefix_name}: <{iri}> ."
    return f"@prefix : <{iri}> ."


def _prepend_prefixes(ttl_content: str, prefixes: dict[str, str]) -> str:
    if not prefixes:
        return ttl_content
    prefix_lines = [
        _format_prefix_declaration(prefix_name, prefixes[prefix_name])
        for prefix_name in sorted(prefixes.keys(), key=lambda name: (name != "", name))
    ]
    prefix_block = "\n".join(prefix_lines)
    return f"{prefix_block}\n\n{ttl_content}"


def _infer_default_prefix_iri(base_prefixes: dict[str, str]) -> str:
    for prefix_name in sorted(base_prefixes.keys()):
        if prefix_name in _STANDARD_PREFIXES:
            continue
        iri = base_prefixes[prefix_name]
        if iri:
            return iri
    return _DEFAULT_ONTOLOGY_PREFIX_FALLBACK


def _infer_required_prefixes(
    candidate_ttl: str,
    *,
    known_prefixes: dict[str, str],
    default_prefix_iri: str,
) -> dict[str, str]:
    required: dict[str, str] = {}
    if _USES_DEFAULT_PREFIX_PATTERN.search(candidate_ttl) and "" not in known_prefixes:
        required[""] = default_prefix_iri

    for prefix_name, prefix_iri in _COMMON_FALLBACK_PREFIXES.items():
        if prefix_name in known_prefixes:
            continue
        if re.search(rf"\b{re.escape(prefix_name)}:[A-Za-z_][\w\-]*", candidate_ttl):
            required[prefix_name] = prefix_iri

    return required


def _normalize_candidate_tbox(candidate_ttl: str) -> str:
    stripped = (candidate_ttl or "").strip()
    if not stripped:
        return stripped

    fence_match = _TURTLE_FENCE_PATTERN.search(stripped)
    if fence_match and fence_match.group(1).strip():
        return fence_match.group(1).strip()

    return stripped


def _augment_candidate_tbox_with_base_prefixes(candidate_ttl: str, base_ttl: str) -> str:
    candidate_ttl = _normalize_candidate_tbox(candidate_ttl)
    base_prefixes = _extract_turtle_prefixes(base_ttl)
    candidate_prefixes = _extract_turtle_prefixes(candidate_ttl)
    effective_prefixes = dict(candidate_prefixes)

    missing_prefixes = {
        prefix_name: iri
        for prefix_name, iri in base_prefixes.items()
        if prefix_name not in candidate_prefixes
    }
    effective_prefixes.update(missing_prefixes)

    inferred_prefixes = _infer_required_prefixes(
        candidate_ttl,
        known_prefixes=effective_prefixes,
        default_prefix_iri=_infer_default_prefix_iri(base_prefixes),
    )
    missing_prefixes.update(
        {
            prefix_name: iri
            for prefix_name, iri in inferred_prefixes.items()
            if prefix_name not in effective_prefixes
        }
    )

    return _prepend_prefixes(candidate_ttl, missing_prefixes)


def _parse_turtle_or_raise(ttl_content: str, label: str) -> Graph:
    if not ttl_content or not ttl_content.strip():
        raise ValueError(f"{label} is empty.")
    graph = Graph()
    try:
        graph.parse(data=ttl_content, format="turtle")
    except Exception as exc:
        raise ValueError(f"Invalid {label} Turtle content: {exc}") from exc
    return graph


def _estimate_token_count(text: str) -> int:
    if not text:
        return 0
    return max(1, len(text) // 4)


def _current_opa_full_ontology_max_chars() -> int:
    raw = os.getenv("OPA_FULL_ONTOLOGY_MAX_CHARS", str(OPA_FULL_ONTOLOGY_MAX_CHARS))
    try:
        value = int(raw)
    except ValueError:
        value = OPA_FULL_ONTOLOGY_MAX_CHARS
    if value <= 0:
        value = OPA_FULL_ONTOLOGY_MAX_CHARS
    return value


def _ensure_opa_full_ontology_char_limit(
    *,
    requested_context_mode: str,
    ontology_chars: int,
) -> dict[str, Any]:
    limit_before = _current_opa_full_ontology_max_chars()
    limit_after = limit_before
    auto_raised = False

    if (
        requested_context_mode == CONTEXT_MODE_FULL_ONTOLOGY
        and ontology_chars > limit_before
    ):
        limit_after = ontology_chars + OPA_FULL_ONTOLOGY_CHAR_HEADROOM
        os.environ["OPA_FULL_ONTOLOGY_MAX_CHARS"] = str(limit_after)
        auto_raised = True

    warning = (
        "Full ontology context was explicitly selected. OPA_FULL_ONTOLOGY_MAX_CHARS "
        f"was auto-raised from {limit_before} to {limit_after} chars for this run."
        if auto_raised
        else None
    )

    return {
        "limit_before": limit_before,
        "limit_after": limit_after,
        "auto_raised": auto_raised,
        "warning": warning,
    }


def _get_model_context_window_info(model_name: str) -> tuple[Optional[int], str]:
    context_window_tokens = MODEL_CONTEXT_WINDOWS.get((model_name or "").strip().lower())
    if context_window_tokens is None:
        return None, "unknown"
    return context_window_tokens, "assumed"


def _resolve_context_mode_policy(
    *,
    requested_context_mode: str,
    model_name: str,
    ttl_content: str,
    context_window_override: Optional[int] = None,
) -> dict[str, Any]:
    normalized_requested = (
        CONTEXT_MODE_FULL_ONTOLOGY
        if requested_context_mode == CONTEXT_MODE_FULL_ONTOLOGY
        else CONTEXT_MODE_RAG
    )
    if context_window_override is not None:
        context_window_tokens = context_window_override
        context_window_source = "assumed"
    else:
        context_window_tokens, context_window_source = _get_model_context_window_info(
            model_name
        )
    threshold_tokens = (
        int(context_window_tokens * 0.5)
        if context_window_tokens and context_window_tokens > 0
        else DEFAULT_FULL_ONTOLOGY_THRESHOLD_TOKENS
    )
    estimated_ontology_tokens = _estimate_token_count(ttl_content)
    can_use_full_ontology = estimated_ontology_tokens <= threshold_tokens

    effective_context_mode = normalized_requested
    token_count_source = "estimated"
    context_exceeded = bool(
        context_window_tokens and estimated_ontology_tokens > context_window_tokens
    )
    has_exact_context_window = context_window_source == "exact"
    has_exact_token_count = token_count_source == "exact"
    show_overflow_warning = bool(
        has_exact_context_window and has_exact_token_count and context_exceeded
    )
    overflow_warning_message = (
        "Model context window is exceeded with full ontology context."
        if show_overflow_warning
        else None
    )

    return {
        "requested_context_mode": normalized_requested,
        "effective_context_mode": effective_context_mode,
        "context_window_tokens": context_window_tokens,
        "context_window_source": context_window_source,
        "token_count_source": token_count_source,
        "threshold_tokens": threshold_tokens,
        "estimated_ontology_tokens": estimated_ontology_tokens,
        "can_use_full_ontology": can_use_full_ontology,
        "context_exceeded": context_exceeded,
        "show_overflow_warning": show_overflow_warning,
        "overflow_warning_message": overflow_warning_message,
    }


def _extract_class_property_map(graph: Graph) -> tuple[set, dict]:
    class_types = (OWL.Class, RDFS.Class)
    property_types = (
        RDF.Property,
        OWL.ObjectProperty,
        OWL.DatatypeProperty,
        OWL.AnnotationProperty,
        OWL.FunctionalProperty,
        OWL.TransitiveProperty,
        OWL.SymmetricProperty,
        OWL.AsymmetricProperty,
        OWL.InverseFunctionalProperty,
        OWL.ReflexiveProperty,
        OWL.IrreflexiveProperty,
    )

    classes = set()
    class_properties: dict = defaultdict(set)

    for class_type in class_types:
        for class_node in graph.subjects(RDF.type, class_type):
            classes.add(class_node)

    for property_type in property_types:
        for prop_node in graph.subjects(RDF.type, property_type):
            for domain_node in graph.objects(prop_node, RDFS.domain):
                if domain_node in classes:
                    class_properties[domain_node].add(prop_node)

    return classes, class_properties


def _build_tbox_diff(base_ttl: str, candidate_ttl: str) -> dict:
    if not candidate_ttl or not candidate_ttl.strip():
        raise ValueError("candidate tbox is empty.")
    candidate_ttl = _augment_candidate_tbox_with_base_prefixes(candidate_ttl, base_ttl)
    base_graph = _parse_turtle_or_raise(base_ttl, "base ontology")
    candidate_graph = _parse_turtle_or_raise(candidate_ttl, "candidate tbox")

    base_classes, base_class_props = _extract_class_property_map(base_graph)
    candidate_classes, candidate_class_props = _extract_class_property_map(candidate_graph)

    classes_payload = []
    summary = {
        "new_classes": 0,
        "existing_classes": 0,
        "changed_classes": 0,
        "new_properties": 0,
        "existing_properties": 0,
        "removed_properties": 0,
    }

    for class_node in sorted(
        candidate_classes,
        key=lambda value: _term_label(value, candidate_graph, base_graph),
    ):
        in_base = class_node in base_classes
        candidate_props = candidate_class_props.get(class_node, set())
        base_props = base_class_props.get(class_node, set())

        new_props = candidate_props - base_props
        existing_props = candidate_props & base_props
        removed_props = base_props - candidate_props if in_base else set()

        if not in_base:
            class_status = "new"
            summary["new_classes"] += 1
        elif new_props or removed_props:
            class_status = "changed"
            summary["changed_classes"] += 1
        else:
            class_status = "existing"
            summary["existing_classes"] += 1

        properties_payload = []

        for prop_node in sorted(
            candidate_props,
            key=lambda value: _term_label(value, candidate_graph, base_graph),
        ):
            if prop_node in new_props:
                prop_status = "new"
                summary["new_properties"] += 1
            else:
                prop_status = "existing"
                summary["existing_properties"] += 1

            properties_payload.append(
                {
                    "property_iri": str(prop_node),
                    "property_label": _term_label(prop_node, candidate_graph, base_graph),
                    "status": prop_status,
                }
            )

        for prop_node in sorted(
            removed_props,
            key=lambda value: _term_label(value, base_graph, candidate_graph),
        ):
            summary["removed_properties"] += 1
            properties_payload.append(
                {
                    "property_iri": str(prop_node),
                    "property_label": _term_label(prop_node, base_graph, candidate_graph),
                    "status": "removed",
                }
            )

        classes_payload.append(
            {
                "class_iri": str(class_node),
                "class_label": _term_label(class_node, candidate_graph, base_graph),
                "status": class_status,
                "properties": properties_payload,
            }
        )

    return {
        "classes": classes_payload,
        "summary": summary,
    }
