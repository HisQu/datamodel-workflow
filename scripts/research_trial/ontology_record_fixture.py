"""One-record plan and model replies for the Ontology record-button trial."""

from __future__ import annotations

import json
from pathlib import Path

from .fixture_source import exact_primary_source


ONTOLOGY_RECORD_STEPS = (
    ("plan", "Ontology record plan trial:", ""),
    ("model", "Ontology record model trial:", ""),
)
SOURCE_ID = "99993101"
SOURCE_TEXT = "Alice petitioned."
PLAN = {
    "summary": "Alice petitioned in the selected fictional record.",
    "questions": [{
        "id": "q1",
        "question": "Who petitioned in Alice's record?",
        "rationale": "The selected record explicitly names Alice.",
        "scope": "document",
    }],
    "unresolved": [],
}


def ontology_record_reply(request: dict, index: int, fixtures: Path) -> tuple[dict, str]:
    """Validate one exact primary and the bound plan in the existing provider loop."""
    if request.get("tools"):
        raise ValueError("Ontology record fixture does not use provider tools")
    kind, marker, _ = ONTOLOGY_RECORD_STEPS[index]
    content = "\n".join(str(item.get("content")) for item in request["messages"])
    if marker not in content:
        raise ValueError("Ontology record stage marker or order changed")
    source_id = exact_primary_source(content, SOURCE_ID, SOURCE_TEXT)
    if kind == "plan":
        if "Translate the user's research intent" not in content:
            raise ValueError("Ontology record plan omitted the pinned instruction")
        reply = PLAN
    else:
        if "Propose a source-grounded ontology design, SHACL data requirements" not in content:
            raise ValueError("Ontology record model omitted the pinned instruction")
        _, found, after = content.partition("Proposed interpretation and questions:")
        if not found:
            raise ValueError("Ontology record model omitted its bound plan")
        plan, _ = json.JSONDecoder().raw_decode(after.lstrip())
        if plan != PLAN:
            raise ValueError("Ontology record model changed its bound plan")
        reply = json.loads((fixtures / "model_initial.json").read_text(encoding="utf-8"))
        evidence = reply["evidence"]
        if len(evidence) != 1 or evidence[0]["source_id"] != "{alice_source_id}":
            raise ValueError("Ontology record model evidence fixture changed")
        evidence[0]["source_id"] = source_id
    return {"role": "assistant", "content": json.dumps(reply, ensure_ascii=False)}, "stop"
