# /// dmw-tool
# format = "dmw-tool/1"
# item_id = "01a159ea-48b7-716d-9e8f-6f6d38bc98d0"
# name = "vector_query"
# description = "Find indexed text units similar to the query using the pinned embedding model."
# runtime = "python"
# model_use = "embedding"
#
# [translations."de"]
# name = "vector_query"
# description = "Findet mit dem gebundenen Embedding-Modell indexierte Texteinheiten, die der Suchanfrage ähneln."
# input_labels = {"index" = "Suchindex", "query" = "Suchtext"}
# input_descriptions = {"index" = "Der feste Index, den ein früherer Schritt gebaut hat.", "query" = "Der Text, mit dem verglichen wird; mehrere Texte werden zeilenweise verbunden."}
# setting_labels = {"depth" = "Treffer", "exclude_exact" = "Gleiche Texte auslassen"}
# setting_descriptions = {"depth" = "Wie viele beste Treffer höchstens behalten werden.", "exclude_exact" = "Ob ein Text, der dem Suchtext gleicht, ausgelassen wird."}
# output_labels = {"ranking" = "Rangfolge"}
# output_descriptions = {"ranking" = "Die Texte, die dem Suchtext inhaltlich am nächsten sind, die besten zuerst; ein gleicher Text fällt weg, solange Gleiche Texte auslassen an ist."}
#
# [inputs.index]
# label = "Search index"
# accepts = ["derived"]
# required = true
# description = "The fixed index an earlier step built."
#
# [inputs.query]
# label = "Query"
# accepts = ["text_units", "text"]
# required = true
# description = "The text to compare with; several texts are joined line by line."
#
# [parameters.depth]
# label = "Results"
# type = "integer"
# minimum = 1
# maximum = 100
# default = 100
# description = "How many best matches to keep at most."
#
# [parameters.exclude_exact]
# label = "Skip identical texts"
# type = "boolean"
# default = true
# description = "Whether a text identical to the query is left out."
#
# [outputs.ranking]
# label = "Ranking"
# kind = "item_refs"
# description = "The texts closest in meaning to the query, best first; a text identical to it is left out while Skip identical texts is on."
#
# [model]
# location = "local"
# id = "sentence-transformers/paraphrase-multilingual-mpnet-base-v2"
# revision = "4328cf26390c98c5e3c738b4460a05b95f4911f5"
# dimension = 768
#
# [limits]
# timeout_seconds = 1800
# memory_megabytes = 8192
# output_megabytes = 2
# ///
# /// script
# requires-python = "==3.12.*"
# dependencies = ["embedding[encode,faiss]==0.5.1"]
# [tool.uv]
# exclude-newer = "2026-10-20T00:00:00Z"
# ///

import hashlib
import json

def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")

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

from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
import math
from embedding.cli import main as embedding_main
from dmw_tool_sdk import (
    read_request, write_result, model, model_folder, derived_data,
)

PREPROCESSINGS = {"expanded-whole-document/1", "raw-whole-document/1"}

def main():
    request = read_request()
    value = request["inputs"]["index"]
    manifest = value["manifest"]
    if (value["kind"] != "embedding-index/1"
            or manifest.get("format") != "embedding-index/1"
            or sha(canonical(manifest)) != value["digest"]
            or manifest["model"] != model()
            or manifest["preprocessing"] not in PREPROCESSINGS):
        raise ValueError("Index identity, digest, preprocessing or model mismatch.")
    folder = Path(derived_data(value["digest"])).resolve(strict=True)
    for entry in manifest["files"]:
        relative = PurePosixPath(entry["path"])
        if (relative.is_absolute() or ".." in relative.parts
                or "\\" in entry["path"] or ":" in entry["path"]):
            raise ValueError("Unsafe index sidecar path.")
        path = (folder / entry["path"]).resolve(strict=True)
        if not path.is_relative_to(folder) or sha(path.read_bytes()) != entry["sha256"]:
            raise ValueError("Index sidecar checksum mismatch.")
    candidates = {row["key"]: row for row in manifest["candidates"]}
    if len(candidates) != manifest["document_count"]:
        raise ValueError("Index candidate count mismatch.")
    query = query_text(request["inputs"]["query"])
    excluded = sorted(key for key, row in candidates.items()
                      if request["parameters"]["exclude_exact"]
                      and row["text_sha256"] == sha(query.encode("utf-8")))
    depth = request["parameters"]["depth"]
    if not candidates or not query.strip() or len(excluded) == len(candidates):
        write_result({"ranking": []})
        return
    with TemporaryDirectory() as scratch:
        scratch = Path(scratch)
        query_file, hits_file = scratch / "query.txt", scratch / "hits.json"
        eligible_file = scratch / "eligible.jsonl"
        query_file.write_bytes(query.encode("utf-8"))
        # Exactly this snapshot's units, by the hash of the text the package embedded.
        eligible_file.write_text("".join(
            json.dumps({"document_key": key,
                        "text_sha256": row["embedded_sha256"]}) + "\n"
            for key, row in sorted(candidates.items())), encoding="utf-8")
        arguments = [
            "index", "query", "--index", str(folder / manifest["index"]),
            "--text-file", str(query_file), "--model-cache", str(model_folder()),
            "--eligible", str(eligible_file), "--limit", str(depth),
            "--output", str(hits_file),
        ]
        for key in excluded:
            arguments += ["--exclude", key]
        if embedding_main(arguments) not in (None, 0):
            raise RuntimeError("Embedding query failed.")
        hits = json.loads(hits_file.read_text(encoding="utf-8"))["hits"]
    scores = {}
    for hit in hits:
        key, score = hit["document_key"], hit["score"]
        if (key not in candidates or key in scores or key in excluded
                or not math.isfinite(score)):
            raise ValueError("Invalid, excluded or duplicate dense hit.")
        scores[key] = score
    ranking = [{"ref": candidates[key]["ref"], "score": score}
               for key, score in scores.items()]
    ranking.sort(key=lambda row: (-row["score"], row["ref"]))
    write_result({"ranking": ranking[:depth]})

if __name__ == "__main__":
    main()
