# /// dmw-tool
# format = "dmw-tool/1"
# item_id = "01a159ea-48b7-716d-9e8f-6f6d38bc98d0"
# name = "vector_query"
# description = "Rank indexed raw texts by cosine similarity using the pinned local model; texts beyond 128 tokens are truncated, without chunk averaging."
# runtime = "python"
# model_use = "embedding"
#
# [inputs.index]
# accepts = ["derived"]
# required = true
# description = "Immutable embedding-index/1 snapshot from embed_units."
#
# [inputs.query]
# accepts = ["text_units", "text"]
# required = true
# description = "Raw subject; multiple text units are joined by one newline without normalisation."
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
# description = "Best-first cosine hits, excluding exact raw-text matches before the depth limit."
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
# dependencies = ["embedding[encode,faiss]==0.5.0"]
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

def main():
    request = read_request()
    value = request["inputs"]["index"]
    manifest = value["manifest"]
    if (value["kind"] != "embedding-index/1"
            or manifest.get("format") != "embedding-index/1"
            or sha(canonical(manifest)) != value["digest"]
            or manifest["model"] != model()
            or manifest["preprocessing"] != "raw/1"):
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
    excluded = {key for key, row in candidates.items()
                if request["parameters"]["exclude_exact"]
                and row["text_sha256"] == sha(query.encode("utf-8"))}
    depth = request["parameters"]["depth"]
    if not candidates or not query.strip() or len(excluded) == len(candidates):
        write_result({"ranking": []})
        return
    # Read every candidate so score ties and exact-match removal have stable cutoffs.
    with TemporaryDirectory() as scratch:
        scratch = Path(scratch)
        query_file, hits_file = scratch / "query.txt", scratch / "hits.json"
        query_file.write_bytes(query.encode("utf-8"))
        code = embedding_main([
            "index", "query", "--index", str(folder / "units.faiss"),
            "--text-file", str(query_file), "--model-cache", str(model_folder()),
            "--limit", str(len(candidates)), "--output", str(hits_file),
        ])
        if code not in (None, 0):
            raise RuntimeError("Embedding query failed.")
        hits = json.loads(hits_file.read_text(encoding="utf-8"))["hits"]
    scores = {}
    for hit in hits:
        key, score = hit["document_key"], hit["score"]
        if key not in candidates or key in scores or not math.isfinite(score):
            raise ValueError("Invalid or duplicate dense hit.")
        scores[key] = score
    ranking = [{"ref": candidates[key]["ref"], "score": score}
               for key, score in scores.items() if key not in excluded]
    ranking.sort(key=lambda row: (-row["score"], row["ref"]))
    write_result({"ranking": ranking[:depth]})

if __name__ == "__main__":
    main()
