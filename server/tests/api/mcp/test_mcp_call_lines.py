"""Every MCP tool describes its recorded call in both Thread languages."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import TYPE_CHECKING, cast
from unittest.mock import AsyncMock

import pytest

from dmw.api.mcp.tool_framework import McpTool
from dmw.api.mcp.tools.corpus import ReadSourceText
from dmw.api.mcp.tools.outputs import RunChecks, RunChecksInput
from dmw.api.mcp.tools.registry import MCP_TOOLS
from dmw.content.public.project import CheckRun, CheckRunId
from dmw.kernel.checks import CheckKind, CheckReport, CheckResult, CheckStatus
from dmw.kernel.ids import ChangeSetId
from dmw.kernel.refs import CollectionVersionRef

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.api.mcp.tool_framework import ToolContext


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
        {"name": "Harbour guide", "characters": 850, "truncated": False},
    ),
    "search_corpus": ({"query": "harbour", "segment_type": None}, {"hits": 2}),
    "search_ontology_terms": ({"query": "harbour"}, {"terms": 2}),
    "read_ontology_slice": (
        {
            "iris": [IRI],
            "depth": 1,
            "format": "term_cards",
            "relations": [],
            "direction": "both",
            "connect": False,
        },
        {"triples": 12, "truncated": False},
    ),
    "select_ontology_slice": ({"text": "a harbour master", "iris": []}, {"terms": 7}),
    "read_term_cards": (
        {"iris": [IRI], "annotation_properties": []},
        {"cards": 1, "unknown": 0},
    ),
    "find_term_usage": ({"iri": IRI}, {"properties": 2, "subclasses": 1, "items": 3}),
    "list_ontology_modules": ({}, {"modules": 3}),
    "read_competency_questions": ({"tags": [], "query": None}, {"questions": 2}),
    "search_reference_vocabularies": (SEARCH_ARGUMENTS, {"matches": 3, "cards": 2}),
    "read_reference_concept": ({"iri": IRI, "vocabulary": None}, {"found": True}),
    "search_dmw_vocabulary": (SEARCH_ARGUMENTS, {"matches": 3, "cards": 2}),
    "read_dmw_term": ({"iri": "https://example.org/dmw/Step"}, {"found": True}),
    "read_data_type": (
        {"iri": "https://example.org/fictional#AnnualReport", "limit": 20},
        {"found": True, "status": "usable", "filled_inputs": 2, "giving_outputs": 0},
    ),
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
    "item_usages": ({"ref": REFERENCE}, {"name": "Harbour skill", "usages": 2}),
    "read_process_graph": ({"about": None}, {"triples": 12}),
    "read_process_item": ({"item": REFERENCE}, {"name": "Harbour skill", "kind": "skill"}),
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
    "run_tool": (
        {"tool": REFERENCE, "parameters": {}, "inputs": {"units": "sha256-jcs:" + "0" * 64}},
        {"tool_name": "expand_abbreviations", "turn_id": ITEM, "finished_entry": 4, "outputs": 1},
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
    "check_instance_data": (
        {"document": None, "draft_sha256": "sha256:" + "b" * 64, "statements": 2},
        {"problems": 1, "coverage": {"statements": 2, "triples": 4}},
    ),
    "submit_instance_data": (
        {"document": None, "draft_sha256": "sha256:" + "b" * 64, "statements": 2},
        {"accepted": 2, "triples": 4, "output_entry": 4},
    ),
    "propose_term_candidates": (
        {"change_set_id": ITEM, "head": HEAD, "candidates": 2, "tool_run_entry": None},
        {"proposed": 2},
    ),
    "correct_reviewed_result": ({"messages": [8]}, {"review_entry": 7, "messages": [8]}),
    "read_result_part": (
        {"result": "a" * 32, "part": 2},
        {"tool": "read_process_item", "part": 2, "parts": 3},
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


@pytest.mark.parametrize("name", ["read_reference_concept", "read_dmw_term", "read_data_type"])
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
    assert line.de == "Erinnerung gespeichert → vorgeschlagen"


def test_a_proposal_that_changes_nothing_says_so() -> None:
    # Nothing was proposed, so the line names no items: people read it in the Thread.
    arguments, summary = CALLS["propose_change_set"]
    unchanged = {**summary, "outcome": "nothing_to_change", "change_set_id": None, "items": 0}
    line = MCP_TOOLS["propose_change_set"].summarize(arguments, unchanged)
    assert line is not None
    assert line.en == 'Change set "Harbour vocabulary" → nothing to change, none proposed'
    assert line.de == "Änderungssatz „Harbour vocabulary“ → nichts zu ändern, keiner vorgeschlagen"
    proposed = MCP_TOOLS["propose_change_set"].summarize(
        arguments, {**summary, "outcome": "proposed"}
    )
    assert proposed is not None
    assert proposed.en.startswith('Proposed change set "Harbour vocabulary" →')


def test_a_saved_memory_never_names_its_title() -> None:
    """Every memory is its owner's (J-01 (a)): its title stays out of the Thread, also from
    a call recorded when it was a project memory."""
    line = MCP_TOOLS["save_memory"].summarize(
        {"title": "Harbour rules", "scope": "project"}, {"state": "active"}
    )
    assert line is not None
    assert line.en == "Saved a memory → active"
    assert line.de == "Erinnerung gespeichert → aktiv"


@pytest.mark.parametrize("count", [0, 1, 12])
@pytest.mark.parametrize(
    ("tool", "field", "en", "de"),
    [
        ("search_corpus", "hits", ("passage", "passages"), ("Passage", "Passagen")),
        ("read_source_text", "characters", ("character", "characters"), ("Zeichen", "Zeichen")),
        ("search_ontology_terms", "terms", ("term", "terms"), ("Begriff", "Begriffe")),
        ("read_thread_entries", "entries", ("entry", "entries"), ("Eintrag", "Einträge")),
        ("read_memories", "memories", ("memory", "memories"), ("Erinnerung", "Erinnerungen")),
        ("read_skill", "files", ("file", "files"), ("Datei", "Dateien")),
        ("list_ontology_modules", "modules", ("module", "modules"), ("Modul", "Module")),
        (
            "find_term_usage",
            "properties",
            ("property", "properties"),
            ("Eigenschaft", "Eigenschaften"),
        ),
        (
            "find_term_usage",
            "subclasses",
            ("subclass", "subclasses"),
            ("Unterklasse", "Unterklassen"),
        ),
        (
            "read_term_cards",
            "unknown",
            ("unknown term", "unknown terms"),
            ("unbekannter Begriff", "unbekannte Begriffe"),
        ),
    ],
)
def test_counts_use_the_language_and_number(
    tool: str, field: str, en: tuple[str, str], de: tuple[str, str], count: int
) -> None:
    arguments, summary = CALLS[tool]
    line = MCP_TOOLS[tool].summarize(arguments, {**summary, field: count})
    assert line is not None
    form = 0 if count == 1 else 1
    assert re.search(rf"{count} {re.escape(en[form])}\b", line.en)
    assert re.search(rf"{count} {re.escape(de[form])}\b", line.de)


@pytest.mark.parametrize(
    ("tool", "field", "code", "translated"),
    [
        ("run_checks", "status", "pass", "bestanden"),
        ("run_checks", "status", "fail", "fehlgeschlagen"),
        ("run_checks", "status", "cannot_run", "nicht ausführbar"),
        ("save_memory", "state", "active", "aktiv"),
        ("save_memory", "state", "proposed", "vorgeschlagen"),
        ("read_change_set", "state", "open", "offen"),
        ("read_change_set", "state", "sent_back", "zurückgegeben"),
        ("read_change_set", "state", "merged", "zusammengeführt"),
        ("read_change_set", "state", "scrapped", "verworfen"),
    ],
)
def test_german_status_words_preserve_the_recorded_code(
    tool: str, field: str, code: str, translated: str
) -> None:
    arguments, summary = CALLS[tool]
    recorded = {**summary, field: code}
    line = MCP_TOOLS[tool].summarize(arguments, recorded)
    assert line is not None
    assert f"→ {code}" in line.en
    assert f"→ {translated}" in line.de
    assert recorded[field] == code


@pytest.mark.parametrize("tool", ["read_source_text", "read_process_item", "item_usages"])
def test_version_reads_show_the_recorded_name_instead_of_the_exact_id(tool: str) -> None:
    arguments, summary = CALLS[tool]
    exact = {key: REFERENCE for key in arguments if key in {"reference", "item", "ref"}}
    line = MCP_TOOLS[tool].summarize({**arguments, **exact}, summary)
    assert line is not None
    assert str(summary["name"]) in line.en
    assert str(summary["name"]) in line.de
    assert ITEM not in line.en + line.de
    assert HEAD not in line.en + line.de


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


@pytest.mark.parametrize(
    ("status", "counts", "en", "de"),
    [
        (
            "pass",
            {"pass": 8, "not_checked": 13},
            "8 passed · 13 not run",
            "8 bestanden · 13 nicht ausgeführt",
        ),
        (
            "cannot_run",
            {"pass": 8, "cannot_run": 13},
            "8 passed · 13 not run",
            "8 bestanden · 13 nicht ausgeführt",
        ),
        (
            "fail",
            {"pass": 8, "fail": 2, "cannot_run": 6, "not_checked": 7},
            "2 failed · 8 passed · 13 not run",
            "2 fehlgeschlagen · 8 bestanden · 13 nicht ausgeführt",
        ),
        ("pass", {"pass": 8}, "Passed", "Bestanden"),
        ("pass", {}, "0 passed", "0 bestanden"),
    ],
)
def test_run_checks_counts_have_literal_bilingual_lines(
    status: str, counts: dict[str, int], en: str, de: str
) -> None:
    summary: dict[str, JsonValue] = {"status": status, "counts": dict(counts)}
    line = RunChecks().summarize({"change_set_id": ITEM}, summary)
    assert line is not None
    assert (line.en, line.de) == (f"Ran the checks → {en}", f"Prüfungen ausgeführt → {de}")


@pytest.mark.asyncio
@pytest.mark.parametrize("process_only", [False, True])
async def test_run_checks_records_counts_from_content_and_process(*, process_only: bool) -> None:
    """P5: actual MCP execution counts every result, including process-only reports."""
    item = "11111111-1111-7111-8111-111111111111"
    reference = f"{item}@{HEAD}"
    statuses = [CheckStatus.PASSED] * 8 + [CheckStatus.NOT_CHECKED] * 13
    results = tuple(
        CheckResult(
            check_id=f"fictional-{number}",
            kind=CheckKind.COMPETENCY_QUESTION,
            status=status,
            summary="Fictional check",
            cannot_run_reason=None,
            findings=(),
            finding_count=0,
            solution_count=None,
        )
        for number, status in enumerate(statuses)
    )
    report = CheckReport("fictional", 0, None, () if process_only else results[:8])
    process = CheckReport("fictional", 0, None, results if process_only else results[8:])
    run = CheckRun(
        check_run_id=CheckRunId.parse(item),
        change_set_id=ChangeSetId.parse(item),
        version=CollectionVersionRef.parse(reference),
        ran_at=datetime(2026, 11, 5, tzinfo=UTC),
        report=report,
        process_report=process,
    )
    context = cast(
        "ToolContext",
        SimpleNamespace(
            content=SimpleNamespace(
                project_change_sets=SimpleNamespace(
                    change_set_view=AsyncMock(return_value=SimpleNamespace(project_id=ITEM)),
                    run_checks=AsyncMock(return_value=run),
                )
            ),
            loaded=SimpleNamespace(thread=SimpleNamespace(project_id=ITEM)),
        ),
    )
    tool = RunChecks()
    recorded = await tool.run(context, RunChecksInput(change_set_id=item))
    line = tool.summarize(recorded.recorded_arguments, recorded.result_summary)
    assert line is not None
    assert (line.en, line.de) == (
        "Ran the checks → 8 passed · 13 not run",
        "Prüfungen ausgeführt → 8 bestanden · 13 nicht ausgeführt",
    )
    assert recorded.result_summary == {
        "status": "pass",
        "counts": {"pass": 8, "fail": 0, "cannot_run": 0, "not_checked": 13},
    }
    assert recorded.output.model_dump(mode="json")["check_run"]["status"] == "pass"
    assert recorded.references_read == (reference,)
