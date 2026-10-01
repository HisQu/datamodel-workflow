"""Two fail-closed replies for a fictional pinned-CQ handoff trial."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, TypedDict

from datamodel_workflow.core.content_hash import json_sha256

from .fixture_source import exact_primary_source

JsonObject = dict[str, Any]


class CatalogueSource(TypedDict):
    id: str
    header: str
    subentries: list[JsonObject]


CATALOGUE_SOURCE: CatalogueSource = {
    "id": "trial-hyp-001",
    "header": (
        "HYP-001 (fictional regest). Citation date: 12 March 1453, anno Domini.\n"
        "Passage A: Nikolaus Velde petitions for the parish benefice of St Martin "
        "at Beispielrode, in the diocese of Merseburg.\n"
        "Passage B: The petition describes the benefice as vacant following the "
        "death of its previous holder, Heinrich Arndt."
    ),
    "subentries": [],
}
CATALOGUE_STEPS = (
    ("plan", "D2 catalogue selected plan:", ""),
    ("model", "D2 catalogue selected model:", ""),
)
CATALOGUE_ID = "HYP-001-3.08"
CATALOGUE_ORIGINAL_QUESTION = (
    "Who petitions for a benefice whose previous holder is reported dead in HYP-001?"
)
LOCAL_ID = "cq-" + json_sha256(["core", CATALOGUE_ID])[:24]
LOCAL_QUESTION = (
    "Who does HYP-001 name as petitioning for the parish benefice, "
    "and what does it report about the previous holder?"
)
PLAN_SUMMARY = (
    "Fictional HYP-001 reports Nikolaus Velde's petition and a vacancy after "
    "Heinrich Arndt's death; it does not state a grant or possession."
)


def _embedded(content: str, marker: str) -> Any:
    _, found, after = content.partition(marker)
    if not found:
        raise ValueError(f"Catalogue fixture omitted {marker}")
    value, _ = json.JSONDecoder().raw_decode(after.lstrip())
    return value


def catalogue_reply(
    request: JsonObject, index: int, fixtures: Path
) -> tuple[JsonObject, str]:
    """Use the existing provider transport, typed plan/model replies and source fence."""
    if request.get("tools"):
        raise ValueError("Catalogue handoff fixture does not use provider tools")
    kind, marker, _ = CATALOGUE_STEPS[index]
    content = "\n".join(str(item.get("content")) for item in request["messages"])
    if marker not in content:
        raise ValueError("Catalogue handoff stage marker or order changed")
    source_id = exact_primary_source(
        content,
        CATALOGUE_SOURCE["id"],
        CATALOGUE_SOURCE["header"],
    )
    reply: JsonObject
    if kind == "plan":
        if "Translate the user's research intent" not in content:
            raise ValueError("Catalogue handoff omitted the pinned plan directive")
        selected = _embedded(content, "Selected CQ decision:")
        questions = selected.get("questions") if isinstance(selected, dict) else None
        if (
            not isinstance(questions, list)
            or len(questions) != 1
            or questions[0].get("id") != LOCAL_ID
            or questions[0].get("question") != LOCAL_QUESTION
            or questions[0].get("scope") != "document"
        ):
            raise ValueError("Catalogue handoff plan omitted the reworded local CQ")
        reply = {"summary": PLAN_SUMMARY, "questions": questions, "unresolved": []}
    else:
        plan = _embedded(content, "Proposed interpretation and questions:")
        questions = plan.get("questions") if isinstance(plan, dict) else None
        if (
            not isinstance(questions, list)
            or len(questions) != 1
            or questions[0].get("id") != LOCAL_ID
            or questions[0].get("question") != LOCAL_QUESTION
            or plan.get("summary") != PLAN_SUMMARY
        ):
            raise ValueError("Catalogue model omitted the bound selected-CQ plan")
        reply = json.loads(
            (fixtures / "model_initial.json").read_text(encoding="utf-8")
        )
        reply["summary"] = (
            "Fictional petition model proposal; grant and possession remain unasserted."
        )
        reply["abox"] = reply["abox"].replace("own:alice", "own:nikolaus")
        evidence = reply["evidence"][0]
        evidence["object"]["value"] = "https://example.test/model#nikolaus"
        evidence["source_id"] = source_id
        evidence["quote"] = "Nikolaus Velde"
        evidence["start"] = CATALOGUE_SOURCE["header"].index("Nikolaus Velde")
        evidence["end"] = evidence["start"] + len(evidence["quote"])
        reply["queries"] = [
            {
                "question_id": LOCAL_ID,
                "query": "SELECT ?petitioner WHERE { ?p <https://example.test/model#petitioner> ?petitioner }",
            }
        ]
    return {
        "role": "assistant",
        "content": json.dumps(reply, ensure_ascii=False),
    }, "stop"
