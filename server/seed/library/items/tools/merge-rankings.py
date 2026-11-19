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
# input_labels = {"first" = "Erste Rangfolge", "second" = "Zweite Rangfolge"}
# input_descriptions = {"first" = "Eine Rangfolge, die besten zuerst.", "second" = "Die andere Rangfolge, die besten zuerst; sie kann Texte enthalten, die die erste nicht hat."}
# setting_labels = {"depth" = "Gelesene Plätze", "k" = "Glättung", "maximum_results" = "Treffer"}
# setting_descriptions = {"depth" = "Wie viele der oberen Plätze jeder Rangfolge zusammengeführt werden.", "k" = "Wie viel weniger ein unterer Platz zählt als ein oberer; ein größerer Wert lässt die Plätze gleichmäßiger zählen.", "maximum_results" = "Wie viele zusammengeführte Treffer höchstens behalten werden."}
# output_labels = {"ranking" = "Gemeinsame Rangfolge"}
# output_descriptions = {"ranking" = "Beide Rangfolgen mit gleichem Gewicht zusammengeführt, die besten zuerst."}
#
# [inputs.first]
# label = "First ranking"
# accepts = ["item_refs"]
# required = true
# description = "One ranking, best first."
#
# [inputs.second]
# label = "Second ranking"
# accepts = ["item_refs"]
# required = true
# description = "The other ranking, best first; it may hold texts the first does not."
#
# [parameters.depth]
# label = "Places read"
# type = "integer"
# minimum = 1
# maximum = 100
# default = 100
# description = "How many top places of each ranking are combined."
#
# [parameters.k]
# label = "Smoothing"
# type = "integer"
# minimum = 1
# maximum = 1000
# default = 60
# description = "How much less a lower place counts than a higher one; a larger value makes the places count more evenly."
#
# [parameters.maximum_results]
# label = "Results"
# type = "integer"
# minimum = 1
# maximum = 200
# default = 100
# description = "How many combined results to keep at most."
#
# [outputs.ranking]
# label = "Combined ranking"
# kind = "item_refs"
# description = "Both rankings combined with equal weight, best first."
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
