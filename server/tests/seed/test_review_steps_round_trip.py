"""Spec: the common review part (proposal 0.8, O1, "How E2 is built", Johannes 3 Nov) changes no
stored format. Every review step any seed ships, of every review kind, reads and writes back
to exactly the canonical file it is: the same fields, the same bytes, so its version and
content digest stay what they are. Pure; reads the seed folders only."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Final

from dmw.content.domain.canonical_json import canonical_json_bytes
from dmw.content.process.definition_files import parse_definition
from dmw.content.process.step_responses import ReviewResponse
from dmw.content.public.process import HumanStepDefinition, StepContent

SEED: Final = Path(__file__).resolve().parents[2] / "seed"
REVIEW_KINDS: Final = frozenset(
    {"review_output", "review_change_set", "decide_results", "review_memory"}
)


def _review_step_files() -> list[Path]:
    found = []
    for path in sorted(SEED.rglob("*.json")):
        if "steps" not in path.parts:
            continue
        response = json.loads(path.read_bytes()).get("response")
        if isinstance(response, dict) and response.get("kind") in REVIEW_KINDS:
            found.append(path)
    return found


def test_every_seed_review_step_reads_and_writes_back_unchanged() -> None:
    files = _review_step_files()
    kinds = set()
    for path in files:
        raw = path.read_bytes()
        stored = json.loads(raw)
        parsed = parse_definition(raw)
        content = parsed.content
        assert isinstance(content, StepContent), path
        definition = content.definition
        assert isinstance(definition, HumanStepDefinition), path
        assert isinstance(definition.response, ReviewResponse), path
        written = canonical_json_bytes(
            {
                **definition.model_dump(mode="json", by_alias=True),
                "format": stored["format"],
                "item_id": str(parsed.item_id),
            }
        )
        assert written == canonical_json_bytes(stored), path.relative_to(SEED)
        kinds.add(definition.response.kind)
    assert kinds == REVIEW_KINDS, "every review kind is proven on a stored step"
