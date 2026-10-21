"""Every MCP tool describes its recorded call in both Thread languages."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.api.mcp.tool_framework import McpTool
from dmw.api.mcp.tools.corpus import ReadSourceText
from dmw.api.mcp.tools.registry import MCP_TOOLS

if TYPE_CHECKING:
    from pydantic import JsonValue


IRI = "https://example.org/Harbour"
ITEM = "11111111-1111-4111-8111-111111111111"
HEAD = "a" * 40
REFERENCE = f"{ITEM}@{HEAD}"
ENTRY = f"{ITEM}#3"

SEARCH_ARGUMENTS: dict[str, JsonValue] = {
    "query": "harbour",
    "vocabularies": [],
    "kinds": [],
    "offset": 0,
    "limit": 10,
    "token_budget": 1500,
}

# Only fictional recorded metadata, with the same keys as each tool's ToolResult.
CALLS: dict[str, tuple[dict[str, JsonValue], dict[str, JsonValue]]] = {
    "read_source_text": (
        {"reference": "harbour-guide", "offset": 0, "max_characters": 1000},
        {"characters": 850, "truncated": False},
    ),
    "search_corpus": ({"query": "harbour", "segment_type": None}, {"hits": 2}),
    "search_ontology_terms": ({"query": "harbour"}, {"terms": 2}),
    "read_ontology_slice": (
        {"iris": [IRI], "depth": 1, "format": "term_cards"},
        {"triples": 12, "truncated": False},
    ),
    "read_term_cards": (
        {"iris": [IRI], "annotation_properties": []},
        {"cards": 1, "unknown": 0},
    ),
    "find_term_usage": ({"iri": IRI}, {"properties": 2, "subclasses": 1, "items": 3}),
    "read_competency_questions": ({"tags": [], "query": None}, {"questions": 2}),
    "search_reference_vocabularies": (SEARCH_ARGUMENTS, {"matches": 3, "cards": 2}),
    "read_reference_concept": ({"iri": IRI, "vocabulary": None}, {"found": True}),
    "search_dmw_vocabulary": (SEARCH_ARGUMENTS, {"matches": 3, "cards": 2}),
    "read_dmw_term": ({"iri": "https://example.org/dmw/Step"}, {"found": True}),
    "search_threads": ({"query": "harbour", "offset": 0}, {"hits": 2}),
    "read_thread_entries": ({"entry": ENTRY, "before": 1, "after": 1}, {"entries": 3}),
    "search_memories": ({"query": "harbour", "limit": 10}, {"hits": 2}),
    "read_memories": ({"memory_ids": [ITEM]}, {"memories": 1}),
    "save_memory": (
        {"title": None, "scope": "personal", "sources": [ENTRY], "replaces": None},
        {"memory_id": ITEM, "state": "proposed"},
    ),
    "list_skills": ({}, {"skills": 2}),
    "read_skill": ({"name": "harbour-review"}, {"digest": HEAD, "files": 2}),
    "read_skill_file": (
        {"name": "harbour-review", "path": "references/guide.md"},
        {"characters": 250},
    ),
    "list_process_items": ({"kinds": ["skill"], "text": None}, {"items": 2}),
    "find_process_items": ({"query": "harbour", "kinds": None, "limit": 10}, {"items": 2}),
    "item_usages": ({"ref": REFERENCE}, {"usages": 2}),
    "read_process_graph": ({"about": None}, {"triples": 12}),
    "read_process_item": ({"item": REFERENCE}, {"kind": "skill"}),
    "validate_definition": ({"kind": "skill"}, {"problems": 0}),
    "propose_change_set": (
        {
            "title": "Harbour vocabulary",
            "change_set_id": None,
            "expected_head": None,
            "edits": [{"kind": "skill", "operation": "create", "item_id": ITEM, "based_on": None}],
        },
        {"change_set_id": ITEM, "head": HEAD, "items": 1},
    ),
    "run_checks": ({"change_set_id": ITEM}, {"status": "passed"}),
    "read_change_set": (
        {
            "change_set_id": ITEM,
            "offset": 0,
            "limit": 20,
            "triples_per_unit": 3,
            "token_budget": 2000,
        },
        {"state": "open", "head": HEAD, "units": 2, "total_units": 2},
    ),
    "resubmit_change_set": (
        {"change_set_id": ITEM, "reason": "Corrected the fictional skill definition."},
        {"state": "open", "head": HEAD},
    ),
    "submit_annotations": (
        {"count": 2, "document": None},
        {"accepted": 2, "output_entry": 4},
    ),
    "submit_instance_data": (
        {"count": 2, "document": None},
        {"accepted": 2, "triples": 4, "output_entry": 4},
    ),
    "propose_term_candidates": (
        {"change_set_id": ITEM, "head": HEAD, "candidates": 2, "tool_run_entry": None},
        {"proposed": 2},
    ),
}


def test_every_tool_declares_a_call_line() -> None:
    assert set(CALLS) == set(MCP_TOOLS)
    for tool in MCP_TOOLS.values():
        assert tool.call_line is not None or type(tool).summarize is not McpTool.summarize


@pytest.mark.parametrize("name", CALLS)
def test_recorded_call_has_both_languages(name: str) -> None:
    arguments, summary = CALLS[name]
    line = MCP_TOOLS[name].summarize(arguments, summary)
    assert line is not None
    for text in (line.en, line.de):
        assert text
        assert "{" not in text
        assert "→" in text
        assert "\n" not in text
        assert len(text) <= 300


@pytest.mark.parametrize("name", CALLS)
def test_missing_recorded_fields_fall_back_to_generic_line(name: str) -> None:
    assert MCP_TOOLS[name].summarize({}, {}) is None


def test_tool_without_a_line_falls_back_to_generic_line() -> None:
    # A local subclass leaves the registry and the shared tool class unchanged.
    class UnlabelledSourceRead(ReadSourceText):
        call_line = None

    arguments, summary = CALLS["read_source_text"]
    assert UnlabelledSourceRead().summarize(arguments, summary) is None


@pytest.mark.parametrize("name", ["read_reference_concept", "read_dmw_term"])
@pytest.mark.parametrize("found", [True, False])
def test_vocabulary_lookup_says_whether_it_found_the_term(name: str, *, found: bool) -> None:
    line = MCP_TOOLS[name].summarize({"iri": IRI}, {"found": found})
    assert line is not None
    assert line.en.endswith("→ found" if found else "→ not found")
    assert line.de.endswith("→ gefunden" if found else "→ nicht gefunden")
    assert MCP_TOOLS[name].summarize({}, {"found": found}) is None


@pytest.mark.parametrize("title", [None, "Fictional private title"])
def test_personal_memory_title_never_appears(title: str | None) -> None:
    arguments, summary = CALLS["save_memory"]
    line = MCP_TOOLS["save_memory"].summarize({**arguments, "title": title}, summary)
    assert line is not None
    assert line.en == "Saved a memory → proposed"
    assert line.de == "Erinnerung gespeichert → proposed"


def test_project_memory_uses_its_recorded_title() -> None:
    line = MCP_TOOLS["save_memory"].summarize(
        {"title": "Harbour rules", "scope": "project"}, {"state": "active"}
    )
    assert line is not None
    assert line.en == 'Saved memory "Harbour rules" → active'
    assert line.de == "Erinnerung „Harbour rules“ gespeichert → active"


@pytest.mark.parametrize("name", CALLS)
def test_long_recorded_values_stay_within_the_line_limit(name: str) -> None:
    arguments, summary = CALLS[name]
    long_arguments = {
        key: "x" * 500 if isinstance(value, str) and key != "scope" else value
        for key, value in arguments.items()
    }
    line = MCP_TOOLS[name].summarize(long_arguments, summary)
    assert line is not None
    assert len(line.en) <= 300
    assert len(line.de) <= 300
