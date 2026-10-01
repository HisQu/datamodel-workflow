"""Pure scripted scoped-search replies for the isolated research trial."""

from __future__ import annotations

import json
import math
import re
from typing import Any, cast

from datamodel_workflow.core.content_hash import utf8_sha256

JsonObject = dict[str, Any]


def _scoped_primary(content: str) -> str:
    if "Propose only source-grounded ABox assertions" not in content:
        raise ValueError("Scoped search omitted the ABox contract")
    _, separator, after = content.partition("Sources:")
    if not separator:
        raise ValueError("Scoped search omitted its primary source")
    decoded, _ = json.JSONDecoder().raw_decode(after.lstrip())
    if (
        not isinstance(decoded, list)
        or len(decoded) != 1
        or not isinstance(decoded[0], dict)
    ):
        raise ValueError("Scoped search must start from exactly one primary")
    sources = cast(list[JsonObject], decoded)
    source = sources[0]
    document = source.get("document", {}) if isinstance(source, dict) else {}
    if (
        not isinstance(document, dict)
        or document.get("document_id") != "99993101"
        or document.get("project_id") != "rg"
        or document.get("corpus_id") != "rg"
        or source.get("text") != "Alice petitioned."
        or document.get("text_sha256") != utf8_sha256(source["text"])
        or not re.fullmatch(r"source-[0-9a-f]{32}", str(source.get("source_id", "")))
    ):
        raise ValueError(
            "Scoped search primary is not the exact fictional Alice source"
        )
    source_id = source.get("source_id")
    if not isinstance(source_id, str):
        raise ValueError("Scoped search primary omitted its source identity")
    return source_id


def _scoped_tools(request: JsonObject) -> None:
    if request.get("tools"):
        raise ValueError("Scoped search fixture expects GTA's emulated tool transport")
    messages = request["messages"]
    if not messages or messages[0].get("role") != "system":
        raise ValueError("Scoped search omitted its emulated tool definition")
    prompt = messages[0].get("content", "")
    _, marker, definitions_text = prompt.partition("Available tools (JSON Schema):\n")
    if not marker:
        raise ValueError("Scoped search omitted its emulated tool definition")
    definitions, _ = json.JSONDecoder().raw_decode(definitions_text)
    if (
        not isinstance(definitions, list)
        or len(definitions) != 1
        or definitions[0].get("name") != "corpus_search"
    ):
        raise ValueError("Scoped search must advertise only its granted corpus tool")


def _scoped_hit(messages: list[JsonObject], alice_id: str) -> str:
    assistants = [
        item
        for item in messages
        if item.get("role") == "assistant"
        and "```gta-tools" in str(item.get("content"))
    ]
    results = [
        item
        for item in messages
        if item.get("role") == "user"
        and str(item.get("content", "")).startswith("Tool result for ")
    ]
    if len(assistants) != 1 or len(results) != 1:
        raise ValueError("Scoped search omitted its single tool call and result")
    _, _, after = assistants[0]["content"].partition("```gta-tools\n")
    calls, _ = json.JSONDecoder().raw_decode(after)
    if not isinstance(calls, list) or len(calls) != 1:
        raise ValueError("Scoped search changed the requested tool call")
    call = calls[0]
    if (
        call.get("id") != "trial_bea_lookup"
        or call.get("name") != "corpus_search"
        or call.get("arguments")
        != {
            "query": "Bea petitioned",
            "limit": 1,
        }
        or not results[0]["content"].startswith("Tool result for trial_bea_lookup:\n")
    ):
        raise ValueError("Scoped search changed the requested query or tool identity")
    result = json.loads(results[0]["content"].partition("\n")[2])
    hits = result.get("hits")
    if (
        result.get("project_id") != "rg"
        or result.get("corpus_id") != "rg"
        or result.get("query") != "Bea petitioned"
        or result.get("normalized_query") != "Bea petitioned"
        or result.get("query_mode") != "terms_any"
        or result.get("ranking") != "text_score_desc"
        or result.get("limit") != 1
        or type(result.get("candidate_count")) is not int
        or result["candidate_count"] < 2
        or type(result.get("candidate_cap")) is not int
        or result["candidate_cap"] < 1
        or result.get("incomplete") is not True
        or "result_limit" not in result.get("omission_reasons", ())
        or not isinstance(hits, list)
        or len(hits) != 1
    ):
        raise ValueError("Scoped search omitted its bounded, truthful search receipt")
    hit = hits[0]
    source = hit.get("source", {}) if isinstance(hit, dict) else {}
    document = source.get("document", {}) if isinstance(source, dict) else {}
    text = "Bea petitioned in the fictional archive."
    if (
        not isinstance(hit, dict)
        or not isinstance(hit.get("score"), (int, float))
        or isinstance(hit["score"], bool)
        or not math.isfinite(hit["score"])
        or not isinstance(document, dict)
        or document.get("document_id") != "99993103"
        or document.get("project_id") != "rg"
        or document.get("corpus_id") != "rg"
        or source.get("text") != text
        or document.get("text_sha256") != utf8_sha256(text)
        or not re.fullmatch(r"source-[0-9a-f]{32}", str(source.get("source_id", "")))
        or source["source_id"] == alice_id
        or not source.get("segments")
        or source["segments"][0].get("segment_id") != "header"
        or source["segments"][0].get("start") != 0
        or source["segments"][0].get("end") != len(text)
    ):
        raise ValueError("Scoped search did not return the exact fictional Bea source")
    source_id = source.get("source_id")
    if not isinstance(source_id, str):
        raise ValueError("Scoped search result omitted its source identity")
    return source_id


