# /// dmw-tool
# format = "dmw-tool/1"
# item_id = "01a159ea-48b7-716d-9e8f-6f6cea96c77e"
# name = "embed_units"
# description = "Index text units for similarity search with the pinned embedding model; expand abbreviations if requested."
# runtime = "python"
# model_use = "embedding"
#
# [translations."de"]
# name = "embed_units"
# description = "Indexiert Texteinheiten für die Ähnlichkeitssuche mit dem gebundenen Embedding-Modell und schreibt auf Wunsch Abkürzungen aus."
# input_labels = {"units" = "Texte"}
# input_descriptions = {"units" = "Die zu indizierenden Texte, jeder mit eigener Referenz."}
# setting_labels = {"expand_abbreviations" = "Abkürzungen ausschreiben"}
# setting_descriptions = {"expand_abbreviations" = "Ob Abkürzungen vor dem Indizieren ausgeschrieben werden."}
# output_labels = {"index" = "Suchindex"}
# output_descriptions = {"index" = "Ein fester Index zum Finden ähnlicher Texte; er hält das Embedding-Modell, die Vorbereitung der Texte und die Abkürzungstabelle fest."}
#
# [inputs.units]
# label = "Texts"
# accepts = ["text_units"]
# required = true
# description = "The texts to index, each with its own reference."
#
# [parameters.expand_abbreviations]
# label = "Write out abbreviations"
# type = "boolean"
# default = true
# description = "Whether abbreviations are written out before indexing."
#
# [outputs.index]
# label = "Search index"
# kind = "derived"
# description = "A fixed index for finding similar texts; it records the embedding model, how the texts were prepared and the abbreviation table."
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
from tempfile import TemporaryDirectory, mkdtemp
import os
import shutil
import time
from embedding.cli import main as embedding_main
from dmw_tool_sdk import (
    read_request, write_result, model, model_folder,
    derived_data, derived_work_folder,
)

# The package's CLI gives one vector per whole text (the model reads its first 128
# tokens). Sub-entry vectors and selection_logic are Python-API only in embedding 0.5.1;
# the aggregation is recorded so an index built either way is never mistaken for the other.
AGGREGATION = "whole-document"
INDEX_FILE, MANIFEST_FILE = "units.faiss", "units.manifest.json"
SOURCES_FILE, SUMMARY_FILE = "units.sources.json", "units.summary.json"
# A run lasts at most the tool's timeout (1800 s). A copy untouched for twice that is
# neither published nor read nor written by a running run.
STALE_SECONDS = 3600

def latest_index(work):
    """The index folder the last run published, marked in use; or None."""
    pointer = work / "current.json"
    if not pointer.exists():
        return None
    folder = work / "revisions" / json.loads(pointer.read_text(encoding="utf-8"))["folder"]
    if not (folder / INDEX_FILE).exists():
        return None
    os.utime(folder)
    return folder

def publish(work, folder):
    """Point later runs at `folder`. Each run updates a copy of its own, so a concurrent
    run never changes the files another run reads; stale copies are pruned."""
    staged = work / f"current.{folder.name}.json"
    staged.write_text(json.dumps({"folder": folder.name}), encoding="utf-8")
    os.replace(staged, work / "current.json")
    now = time.time()
    for old in (work / "revisions").iterdir():
        if old != folder and now - old.stat().st_mtime > STALE_SECONDS:
            shutil.rmtree(old, ignore_errors=True)

def holds(folder, sources):
    """Whether the index in `folder` was built from exactly these units."""
    path = folder / SOURCES_FILE
    return path.exists() and json.loads(path.read_text(encoding="utf-8")) == sources

def recorded(folder):
    """The package's summary of the index, and the SHA-256 of each embedded text."""
    summary = json.loads((folder / SUMMARY_FILE).read_text(encoding="utf-8"))
    return summary, json.loads((folder / MANIFEST_FILE).read_text(encoding="utf-8"))["documents"]

