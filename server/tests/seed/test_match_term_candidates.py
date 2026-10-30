"""Spec: TR-B1b-01, 29 Oct: "Find term candidates" runs on a historian's own PC. The tool reads
each reference vocabulary's Turtle as DMW sent it by reference (`reference_vocabularies@1`),
as ordered parts of one artifact version joined in unit order, matched to the settings by
artifact ID; it reads no workspace,
and a settings entry DMW sent no Turtle for stops the run with that name. Older settings that
still carry `path` and `sha256` stay valid. The scorer is a stand-in; the reading is the
tool's own. Fictional taxonomy only."""

from __future__ import annotations

import hashlib
import sys
import types
from pathlib import Path
from typing import Final

import pytest

TOOL: Final = (
    Path(__file__).resolve().parents[2] / "seed/library/items/tools/match-term-candidates.py"
)
TAXONOMY_ID: Final = "01a1838a-0000-7000-8000-00000000aaaa"
UNIT: Final = f"{TAXONOMY_ID}@{'a' * 40}"
TAXONOMY: Final = """@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
<https://fictional.example/tax#Scribe> a owl:Class ; rdfs:label "Scribe"@en ;
    <https://fictional.example/tax#form> "scriptor"@la .
"""
DIGEST: Final = hashlib.sha256(TAXONOMY.encode()).hexdigest()
TRIGGER: Final = "https://fictional.example/tax#form"


@pytest.fixture
def tool(monkeypatch: pytest.MonkeyPatch) -> tuple[types.ModuleType, dict[str, object]]:
    """The tool's module, with stand-ins for the connector's SDK and for RapidFuzz."""
    seen: dict[str, object] = {}
    sdk = types.ModuleType("dmw_tool_sdk")
    sdk.read_request = lambda: seen["request"]  # type: ignore[attr-defined]
    sdk.write_result = lambda outputs: seen.setdefault("result", outputs)  # type: ignore[attr-defined]
    rapidfuzz = types.ModuleType("rapidfuzz")
    fuzz = types.ModuleType("rapidfuzz.fuzz")
    fuzz.WRatio = lambda first, second: 100.0 if first == second else 0.0  # type: ignore[attr-defined]
    rapidfuzz.fuzz = fuzz  # type: ignore[attr-defined]
    for name, stand_in in (
        ("dmw_tool_sdk", sdk),
        ("rapidfuzz", rapidfuzz),
        ("rapidfuzz.fuzz", fuzz),
    ):
        monkeypatch.setitem(sys.modules, name, stand_in)
    # Compiled from its source, so no bytecode lands beside the seed's items.
    module = types.ModuleType("match_term_candidates")
    exec(compile(TOOL.read_bytes(), str(TOOL), "exec"), module.__dict__)  # noqa: S102 - the reviewed tool
    return module, seen


def _artifact(content: dict[str, object]) -> dict[str, object]:
    return {
        "ref": "fictional@1",
        "kind": "artifact",
        "content": {"kind": "artifact", "content": content},
    }


def _request(vocabulary: dict[str, object], units: list[dict[str, object]]) -> dict[str, object]:
    return {
        "inputs": {
            "annotations": {"annotations": [{"quote": "scriptor", "label": "Office", "note": ""}]},
            "properties": _artifact({"roles": {"trigger": [TRIGGER], "example": [], "note": []}}),
            "references": _artifact({"vocabularies": [vocabulary]}),
            "terms": [],
            "vocabularies": units,
        },
        "parameters": {"shortlist": True},
        "workspace": None,
    }


def _units() -> list[dict[str, object]]:
    """The taxonomy as two parts, sent out of order; the tool joins them in unit order."""
    cut = TAXONOMY.index("<https")
    return [
        {"unit": f"{UNIT}#part-{number:04d}", "text": text, "text_sha256": "sha256:" + "b" * 64}
        for number, text in ((2, TAXONOMY[cut:]), (1, TAXONOMY[:cut]))
    ]


@pytest.mark.parametrize(
    "retired",
    [{}, {"path": "rg/taxonomy.ttl", "sha256": "c" * 64}],
    ids=["settings without path", "older settings"],
)
def test_the_vocabulary_comes_by_reference_and_no_workspace_is_read(
    tool: tuple[types.ModuleType, dict[str, object]], retired: dict[str, str]
) -> None:
    module, seen = tool
    seen["request"] = _request({"name": "Taxonomy", "artifact": TAXONOMY_ID, **retired}, _units())

    module.main()

    candidates = seen["result"]["candidates"]  # type: ignore[index]
    assert "https://fictional.example/tax#Scribe" in candidates
    assert f"- Taxonomy — artifact version: {UNIT}; Turtle sha256:{DIGEST}." in candidates
    assert "path" not in candidates.split("## Quote")[0]


def test_a_vocabulary_dmw_sent_no_turtle_for_stops_the_run_with_its_name(
    tool: tuple[types.ModuleType, dict[str, object]],
) -> None:
    module, seen = tool
    seen["request"] = _request({"name": "Taxonomy", "artifact": TAXONOMY_ID}, [])

    with pytest.raises(
        ValueError, match="DMW sent no Turtle for the reference vocabulary Taxonomy"
    ):
        module.main()


def test_only_a_quote_that_holds_the_whole_trigger_scores_a_full_match(
    tool: tuple[types.ModuleType, dict[str, object]],
) -> None:
    """Spec: TR2-A-08: a bare quote that is one word of a longer trigger is partial evidence."""
    module, _ = tool

    def record(trigger: str) -> dict[str, object]:
        return {
            "iri": f"https://fictional.example/tax#{trigger}",
            "forms": [trigger],
            "triggers": [trigger],
            "parents": [],
            "definition": "",
            "reference": "Taxonomy",
        }

    ending, starting = record("Valdorie dux"), record("dux Fictionae")

    assert [(row[0], row[4]) for row in module.rank("dux", [ending, starting])] == [
        (95, "trigger prefix"),
        (90, "part of a trigger"),
    ]
    assert module.rank("Valdorie dux", [ending])[0][0] == 100
