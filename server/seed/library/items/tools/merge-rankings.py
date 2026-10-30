# /// dmw-tool
# format = "dmw-tool/1"
# item_id = "01a159ea-48b7-716d-9e8f-6f6fca061c6c"
# name = "merge_rankings"
# description = "Combine two rankings, giving each equal weight."
# runtime = "python"
# model_use = "none"
#
# [translations."de"]
# name = "merge_rankings"
# description = "Führt zwei Ranglisten mit gleicher Gewichtung zusammen."
#
# [inputs.first]
# accepts = ["item_refs"]
# required = true
#
# [inputs.second]
# accepts = ["item_refs"]
# required = true
#
# [parameters.depth]
# type = "integer"
# minimum = 1
# maximum = 100
# default = 100
#
# [parameters.k]
# type = "integer"
# minimum = 1
# maximum = 1000
# default = 60
#
# [parameters.maximum_results]
# type = "integer"
# minimum = 1
# maximum = 200
# default = 100
#
# [outputs.ranking]
# kind = "item_refs"
# description = "Best-first fused references scored as the sum of 1/(k + one-based rank)."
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

import math
from dmw_tool_sdk import read_request, write_result

def main():
    request = read_request()
    parameters = request["parameters"]
    scores = {}
    for name in ("first", "second"):
        ranking = request["inputs"][name]
        if not isinstance(ranking, list) or len(ranking) > 10000:
            raise ValueError("Expected a bounded item_refs ranking.")
        seen = set()
        for row in ranking:
            if (not isinstance(row, dict) or not isinstance(row.get("ref"), str)
                    or not row["ref"] or not isinstance(row.get("score"), (int, float))
                    or isinstance(row["score"], bool) or not math.isfinite(row["score"])
                    or row["ref"] in seen):
                raise ValueError("Ranking references must be unique with finite scores.")
            seen.add(row["ref"])
        # Original scores do not affect RRF; input order defines rank.
        for rank, row in enumerate(ranking[:parameters["depth"]], start=1):
            ref = row["ref"]
            scores[ref] = scores.get(ref, 0.0) + 1.0 / (parameters["k"] + rank)
    result = [{"ref": ref, "score": score} for ref, score in scores.items()]
    result.sort(key=lambda row: (-row["score"], row["ref"]))
    write_result({"ranking": result[:parameters["maximum_results"]]})

if __name__ == "__main__":
    main()
