# /// dmw-tool
# format = "dmw-tool/1"
# item_id = "01a153bc-62c0-7702-84d4-97d07a00935d"
# name = "embed_units"
# description = "Embed text units with v1's sentence-transformers model into a FAISS vector set."
# runtime = "python"
# model_use = "embedding"
#
# [inputs.units]
# accepts = ["text_units"]
# required = true
#
# [outputs.vectors]
# kind = "derived"
#
# [parameters.batch_size]
# type = "integer"
# minimum = 1
# maximum = 512
# default = 64
#
# [parameters.model]
# type = "string"
# pattern = "^[A-Za-z0-9_.-]+(/[A-Za-z0-9_.-]+)?$"
# default = "sentence-transformers/all-mpnet-base-v2"
#
# [limits]
# timeout_seconds = 3600
# memory_megabytes = 4096
# output_megabytes = 1024
# ///
# /// script
# requires-python = ">=3.12"
# dependencies = ["faiss-cpu>=1.8", "numpy>=1.26", "sentence-transformers>=3"]
# ///
"""Embed text units into a vector set: derived data on the host's PC (vector-search V-4, V-5).

Johannes (Q-80 a, f): reuse v1's embedding flow rather than redo it. This keeps v1's
choices (legacy/deps/Embedding/src/embedding/lemma_embedding.py): the sentence-transformers
model all-mpnet-base-v2, L2-normalised vectors, a FAISS inner-product index with IDs, and
text with abbreviations expanded before embedding (the preceding expand_abbreviations
step). Vectors of the same model over the same expanded text equal v1's, so the move is
smooth. What is new is the manifest: it names the model, the dimension and, per vector,
its unit and text hash, so the index is identified by content, not by a folder name.

Upcoming: needs the Python tool runtime (a later work package). The model runs inside the
tool, as in v1, so the runtime must allow its one-time download or provide a local copy;
that work package also settles how model_use = "embedding" is recorded for a local model.
"""

from __future__ import annotations

import hashlib
import json

import faiss
import numpy as np
from dmw_tool_sdk import output_folder, read_request, write_result
from sentence_transformers import SentenceTransformer

VECTOR_SET_KIND = "dmw-vector-set/1"


def main() -> None:
    request = read_request()
    units = request["inputs"]["units"]
    parameters = request["parameters"]
    model = SentenceTransformer(parameters["model"])
    vectors = model.encode(
        [unit["text"] for unit in units],
        batch_size=parameters["batch_size"],
        normalize_embeddings=True,
        show_progress_bar=False,
    ).astype("float32")
    index = faiss.IndexIDMap(faiss.IndexFlatIP(vectors.shape[1]))
    index.add_with_ids(vectors, np.arange(len(units), dtype="int64"))
    folder = output_folder("vectors")
    faiss.write_index(index, str(folder / "index.faiss"))
    manifest = {
        "format": VECTOR_SET_KIND,
        "model": parameters["model"],
        "dimension": int(vectors.shape[1]),
        "normalised": True,
        "units": [
            {"position": position, "unit": unit["unit"], "text_sha256": unit["text_sha256"]}
            for position, unit in enumerate(units)
        ],
    }
    canonical = json.dumps(manifest, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    (folder / "manifest.json").write_text(canonical, encoding="utf-8")
    digest = "sha256:" + hashlib.sha256(canonical.encode()).hexdigest()
    write_result({"vectors": {"kind": VECTOR_SET_KIND, "digest": digest, "manifest": manifest}})


if __name__ == "__main__":
    main()
