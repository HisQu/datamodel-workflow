# /// dmw-tool
# format = "dmw-tool/1"
# item_id = "01a159ea-48b7-716d-9e8f-6f6e2c5dd0fb"
# name = "lexical_match"
# description = "Rank text units by how well their words match the query."
# runtime = "python"
# model_use = "none"
#
# [translations."de"]
# name = "lexical_match"
# description = "Ordnet Texteinheiten danach, wie gut ihre Wörter zur Suchanfrage passen."
#
# [inputs.query]
# accepts = ["text_units", "text"]
# required = true
# description = "Raw subject; multiple text units are joined by one newline without normalisation."
#
# [inputs.units]
# accepts = ["text_units"]
# required = true
# description = "Raw candidate texts with unique unit references and verified text_sha256."
#
# [parameters.depth]
# type = "integer"
# minimum = 1
# maximum = 100
# default = 100
#
# [parameters.exclude_exact]
# type = "boolean"
# default = true
#
# [outputs.ranking]
# kind = "item_refs"
# description = "Positive BM25 hits, best first; exact raw-text matches excluded before the depth limit."
#
# [limits]
# timeout_seconds = 120
# memory_megabytes = 512
# output_megabytes = 2
# ///
# /// script
# requires-python = "==3.12.*"
# dependencies = []
# [tool.uv]
# exclude-newer = "2026-10-20T00:00:00Z"
# ///

import hashlib
import re

def sha(raw):
    return "sha256:" + hashlib.sha256(raw).hexdigest()

def query_text(value):
    if isinstance(value, str):
        return value
    if not isinstance(value, list) or not all(
        isinstance(unit, dict) and isinstance(unit.get("text"), str) for unit in value
    ):
        raise ValueError("Query must be text or text_units.")
    # Preserve each raw segment; document segments are separated by one newline.
    return "\n".join(unit["text"] for unit in value)

def checked_units(value):
    if not hasattr(value, "__len__") or not hasattr(value, "__iter__") or len(value) > 10000:
        raise ValueError("Expected at most 10000 text units.")
    result, seen = [], set()
    for unit in value:
        ref, text = unit.get("unit"), unit.get("text")
        if (not isinstance(ref, str) or not ref
                or not isinstance(text, str) or ref in seen):
            raise ValueError("Each unit needs a unique reference and raw text.")
        digest = sha(text.encode("utf-8"))
        if unit.get("text_sha256") != digest:
            raise ValueError("Text SHA-256 mismatch.")
        seen.add(ref)
        result.append({"ref": ref, "text": text, "text_sha256": digest})
    if sum(len(row["text"].encode("utf-8")) for row in result) > 32 * 1024 * 1024:
        raise ValueError("Raw texts exceed 32 MiB.")
    return result

from collections import Counter
import math
from dmw_tool_sdk import read_request, write_result

def tokens(text):
    # Segment labels are structural, not lexical evidence, in query and candidates.
    text = re.sub(r"^\[[^\]]+\]\s*", "", text, flags=re.MULTILINE)
    return re.findall(r"\w+", text.lower(), flags=re.UNICODE)

def main():
    request = read_request()
    units = checked_units(request["inputs"]["units"])
    query = query_text(request["inputs"]["query"])
    counts = [Counter(tokens(row["text"])) for row in units]
    lengths = [sum(count.values()) for count in counts]
    average = sum(lengths) / len(lengths) if lengths else 0
    frequency = Counter(token for count in counts for token in count)
    ranking = []
    # Fixed standard BM25 behaviour: k1=1.2, b=0.75; unique query tokens.
    for row, count, length in zip(units, counts, lengths):
        if request["parameters"]["exclude_exact"] and row["text"] == query:
            continue
        score = 0.0
        for token in sorted(set(tokens(query))):
            tf = count[token]
            if tf and average:
                idf = math.log(1 + (len(units) - frequency[token] + 0.5)
                               / (frequency[token] + 0.5))
                score += idf * tf * 2.2 / (
                    tf + 1.2 * (0.25 + 0.75 * length / average))
        if score > 0:
            ranking.append({"ref": row["ref"], "score": score})
    ranking.sort(key=lambda row: (-row["score"], row["ref"]))
    write_result({"ranking": ranking[:request["parameters"]["depth"]]})

if __name__ == "__main__":
    main()