def update_index(folder, previous, units, candidates, sources, identity, preprocessing, expand):
    """Embed new and changed units into a copy of `previous` and drop the ones no longer
    named (the package's incremental update)."""
    if previous is not None:
        shutil.copytree(previous, folder, dirs_exist_ok=True)
    manifest_file = folder / MANIFEST_FILE
    existing = manifest_file.exists()
    with TemporaryDirectory() as scratch:
        scratch = Path(scratch)
        documents = scratch / "documents.jsonl"
        with documents.open("w", encoding="utf-8", newline="\n") as handle:
            for row, candidate in zip(units, candidates):
                document = {
                    "document_key": candidate["key"],
                    "project_id": "text_units", "corpus_id": "text_units",
                    "document_id": candidate["key"],
                    "revision": row["ref"], "text": row["text"],
                }
                handle.write(canonical(document).decode("utf-8") + "\n")
        report = scratch / "report.json"
        arguments = [
            "index", "update" if existing else "build",
            "--backend", "faiss", "--device", "cpu",
            "--model-cache", str(model_folder()),
            "--model-id", identity["id"], "--model-revision", identity["revision"],
            "--documents", str(documents), "--index", str(folder / INDEX_FILE),
            "--preprocessing-version", preprocessing, "--output", str(report),
        ]
        if expand:
            arguments.append("--expand-abbreviations")
        if existing:
            indexed = json.loads(manifest_file.read_text(encoding="utf-8"))["documents"]
            removals = scratch / "remove.txt"
            removals.write_text("".join(f"{key}\n" for key in sorted(set(indexed) - set(sources))),
                                encoding="utf-8")
            arguments += ["--remove-file", str(removals)]
        if embedding_main(arguments) not in (None, 0):
            raise RuntimeError("Embedding index update failed.")
        report_index = json.loads(report.read_text(encoding="utf-8"))["index"]
    if set(json.loads(manifest_file.read_text(encoding="utf-8"))["documents"]) != set(sources):
        raise ValueError("The index does not hold exactly the given units.")
    # Index identity excludes host paths and per-run encoded/reused counts.
    summary = {key: report_index[key] for key in (
        "index_revision", "document_count", "model_id", "model_version", "dimension",
        "preprocessing_version", "abbreviation_table", "package",
    )}
    (folder / SUMMARY_FILE).write_text(json.dumps(summary, sort_keys=True), encoding="utf-8")
    (folder / SOURCES_FILE).write_text(json.dumps(sources, sort_keys=True), encoding="utf-8")

def main():
    request = read_request()
    units = checked_units(request["inputs"]["units"])
    expand = request["parameters"]["expand_abbreviations"]
    preprocessing = ("expanded-" if expand else "raw-") + AGGREGATION + "/1"
    identity = model()
    # One persistent index per model and preprocessing (an adapter namespace, not project
    # metadata): the package's incremental update reuses every unchanged vector.
    cache_key = hashlib.sha256(canonical({
        "model": identity, "preprocessing": preprocessing, "backend": "faiss/Flat",
    })).hexdigest()
    work = Path(derived_work_folder("index_" + cache_key))
    (work / "revisions").mkdir(parents=True, exist_ok=True)
    # Use stable item keys inside the package, and keep exact VersionRefs in the manifest.
    candidates = []
    for row in units:
        key = row["ref"].split("@", 1)[0]
        candidates.append({"key": key, "ref": row["ref"],
                           "text_sha256": row["text_sha256"]})
    if len({row["key"] for row in candidates}) != len(candidates):
        raise ValueError("Two versions of one unit cannot share an index.")
    sources = {row["key"]: [row["ref"], row["text_sha256"]] for row in candidates}
    index_folder, summary = None, None
    if units:
        index_folder = latest_index(work)
        if index_folder is None or not holds(index_folder, sources):
            previous, index_folder = index_folder, Path(mkdtemp(dir=work / "revisions"))
            try:
                update_index(index_folder, previous, units, candidates, sources,
                             identity, preprocessing, expand)
            except BaseException:
                shutil.rmtree(index_folder, ignore_errors=True)
                raise
            publish(work, index_folder)
        summary, embedded = recorded(index_folder)
        for candidate in candidates:
            candidate["embedded_sha256"] = embedded[candidate["key"]]
    files = []
    for path in sorted(index_folder.rglob("*") if index_folder else ()):
        if path.is_symlink():
            raise ValueError("Index sidecars must not be symbolic links.")
        if path.is_file():
            files.append({"path": path.relative_to(index_folder).as_posix(),
                          "sha256": sha(path.read_bytes())})
    manifest = {
        "format": "embedding-index/1", "model": identity,
        "preprocessing": preprocessing, "aggregation": AGGREGATION,
        "index": INDEX_FILE, "document_count": len(candidates),
        "candidates": candidates, "summary": summary, "files": files,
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
