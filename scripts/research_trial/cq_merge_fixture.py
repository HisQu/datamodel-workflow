"""Pure, fail-closed replies for the local multi-source CQ lineage trial."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, cast

from datamodel_workflow.core.content_hash import utf8_sha256

JsonObject = dict[str, Any]


CQ_MERGE_STEPS = (
    ("cq", "D2 multi-CQ base stage:", ""),
    ("cq", "D2 multi-CQ second stage:", ""),
    ("plan", "D2 multi-CQ selected plan:", ""),
    ("model", "D2 multi-CQ selected model:", ""),
)
BASE_QUESTION = "Who petitioned in Alice's record?"
SECOND_QUESTION = "Who petitioned in Bob's record?"
RETAINED_QUESTION = "Which record names Alice as petitioner?"
MERGED_QUESTION = "Which petitioners are named in the two separate records?"
RETAINED_ID = "q_keep"


def _embedded_json(content: str, marker: str) -> Any:
    _, found, after = content.partition(marker)
    if not found:
        raise ValueError(f"Multi-CQ fixture omitted {marker}")
    value, _ = json.JSONDecoder().raw_decode(after.lstrip())
    return value


def _exact_sources(content: str) -> None:
    marker = (
        "Sources:"
        if "Sources:" in content
        else "Exact selected source revisions and segment offsets:"
    )
    decoded = _embedded_json(content, marker)
    if (
        not isinstance(decoded, list)
        or len(decoded) != 2
        or not all(isinstance(source, dict) for source in decoded)
    ):
        raise ValueError("Multi-CQ fixture needs Alice and Bob exact sources")
    sources = cast(list[JsonObject], decoded)
    for source, document_id, text in zip(
        sources,
        ("99993101", "99993102"),
        ("Alice petitioned.", "Bob petitioned."),
        strict=True,
    ):
        document = source.get("document", {}) if isinstance(source, dict) else {}
        if (
            not isinstance(document, dict)
            or document.get("document_id") != document_id
            or document.get("project_id") != "rg"
            or document.get("corpus_id") != "rg"
            or source.get("text") != text
            or document.get("text_sha256") != utf8_sha256(text)
            or not re.fullmatch(
                r"source-[0-9a-f]{32}", str(source.get("source_id", ""))
            )
        ):
            raise ValueError("Multi-CQ selected source revision changed")


def _selected_questions(content: str) -> list[JsonObject]:
    proposal = _embedded_json(content, "Selected CQ decision:")
    questions = proposal.get("questions") if isinstance(proposal, dict) else None
    if (
        not isinstance(questions, list)
        or len(questions) != 2
        or not isinstance(questions[0], dict)
        or not isinstance(questions[1], dict)
        or not re.fullmatch(r"[a-z][a-z0-9_-]{0,79}", str(questions[0].get("id", "")))
        or questions[0]["id"] in {"q1", RETAINED_ID}
        or questions[0].get("question") != MERGED_QUESTION
        or (questions[1].get("id"), questions[1].get("question"))
        != (RETAINED_ID, RETAINED_QUESTION)
    ):
        raise ValueError("Multi-CQ plan omitted the exact merged and retained decision")
    return questions


def cq_merge_reply(
    request: JsonObject, index: int, fixtures: Path
) -> tuple[JsonObject, str]:
    """Return one validated completion; the provider owns cursor and HTTP transport."""
    if request.get("tools"):
        raise ValueError("Multi-CQ fixture does not use provider tools")
    content = "\n".join(str(item.get("content")) for item in request["messages"])
    kind, marker, _ = CQ_MERGE_STEPS[index]
    if marker not in content:
        raise ValueError("Multi-CQ fixture stage marker or order changed")
    _exact_sources(content)
    reply: JsonObject
    if index == 0:
        if (
            "Translate the research intent into proposed plain-language competency questions"
            not in content
        ):
            raise ValueError("Multi-CQ base omitted its CQ instruction")
        reply = {
            "questions": [
                {
                    "id": "q1",
                    "question": BASE_QUESTION,
                    "rationale": "Alice is named in the first fictional record.",
                    "scope": "document",
                },
                {
                    "id": RETAINED_ID,
                    "question": RETAINED_QUESTION,
                    "rationale": "The first record explicitly names Alice.",
                    "scope": "document",
                },
            ],
            "unresolved": [],
        }
    elif index == 1:
        if BASE_QUESTION not in content or RETAINED_QUESTION not in content:
            raise ValueError("Multi-CQ second stage did not consume the base stage")
        reply = {
            "questions": [
                {
                    "id": "q1",
                    "question": SECOND_QUESTION,
                    "rationale": "Bob is named in the second fictional record.",
                    "scope": "document",
                },
            ],
            "unresolved": [],
        }
    elif kind == "plan":
        if "Translate the user's research intent" not in content:
            raise ValueError("Multi-CQ selected plan omitted its plan instruction")
        reply = {
            "summary": "Alice and Bob petitioned in separate fictional records.",
            "questions": _selected_questions(content),
            "unresolved": [],
        }
    else:
        if (
            "Proposed interpretation and questions:" not in content
            or MERGED_QUESTION not in content
            or RETAINED_QUESTION not in content
        ):
            raise ValueError("Multi-CQ model did not consume the selected plan")
        plan = _embedded_json(content, "Proposed interpretation and questions:")
        questions = plan.get("questions") if isinstance(plan, dict) else None
        if (
            not isinstance(questions, list)
            or len(questions) != 2
            or questions[0].get("question") != MERGED_QUESTION
            or questions[1].get("id") != RETAINED_ID
        ):
            raise ValueError("Multi-CQ model plan question IDs changed")
        fixture = json.loads(
            (fixtures / "model_initial.json").read_text(encoding="utf-8")
        )
        source = _embedded_json(
            content, "Exact selected source revisions and segment offsets:"
        )[0]
        fixture["evidence"][0]["source_id"] = source["source_id"]
        fixture["queries"] = [
            {
                "question_id": questions[0]["id"],
                "query": "SELECT ?petitioner WHERE { ?p <https://example.test/model#petitioner> ?petitioner }",
            },
            {
                "question_id": RETAINED_ID,
                "query": "ASK { ?p <https://example.test/model#petitioner> <https://example.test/model#alice> }",
            },
        ]
        reply = fixture
    return {
        "role": "assistant",
        "content": json.dumps(reply, ensure_ascii=False),
    }, "stop"
