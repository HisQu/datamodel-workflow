# /// dmw-tool
# format = "dmw-tool/1"
# item_id = "01a159ea-48b7-716d-9e8f-6f6cea96c77e"
# name = "embed_units"
# description = "Index raw text units with the pinned local model; texts beyond 128 tokens are truncated, without chunk averaging."
# runtime = "python"
# model_use = "embedding"
#
# [inputs.units]
# accepts = ["text_units"]
# required = true
# description = "Raw candidate texts with unique unit references and verified text_sha256."
#
# [outputs.index]
# kind = "derived"
# description = "Immutable embedding-index/1 snapshot with model, candidates and file checksums."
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

from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
from embedding.cli import main as embedding_main
from dmw_tool_sdk import (
    read_request, write_result, model, model_folder,
    derived_data, derived_work_folder,
)

def main():
    units = checked_units(read_request()["inputs"]["units"])
    identity = model()
    # Adapter namespaces, not project metadata. Document keys retain the exact refs.
    # A changed membership uses a fresh cache so removed documents cannot survive.
    membership = sorted(row["ref"].split("@", 1)[0] for row in units)
    cache_key = hashlib.sha256(canonical({
        "membership": membership, "model": identity, "preprocessing": "raw/1"
    })).hexdigest()
    work = Path(derived_work_folder("index_" + cache_key))
    index_folder = work / "index"
    index_folder.mkdir(parents=True, exist_ok=True)
    # Use stable item keys inside the package, and keep exact VersionRefs in the manifest.
    candidates = []
    for row in units:
        key = row["ref"].split("@", 1)[0]
        candidates.append({"key": key, "ref": row["ref"],
                           "text_sha256": row["text_sha256"]})
    if len({row["key"] for row in candidates}) != len(candidates):
        raise ValueError("Two versions of one unit cannot share an index.")
    summary = None
    if units:
        with TemporaryDirectory(dir=work) as scratch:
            scratch = Path(scratch)
            documents = scratch / "documents.jsonl"
            with documents.open("w", encoding="utf-8", newline="\n") as handle:
                for row, candidate in zip(units, candidates):
                    document = {
                        "document_key": candidate["key"],
                        "project_id": "text_units", "corpus_id": cache_key,
                        "document_id": candidate["key"],
                        "revision": row["ref"], "text": row["text"],
                    }
                    handle.write(canonical(document).decode("utf-8") + "\n")
            report = scratch / "report.json"
            code = embedding_main([
                "index", "update", "--backend", "faiss", "--device", "cpu",
                "--model-cache", str(model_folder()),
                "--model-id", identity["id"], "--model-revision", identity["revision"],
                "--documents", str(documents),
                "--index", str(index_folder / "units.faiss"),
                "--preprocessing-version", "raw/1", "--output", str(report),
            ])
            if code not in (None, 0):
                raise RuntimeError("Embedding index update failed.")
            report_summary = json.loads(report.read_text(encoding="utf-8"))
            # Index identity excludes host paths and per-run encoded/reused counts.
            summary = {key: report_summary["index"][key] for key in (
                "index_revision", "document_count", "model_id", "model_version",
                "dimension", "preprocessing_version",
            )}
    files = []
    for path in sorted(index_folder.rglob("*")):
        if path.is_symlink():
            raise ValueError("Index sidecars must not be symbolic links.")
        if path.is_file():
            files.append({"path": path.relative_to(index_folder).as_posix(),
                          "sha256": sha(path.read_bytes())})
    manifest = {
        "format": "embedding-index/1", "model": identity,
        "preprocessing": "raw/1", "index": "units.faiss",
        "document_count": len(candidates), "candidates": candidates,
        "summary": summary, "files": files,
    }
    digest = sha(canonical(manifest))
    snapshot = Path(derived_data(digest))
    snapshot.mkdir(parents=True, exist_ok=True)
    for entry in files:
        source = index_folder / entry["path"]
        target = snapshot / entry["path"]
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            if sha(target.read_bytes()) != entry["sha256"]:
                raise ValueError("Existing immutable snapshot is corrupt.")
        else:
            shutil.copyfile(source, target)
    write_result({"index": {"kind": "embedding-index/1",
                            "digest": digest, "manifest": manifest}})

if __name__ == "__main__":
    main()
