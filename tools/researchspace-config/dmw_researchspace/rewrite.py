"""Small search rules applied to verified upstream bytes at deployment time."""

import json
import re

from rdflib import Dataset, Literal

SEARCH = re.compile(
    r'([?$]\w+)\s+bds:search\s+(\?__token__|\\*"[^"\n]*?\\*")\s*'
    r"(?:[.;](?:\s*bds:(?:minRelevance|relevance|matchAllTerms)\s+"
    r'(?:\\*"[^"\n]*?\\*"|\?\w+)\s*[.;])*)?'
)
SERVICE = re.compile(r"SERVICE\s+<http://www.bigdata.com/rdf/search#search>\s*\{([^{}]*)\}")
BUILTIN = "http://qlever.cs.uni-freiburg.de/builtin-functions/"
type JsonValue = str | int | float | bool | None | list[JsonValue] | dict[str, JsonValue]


def rewrite(source: bytes, *, trig: bool, expected: int) -> bytes:
    count = 0

    def query(text: str) -> str:
        def replace(match: re.Match[str]) -> str:
            nonlocal count
            count += 1
            token = match[2].replace("*?token*", "?token*")
            score = re.search(r"bds:relevance\s+(\?\w+)", match[0])
            result = (
                f"?dmwText{count} <{BUILTIN}contains-word> {token} ; "
                f"<{BUILTIN}contains-entity> {match[1]} ."
            )
            if score:
                result += f" BIND(1 AS {score[1]})"
            return result

        return SEARCH.sub(replace, SERVICE.sub(r"\1", text))

    def value(item: JsonValue) -> JsonValue:
        if isinstance(item, dict):
            return {key: value(child) for key, child in item.items()}
        if isinstance(item, list):
            return [value(child) for child in item]
        if isinstance(item, str) and "bds:search" in item:
            if item.lstrip().startswith("{"):
                try:
                    parsed: JsonValue = json.loads(item)
                except json.JSONDecodeError:
                    pass
                else:
                    return json.dumps(value(parsed), ensure_ascii=False)
            return query(item)
        return item

    text = source.decode("utf-8")
    if trig:
        data = Dataset()
        data.parse(data=text, format="trig")
        for subject, predicate, obj, graph in list(data.quads()):
            if isinstance(obj, Literal) and "bds:search" in str(obj):
                changed = value(str(obj))
                if not isinstance(changed, str):
                    raise ValueError("Search literal must remain a string")
                target = data.graph(graph)
                target.remove((subject, predicate, obj))
                target.add(
                    (subject, predicate, Literal(changed, lang=obj.language, datatype=obj.datatype))
                )
        text = data.serialize(format="trig")
    else:
        text = query(text)
    if count != expected or "bds:search" in text:
        raise ValueError(f"Search rewrite mismatch: expected {expected}, replaced {count}")
    return text.encode("utf-8")
