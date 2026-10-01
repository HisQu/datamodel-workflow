"""Pure scripted replies for the two saved local starter workflows."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, cast

from datamodel_workflow.core.content_hash import utf8_sha256


STARTER_STEPS = (
    ("annotation", "D2 starter NER OPA trial:", ""),
    ("annotation", "D2 starter NER OPA trial:", ""),
    ("plan", "D2 starter NER OPA trial:", "plan_initial.json"),
    ("model", "D2 starter NER OPA trial:", "model_initial.json"),
    ("plan", "D2 starter CQ SHACL trial:", "plan_initial.json"),
    ("tbox", "D2 starter CQ SHACL trial:", "model_initial.json"),
    ("abox", "D2 starter CQ SHACL trial:", "model_initial.json"),
    ("shacl", "D2 starter CQ SHACL trial:", "model_initial.json"),
    ("model", "D2 starter CQ SHACL trial:", "model_initial.json"),
)
JsonObject = dict[str, Any]


def _sources(content: str) -> list[JsonObject]:
    marker = "Sources:"
    if marker not in content:
        marker = "Exact selected source revisions and segment offsets:"
    _, separator, after = content.partition(marker)
    if not separator:
        raise ValueError("Starter omitted its exact selected sources")
    decoded, _ = json.JSONDecoder().raw_decode(after.lstrip())
    if (
        not isinstance(decoded, list)
        or len(decoded) != 2
        or not all(isinstance(source, dict) for source in decoded)
    ):
        raise ValueError("Starter must use exactly Alice and Bob")
    sources = cast(list[JsonObject], decoded)
    for source, identifier, text in zip(
        sources,
        ("99993101", "99993102"),
        ("Alice petitioned.", "Bob petitioned."),
        strict=True,
    ):
        document = source.get("document", {}) if isinstance(source, dict) else {}
        if (
            not isinstance(document, dict)
            or document.get("document_id") != identifier
            or document.get("project_id") != "rg"
            or document.get("corpus_id") != "rg"
            or source.get("text") != text
            or document.get("text_sha256") != utf8_sha256(text)
            or not re.fullmatch(
                r"source-[0-9a-f]{32}", str(source.get("source_id", ""))
            )
        ):
            raise ValueError("Starter selected source revision changed")
    return sources


def starter_reply(
    request: JsonObject, index: int, fixtures: Path
) -> tuple[JsonObject, str]:
    if request.get("tools"):
        raise ValueError("Saved starter proof does not use provider tools")
    messages = request["messages"]
    content = "\n".join(str(item.get("content")) for item in messages)
    kind, tag, filename = STARTER_STEPS[index]
    if tag not in content:
        raise ValueError("Starter intent or order changed")
    if kind == "annotation":
        name = ("Alice", "Bob")[index]
        other = ("Bob", "Alice")[index]
        if f"{name} petitioned." not in content or f"{other} petitioned." in content:
            raise ValueError("Starter annotation did not receive one exact source")
        reply = f'Header:\nEntities: [Person: "{name}"]\nSubentries:\n'
        return {"role": "assistant", "content": reply}, "stop"
    sources = _sources(content)
    if kind == "plan":
        if (
            "Translate the user's research intent" not in content
            and "Translate the research intent" not in content
        ):
            raise ValueError("Starter omitted its plan instruction")
        reply = (fixtures / filename).read_text(encoding="utf-8")
    else:
        if index == 3:
            if (
                "Propose a source-grounded ontology design, SHACL data requirements"
                not in content
            ):
                raise ValueError("NER & OPA omitted the pinned full model directive")
        elif kind == "model" and "Complete the bound ontology proposal" not in content:
            raise ValueError("CQ & SHACL omitted its composed completion directive")
        fixture = json.loads((fixtures / filename).read_text(encoding="utf-8"))
        if kind == "model" and index == 3:
            for evidence in fixture["evidence"]:
                evidence["source_id"] = sources[0]["source_id"]
            reply = json.dumps(fixture, ensure_ascii=False)
        else:
            fields = {
                "tbox": ("summary", "tbox", "tbox_removals_nt"),
                "abox": ("summary", "abox", "evidence"),
                "shacl": ("summary", "shapes", "shape_removals_nt"),
                "model": ("summary", "queries"),
            }[kind]
            proposal = {
                field: (
                    fixture.get(field, "")
                    if field
                    in {
                        "tbox_removals_nt",
                        "shape_removals_nt",
                    }
                    else fixture[field]
                )
                for field in fields
            }
            if kind == "abox":
                for evidence in proposal["evidence"]:
                    evidence["source_id"] = sources[0]["source_id"]
            reply = json.dumps(proposal, ensure_ascii=False)
    return {"role": "assistant", "content": reply}, "stop"
