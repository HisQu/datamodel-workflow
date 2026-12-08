# /// dmw-tool
# format = "dmw-tool/1"
# item_id = "01a257cc-b63f-7335-bd94-30970a21cc6f"
# name = "split_letters"
# description = "Split the pages of a scanned letter book into one text unit per letter."
# runtime = "python"
# model_use = "none"
#
# [inputs.scan]
# label = "Scan"
# accepts = ["text_units"]
# required = true
# description = "The pages of the scanned letter book."
#
# [outputs.letters]
# label = "Letters"
# kind = "text_units"
# description = "One text unit per letter, in the order of the book."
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

"""A fictional tool: a new letter starts at each line that opens with "Dear"."""

from dmw_tool import read_input, write_output

text = "\n".join(page["text"] for page in read_input("scan"))
letters = ["Dear" + part for part in text.split("\nDear")[1:]]
write_output("letters", [{"text": letter} for letter in letters])
