"""Spec: the workflow design's "Mechanical guard" (`docs/workflow-design-proposal.md` §0;
Johannes, 2 Nov: no new code for things that already existed and were vetted). `just
check-one-owner` refuses abbreviation expansion outside the expand tool, slice selection outside
`content/ontology/slice/`, example ranking outside the embedding package's adapter, and check
ordering outside the check engine, and its message names where the code belongs. Each pair
below is a real site (today's baseline rows, or v1's code) and a clean look-alike.
"""

from __future__ import annotations

import importlib.util
import sys
from collections import Counter
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

if TYPE_CHECKING:
    from types import ModuleType

SCRIPT: Final = Path(__file__).resolve().parents[3] / "scripts" / "check_one_owner.py"
EXPAND: Final = "abbreviation-expansion"
SLICE: Final = "slice-selection"
RANK: Final = "example-ranking"
ORDER: Final = "check-order"
WHERE: Final = {
    EXPAND: "server/seed/library/items/tools/expand-abbreviations.mjs",
    SLICE: "select_ontology_slice (content/ontology/slice/)",
    RANK: "the library's rank_examples",
    ORDER: "dmw.data.checks",
}


@pytest.fixture(scope="module")
def check() -> ModuleType:
    spec = importlib.util.spec_from_file_location("check_one_owner", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("check_one_owner", module)
    spec.loader.exec_module(module)
    return module


def _write(root: Path, relative: str, text: str) -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _found(check: ModuleType, root: Path, rule: str) -> dict[tuple[str, str], list[int]]:
    return {key: lines for key, lines in check.find(root).items() if key[0] == rule}


@pytest.mark.parametrize(
    ("rule", "relative", "site", "look_alike", "line"),
    [
        (  # The Embedding package's own expansion, beside the expand tool.
            EXPAND,
            "server/seed/library/items/tools/embed-units.py",
            'arguments.append("--expand-abbreviations")\n',
            '# Not --expand-abbreviations: the expand step wrote it.\nunits = inputs["expanded"]\n',
            1,
        ),
        (  # v1's table, read to expand by v1's rule.
            EXPAND,
            "tools/ontology-slice-eval/dmw_slice_eval/harness.py",
            'pairs = [(v["Abkuerzung"], v["Ausformulierung"]) for v in data.values()]\n',
            'pairs = [(v["short"], v["long"]) for v in data.values()]\n',
            1,
        ),
        (  # The expand tool copied into another seed; its comments name the format too.
            EXPAND,
            "server/seed/processes/items/tools/expand_abbreviations.mjs",
            'const TABLE_SCHEMA = "dmw-abbreviation-table/1";\n',
            "// The table is an artifact with schema dmw-abbreviation-table/1.\n"
            "const value = 1; // dmw-abbreviation-table/1\n"
            "/*\n  dmw-abbreviation-table/1\n*/\n",
            1,
        ),
        (  # v1's expansion function, written again (legacy/deps/Embedding).
            EXPAND,
            "server/src/dmw/threads/preparation/expansion.py",
            "def resolve_text_with_abbreviations(text, table):\n    return text\n",
            '"""v1 called resolve_text_with_abbreviations here."""\n',
            1,
        ),
        (
            EXPAND,
            "frontend/src/features/threads/text/expand.ts",
            "export function expandAbbreviations(text: string): string { return text; }\n",
            "export function expandedUnits(units: string[]): string[] { return units; }\n",
            1,
        ),
        (  # haiu's selectors, which the slice adapts (CO-13).
            SLICE,
            "server/src/dmw/content/ontology/haiu_slice.py",
            "from haiu.rag_naive import pseudorag\n",
            "from dmw.content.ontology.slice.selection import select_ontology_slice\n",
            1,
        ),
        (  # A selector of its own, against one that hands the choice to the slice.
            SLICE,
            "server/src/dmw/threads/services/tool_turns/annotation_slice.py",
            "def select_slice(model, labels):\n    return [t for t in model if t in labels]\n",
            "def select_slice(index, request):\n    return select_ontology_slice(index, request)\n",
            1,
        ),
        (  # CO-3's local re-implementation.
            RANK,
            "server/seed/processes/upcoming/tools/vector_query.py",
            "import faiss\n",
            "import json\n",
            1,
        ),
        (  # Today's ranker, beside rank_examples until the old roots retire.
            RANK,
            "server/seed/library/items/tools/vector-query.py",
            "from embedding.cli import main as embedding_main\n",
            "from dmw_tool_sdk import read_request\n",
            1,
        ),
        (
            RANK,
            "server/src/dmw/threads/preparation/few_shot_examples.py",
            "def rank_examples(examples, query):\n    return examples\n",
            "def render_examples(examples, query):\n    return examples\n",
            1,
        ),
        (
            RANK,
            "frontend/src/features/examples/similar.ts",
            'import { pipeline } from "@xenova/transformers";\n',
            'import { pipeline } from "./transformers";\n',
            1,
        ),
        (  # A reasoner of its own (the NRESE A/B tool).
            ORDER,
            "tools/nrese-check-ab/dmw_check_ab/closure_diff.py",
            "import reasonable\n",
            "import rdflib\n",
            1,
        ),
        (  # Kinds in order; a set or a membership test orders nothing (release_checks.py).
            ORDER,
            "server/src/dmw/data/knowledge/services/release_checks.py",
            "PHASES = (CheckKind.CONSISTENCY, CheckKind.SHAPES)\n",
            "KINDS = {CheckKind.CONSISTENCY, CheckKind.SHAPES}\n"
            "OPEN = frozenset((CheckKind.CONSISTENCY, CheckKind.SHAPES))\n"
            "shown = kind in (CheckKind.CONSISTENCY, CheckKind.SHAPES)\n",
            1,
        ),
    ],
)
def test_a_real_site_is_refused_and_its_look_alike_is_allowed(
    check: ModuleType,
    tmp_path: Path,
    *,
    rule: str,
    relative: str,
    site: str,
    look_alike: str,
    line: int,
) -> None:
    _write(tmp_path, relative, look_alike)
    assert _found(check, tmp_path, rule) == {}
    _write(tmp_path, relative, site)
    found = _found(check, tmp_path, rule)
    assert found == {(rule, relative): [line]}
    [problem] = check.problems(found, Counter())
    assert WHERE[rule] in problem


def test_a_runner_the_engine_defines_is_called_only_inside_it(
    check: ModuleType, tmp_path: Path
) -> None:
    engine = "server/src/dmw/data/checks"
    _write(tmp_path, f"{engine}/shapes.py", "def run_shapes_check(check):\n    return check\n")
    _write(tmp_path, f"{engine}/engine.py", "planned = [run_shapes_check(check)]\n")
    runner = "tools/nrese-check-ab/dmw_check_ab/dmw_runner.py"
    _write(tmp_path, runner, "result = run_shapes_check(graphs)\n")
    # A copy of the engine's planner hands the runner on instead of calling it.
    planner = "server/src/dmw/data/knowledge/services/acceptance_checks.py"
    _write(tmp_path, planner, "planned.append(Planned(kind, partial(run_shapes_check, check)))\n")
    # Another check with a runner's shape of name is another job (reviews' conflict check).
    reviews = "server/src/dmw/api/routes/content/reviews/reviews.py"
    _write(tmp_path, reviews, "run = change_sets.run_conflict_check(change_set)\n")
    assert _found(check, tmp_path, ORDER) == {(ORDER, runner): [1], (ORDER, planner): [1]}

    # A runner the engine adds is covered without a change to the rule.
    _write(tmp_path, f"{engine}/reasoning.py", "def run_reasoning_check(graphs):\n    return 1\n")
    _write(tmp_path, reviews, "first = run_reasoning_check(graphs)\n")
    assert _found(check, tmp_path, ORDER) == {
        (ORDER, runner): [1],
        (ORDER, planner): [1],
        (ORDER, reviews): [1],
    }


@pytest.mark.parametrize(
    ("rule", "relative", "text"),
    [
        (
            EXPAND,
            "server/seed/library/items/tools/expand-abbreviations.mjs",
            'const TABLE_SCHEMA = "dmw-abbreviation-table/1";\n',
        ),
        (
            SLICE,
            "server/src/dmw/content/ontology/slice/selection.py",
            "def select_ontology_slice(index, request):\n    return index\n",
        ),
        (RANK, "server/seed/library/items/tools/rank-examples.py", "import numpy as np\n"),
        (RANK, "server/seed/library/items/tools/embed-units.py", "import embedding.cli\n"),
        (
            ORDER,
            "server/src/dmw/data/checks/engine.py",
            "PLAN = (CheckKind.CONSISTENCY, CheckKind.SHAPES)\n",
        ),
        (
            ORDER,
            "server/src/dmw/kernel/checks.py",
            "PHASES = [CheckPhase.SYNTAX, CheckPhase.SHACL]\n",
        ),
    ],
)
def test_the_owner_does_its_job(
    check: ModuleType, tmp_path: Path, rule: str, relative: str, text: str
) -> None:
    _write(tmp_path, relative, text)
    assert _found(check, tmp_path, rule) == {}


def test_a_source_python_cannot_parse_has_no_site(check: ModuleType, tmp_path: Path) -> None:
    # Every rule reads it: the reuse rules, the SERVICE guard, the Docker labels (it says docker).
    broken = "tools/broken/tool.py"
    _write(tmp_path, broken, 'import faiss\nSERVICE = "SERVICE"  # docker run\ndef broken(:\n')
    assert [key for key in check.find(tmp_path) if key[1] == broken] == []
