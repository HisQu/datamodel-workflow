# /// dmw-tool
# format = "dmw-tool/1"
# item_id = "01a2c4a0-5e1d-7a00-8000-000000000001"
# name = "index_place_names"
# description = "Index place names for similarity search with a small local embedding model."
# runtime = "python"
# model_use = "embedding"
#
# [inputs.names]
# label = "Place names"
# accepts = ["text_units"]
# required = true
# description = "The place names to index, each with its own reference."
#
# [inputs.gazetteer]
# label = "Gazetteer"
# accepts = ["item"]
# required = true
# description = "The list of known places and their old spellings."
#
# [outputs.index]
# label = "Search index"
# kind = "derived"
# description = "A fixed index for finding similar place names."
#
# [model]
# location = "local"
# id = "fictional/place-name-embedder"
# revision = "0000000000000000000000000000000000000001"
# dimension = 8
#
# [limits]
# timeout_seconds = 60
# memory_megabytes = 256
# output_megabytes = 16
# ///

# /// script
# requires-python = "==3.12.*"
# dependencies = []
# [tool.uv]
# exclude-newer = "2026-10-20T00:00:00Z"
# ///

"""A fictional tool: it indexes nothing and writes an empty index."""

from dmw_tool import write_output

write_output("index", {"entries": []})
