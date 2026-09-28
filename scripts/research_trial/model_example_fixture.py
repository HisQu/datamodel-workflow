"""Fail-closed provider replies for a shared, reviewed model example trial."""

from __future__ import annotations

import json
import re
from pathlib import Path

from src.datamodel_workflow.content_hash import utf8_sha256


MODEL_EXAMPLE_STEPS = (
    ("plan", "D2 model-example producer plan:", ""),
    ("model", "D2 model-example producer model:", ""),
    ("annotation", "D2 model-example consumer annotation:", ""),
    ("plan", "D2 model-example consumer plan:", ""),
    ("model", "D2 model-example consumer model:", ""),
)
PRODUCER_ID = "trial-import-d"
PRODUCER_TEXT = "Dora petitioned in the fictional trial ledger."
CONSUMER_ID = "99993102"
CONSUMER_TEXT = "Bob petitioned."
PRODUCER_SUMMARY = "Dora petitioned in the fictional trial ledger; her record stands alone."
PRIVATE_SENTINEL = "PRIVATE_PRODUCER_TURN_DO_NOT_SHARE"


def _source(content: str, document_id: str, text: str) -> str:
    marker = "Exact selected source revisions and segment offsets:"
    if marker not in content:
        marker = "Sources:"
    _, found, after = content.partition(marker)
    if not found:
        raise ValueError("Model-example fixture omitted exact primary source")
    sources, _ = json.JSONDecoder().raw_decode(after.lstrip())
    if not isinstance(sources, list) or len(sources) != 1:
        raise ValueError("Model-example fixture requires exactly one primary source")
    source = sources[0]
    document = source.get("document", {}) if isinstance(source, dict) else {}
    if (not isinstance(document, dict) or document.get("project_id") != "rg"
            or document.get("corpus_id") != "rg" or document.get("document_id") != document_id
            or source.get("text") != text or document.get("text_sha256") != utf8_sha256(text)
            or not re.fullmatch(r"source-[0-9a-f]{32}", str(source.get("source_id", "")))):
        raise ValueError("Model-example exact source revision changed")
    return source["source_id"]


def _model(fixtures: Path, source_id: str, name: str) -> dict:
    model = json.loads((fixtures / "model_initial.json").read_text(encoding="utf-8"))
    model["summary"] = (f"The fictional {name} petition remains a distinct reviewed proposal.")
    model["abox"] = model["abox"].replace("own:alice", f"own:{name.lower()}")
    model["evidence"][0]["object"]["value"] = (
        f"https://example.test/model#{name.lower()}"
    )
    model["evidence"][0].update({
        "source_id": source_id, "end": len(name), "quote": name,
    })
    return model


def _bound_bob_annotation(content: str, source_id: str) -> bool:
    marker = "Selected source annotations:"
    _, found, after = content.partition(marker)
    if not found:
        return False
    try:
        annotations, _ = json.JSONDecoder().raw_decode(after.lstrip())
    except json.JSONDecodeError:
        return False
    if not isinstance(annotations, list) or len(annotations) != 1:
        return False
    item = annotations[0]
    if not isinstance(item, dict):
        return False
    document = item.get("document", {})
    proposal = item.get("annotation", {})
    return (item.get("source_id") == source_id
            and isinstance(document, dict)
            and document.get("document_id") == CONSUMER_ID
            and document.get("text_sha256") == utf8_sha256(CONSUMER_TEXT)
            and isinstance(proposal, dict)
            and any(entity.get("type") == "Person" and entity.get("value") == "Bob"
                    for entity in proposal.get("header", ()) if isinstance(entity, dict)))


def model_example_reply(request: dict, index: int, fixtures: Path) -> tuple[dict, str]:
    """Validate the real rendered stage request and return one scripted completion."""
    if request.get("tools"):
        raise ValueError("Model-example proof does not use provider tools")
    kind, marker, _ = MODEL_EXAMPLE_STEPS[index]
    content = "\n".join(str(item.get("content")) for item in request["messages"])
    if marker not in content:
        raise ValueError("Model-example stage marker or order changed")
    if index < 2:
        source_id = _source(content, PRODUCER_ID, PRODUCER_TEXT)
        if "--- MODEL EXAMPLE" in content or "--- ANNOTATION EXAMPLE" in content:
            raise ValueError("Producer must not consume a shared example")
        if kind == "plan":
            if "Translate the user's research intent" not in content:
                raise ValueError("Producer omitted its plan instruction")
            reply: dict | str = {
                "summary": PRODUCER_SUMMARY,
                "questions": [{"id": "q1", "question": "Who petitioned in the trial ledger?",
                               "rationale": "The fictional ledger names Dora.",
                               "scope": "document"}],
                "unresolved": [],
            }
        else:
            if "Proposed interpretation and questions:" not in content or PRODUCER_SUMMARY not in content:
                raise ValueError("Producer model omitted its bound plan")
            reply = _model(fixtures, source_id, "Dora")
    elif kind == "annotation":
        if (CONSUMER_TEXT not in content or PRODUCER_TEXT in content
                or "--- ANNOTATION EXAMPLE 1 ---" not in content
                or 'Entities: [Person: "Ada"]' not in content
                or "--- MODEL EXAMPLE" in content):
            raise ValueError("Consumer NER needs Bob and only the accepted Ada annotation example")
        reply = 'Header:\nEntities: [Person: "Bob"]\nSubentries:\n'
    else:
        source_id = _source(content, CONSUMER_ID, CONSUMER_TEXT)
        if PRIVATE_SENTINEL in content:
            raise ValueError("Private producer discussion leaked into consumer prompt")
        if kind == "plan":
            if ("Translate the user's research intent" not in content
                    or not _bound_bob_annotation(content, source_id)
                    or "--- MODEL EXAMPLE" in content):
                raise ValueError("Consumer plan needs its Bob annotation without model examples")
            reply = {
                "summary": "Bob petitioned in a separate fictional record.",
                "questions": [{"id": "q1", "question": "Who petitioned in Bob's record?",
                               "rationale": "The selected record names Bob.",
                               "scope": "document"}],
                "unresolved": [],
            }
        else:
            if ("Proposed interpretation and questions:" not in content
                    or "Who petitioned in Bob's record?" not in content
                    or "Propose a source-grounded ontology design, SHACL data requirements" not in content
                    or "--- MODEL EXAMPLE 1 ---" not in content
                    or f"[SOURCE TEXT]\n{PRODUCER_TEXT}" not in content
                    or f"Explanation:\n{PRODUCER_SUMMARY}" not in content
                    or "own:dora" not in content or "--- ANNOTATION EXAMPLE" in content):
                raise ValueError("Consumer model omitted the curated Dora precedent or leaked groups")
            reply = _model(fixtures, source_id, "Bob")
    return {"role": "assistant", "content": reply if isinstance(reply, str)
            else json.dumps(reply, ensure_ascii=False)}, "stop"
