# /// dmw-tool
# format = "dmw-tool/1"
# item_id = "01a153bc-62c0-7702-84d4-97d11c94f3b9"
# name = "vector_query"
# description = "Rank candidate units by similarity to the query, as v1 chose few-shot examples."
# runtime = "python"
# model_use = "none"
#
# [inputs.candidates]
# accepts = ["derived"]
# required = true
#
# [inputs.query]
# accepts = ["derived"]
# required = true
#
# [outputs.ranked]
# kind = "item_refs"
#
# [parameters.aggregate]
# type = "enum"
# values = ["max", "mean"]
# default = "mean"
#
# [parameters.exclude_same_unit]
# type = "boolean"
# default = true
#
# [parameters.k]
# type = "integer"
# minimum = 1
# maximum = 100
# default = 5
#
# [limits]
# timeout_seconds = 300
# memory_megabytes = 2048
# output_megabytes = 4
# ///
# /// script
# requires-python = ">=3.12"
# dependencies = ["faiss-cpu>=1.8", "numpy>=1.26"]
# ///
"""Rank candidates by cosine similarity to a query (vector-search V-6, V-7).

v1's few-shot retrieval (legacy/pipelines/NER/src/ner/scripts/example_retrieval.py): the
query is the mean of its units' vectors; the candidates go into a small FAISS
inner-product index; the top k are kept, the query's own unit skipped. "max" is the other
aggregate: each candidate scores its best match with any query unit. Ties are broken by
the unit reference, so equal inputs give equal rankings.

Upcoming: needs the Python tool runtime. Both inputs are vector sets made by embed_units;
the runtime gives each as its manifest plus the folder holding index.faiss.
"""

from __future__ import annotations

import faiss
import numpy as np
from dmw_tool_sdk import input_folder, read_request, write_result


def vectors_of(name: str) -> tuple[np.ndarray, list[str]]:
    index = faiss.read_index(str(input_folder(name) / "index.faiss"))
    units = read_request()["inputs"][name]["manifest"]["units"]
    positions = [unit["position"] for unit in units]
    vectors = np.stack([index.reconstruct(position) for position in positions])
    return vectors.astype("float32"), [unit["unit"] for unit in units]


def main() -> None:
    parameters = read_request()["parameters"]
    query, query_units = vectors_of("query")
    candidates, candidate_units = vectors_of("candidates")
    if parameters["aggregate"] == "mean":
        scores = candidates @ query.mean(axis=0)
    else:
        scores = (candidates @ query.T).max(axis=1)
    excluded = set(query_units) if parameters["exclude_same_unit"] else set()
    ranked = sorted(
        (
            (-float(score), unit)
            for score, unit in zip(scores, candidate_units, strict=True)
            if unit not in excluded
        ),
    )[: parameters["k"]]
    write_result({"ranked": [{"ref": unit, "score": -score} for score, unit in ranked]})


if __name__ == "__main__":
    main()
