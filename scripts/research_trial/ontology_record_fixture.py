"""One-record plan and model replies for the Ontology record-button trial."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .fixture_source import exact_primary_source

JsonObject = dict[str, Any]


ONTOLOGY_RECORD_STEPS = (
    ("plan", "Ontology record plan trial:", ""),
    ("model", "Ontology record model trial:", ""),
)
SOURCE_ID = "99993101"
SOURCE_TEXT = "Alice petitioned."
PLAN = {
    "summary": "Alice petitioned in the selected fictional record.",
    "questions": [
        {
            "id": "q1",
            "question": "Who petitioned in Alice's record?",
            "rationale": "The selected record explicitly names Alice.",
            "scope": "document",
        }
    ],
    "unresolved": [],
}


def _saved_annotation(messages: list[JsonObject], content: str, source_id: str) -> None:
    """Fence the selected accepted proposal without assigning it fresh NER authority."""
    selected: list[JsonObject] = []
    for message in messages:
        body = message.get("content")
        if not isinstance(body, str):
            continue
        if "Selected source annotations:" in body:
            _, _, after = body.partition("Selected source annotations:")
        elif body.lstrip().startswith("[") and '"annotation"' in body:
            after = body
        else:
            continue
        proposal, _ = json.JSONDecoder().raw_decode(after.lstrip())
        if (
            isinstance(proposal, list)
            and proposal
            and isinstance(proposal[0], dict)
            and "annotation" in proposal[0]
        ):
            if selected:
                raise ValueError("Saved annotation plan repeated selected annotations")
            selected = proposal
    if not selected:
        raise ValueError("Saved annotation plan omitted selected source annotations")
    source_marker = (
        "Exact selected source revisions and segment offsets:"
        if "Exact selected source revisions and segment offsets:" in content
        else "Sources:"
    )
    _, _, source_text = content.partition(source_marker)
    sources, _ = json.JSONDecoder().raw_decode(source_text.lstrip())
    if (
        not isinstance(sources, list)
        or len(sources) != 1
        or not isinstance(selected, list)
        or len(selected) != 1
    ):
        raise ValueError("Saved annotation plan must bind one selected source")
    item = selected[0]
    if (
        not isinstance(item, dict)
        or item.get("source_id") != source_id
        or item.get("document") != sources[0]["document"]
        or item.get("annotation")
        != {
            "header": [{"type": "Person", "value": "Alice", "start": 0, "end": 5}],
            "subentries": [],
        }
    ):
        raise ValueError(
            "Saved annotation plan changed Alice's exact accepted proposal"
        )


def ontology_record_reply(
    request: JsonObject,
    index: int,
    fixtures: Path,
    *,
    require_saved_annotation: bool = False,
) -> tuple[JsonObject, str]:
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
        if require_saved_annotation:
            _saved_annotation(request["messages"], content, source_id)
        reply = PLAN
    else:
        if (
            "Propose a source-grounded ontology design, SHACL data requirements"
            not in content
        ):
            raise ValueError("Ontology record model omitted the pinned instruction")
        _, found, after = content.partition("Proposed interpretation and questions:")
        if not found:
            raise ValueError("Ontology record model omitted its bound plan")
        plan, _ = json.JSONDecoder().raw_decode(after.lstrip())
        if plan != PLAN:
            raise ValueError("Ontology record model changed its bound plan")
        reply = json.loads(
            (fixtures / "model_initial.json").read_text(encoding="utf-8")
        )
        evidence = reply["evidence"]
        if len(evidence) != 1 or evidence[0]["source_id"] != "{alice_source_id}":
            raise ValueError("Ontology record model evidence fixture changed")
        evidence[0]["source_id"] = source_id
    return {
        "role": "assistant",
        "content": json.dumps(reply, ensure_ascii=False),
    }, "stop"