def scoped_search_reply(request: JsonObject, index: int) -> tuple[JsonObject, str]:
    messages = request["messages"]
    content = "\n".join(str(item.get("content")) for item in messages)
    if "D2 scoped-search trial:" not in content:
        raise ValueError("Scoped search intent is missing")
    if index in (0, 1):
        alice_id = _scoped_primary(content)
        _scoped_tools(request)
        if index == 0:
            if any(
                str(item.get("content", "")).startswith("Tool result for ")
                for item in messages
            ):
                raise ValueError(
                    "Search result appeared before the fixture requested it"
                )
            call = [
                {
                    "id": "trial_bea_lookup",
                    "name": "corpus_search",
                    "arguments": {"query": "Bea petitioned", "limit": 1},
                }
            ]
            return (
                {
                    "role": "assistant",
                    "content": "```gta-tools\n" + json.dumps(call) + "\n```",
                },
                "stop",
            )
        bea_id = _scoped_hit(messages, alice_id)
        proposal = {
            "summary": "Bea's separate fictional petition is grounded in the searched record.",
            "abox": (
                "@prefix own: <https://example.test/model#> .\n"
                "own:p_bea a own:Petition ; own:petitioner own:bea .\n"
            ),
            "evidence": [
                {
                    "subject_iri": "https://example.test/model#p_bea",
                    "predicate_iri": "https://example.test/model#petitioner",
                    "object": {
                        "kind": "uri",
                        "value": "https://example.test/model#bea",
                    },
                    "source_id": bea_id,
                    "segment_id": "header",
                    "start": 0,
                    "end": 3,
                    "quote": "Bea",
                    "basis": "explicit",
                }
            ],
        }
        return (
            {"role": "assistant", "content": json.dumps(proposal, ensure_ascii=False)},
            "stop",
        )
    if index == 2:
        if request.get("tools"):
            raise ValueError("Assessment stage must not gain the corpus search tool")
        if "Assess the exact bound proposal" not in content:
            raise ValueError("Scoped search omitted the assessment contract")
        ids = re.findall(r'"source_id"\s*:\s*"(source-[0-9a-f]{32})"', content)
        if not ids or not re.search(r'"quote"\s*:\s*"Bea"', content):
            raise ValueError("Assessment omitted the exact bound Bea evidence")
        assessment = {
            "summary": "The searched Bea record supports the proposed separate petition assertion.",
            "findings": [
                {
                    "severity": "info",
                    "observation": "The cited Bea span supports the proposed petitioner value.",
                    "rationale": "The bound ABox retains the exact discovered source and quote.",
                    "citations": [
                        {
                            "input": "artifact",
                            "pointer": "/evidence/0/source_id",
                            "quote": ids[-1],
                        },
                        {
                            "input": "artifact",
                            "pointer": "/evidence/0/quote",
                            "quote": "Bea",
                        },
                    ],
                }
            ],
        }
        return (
            {
                "role": "assistant",
                "content": json.dumps(assessment, ensure_ascii=False),
            },
            "stop",
        )
    raise ValueError("Scoped search replies exhausted")
