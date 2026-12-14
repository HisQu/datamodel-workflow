# /// dmw-tool
# format = "dmw-tool/1"
# item_id = "01a275dd-3222-7147-9db1-c22968d7d75f"
# name = "stage_segmentation_rules"
# description = "Take the rules value from an agent's reply, check it, and hand it on as a new version of the project's segmentation rules item."
# runtime = "python"
# model_use = "none"
#
# [translations."de"]
# name = "stage_segmentation_rules"
# description = "Übernimmt die Regeln aus der Antwort eines Agenten, prüft sie und gibt sie als neue Version des Segmentierungsregel-Elements des Projekts weiter."
# input_labels = {"proposal" = "Vorschlag", "rules" = "Segmentierungsregeln"}
# input_descriptions = {"proposal" = "Die Antwort des Agenten: was er geändert hat und warum, dann die Regeln als JSON-Codeblock.", "rules" = "Die geltenden Segmentierungsregeln des Projekts."}
# output_labels = {"rules" = "Vorgeschlagene Regeln"}
# output_descriptions = {"rules" = "Die geprüften Regeln als neue Version des Segmentierungsregel-Elements."}
#
# [inputs.proposal]
# label = "Proposal"
# accepts = ["text"]
# required = true
# description = "The agent's reply: what it changed and why, then the rules as a JSON code block."
#
# [inputs.rules]
# label = "Segmentation rules"
# accepts = ["item"]
# required = true
# description = "The project's current segmentation rules."
#
# [outputs.rules]
# label = "Proposed rules"
# kind = "item"
# description = "The checked rules, as a new version of the segmentation rules item."
#
# [limits]
# timeout_seconds = 60
# memory_megabytes = 256
# output_megabytes = 1
# ///
# /// script
# requires-python = "==3.13.*"
# dependencies = []
#
# [tool.uv]
# exclude-newer = "2026-10-20T00:00:00Z"
# ///
"""Stage an agent's proposed segmentation rules as a new version of the rules item.

"Propose segmentation rules" answers in plain words and then with the whole rules value as
one JSON code block. This tool takes the last such block, checks that it is a rules value
of the format with its parts, and outputs the project's rules item with that value as its
content, which its step proposes as a change set; "Convert with the proposed rules" reads
it in full next. A reply without such a value stops here with a sentence that says what to
do.
"""

import json
import re
from typing import Any

from dmw_tool_sdk import read_request, write_result

RULES_FORMAT = "dmw-text-segmentation/1"
RULES_PARTS = ("format", "file_suffixes", "documents", "levels", "sizes")
_JSON_BLOCK = re.compile(r"```json[^\n]*\n(.*?)\n```", re.DOTALL)
AGAIN = (
    'Run "Propose segmentation rules" again and say in its comment what to fix, '
    "or leave the current rules."
)


def proposed_rules(reply: str) -> object:
    """The value of the reply's last JSON code block; `SystemExit` with what to do if none."""
    blocks = _JSON_BLOCK.findall(reply)
    if not blocks:
        message = f"The agent's reply holds no rules as a JSON code block. {AGAIN}"
        raise SystemExit(message)
    try:
        value = json.loads(blocks[-1])
    except json.JSONDecodeError as error:
        message = f"The agent's rules are not valid JSON ({error.msg}). {AGAIN}"
        raise SystemExit(message) from error
    if isinstance(value, dict) and "format" not in value and isinstance(value.get("content"), dict):
        # The whole rules item, as the agent was shown it: its rules are its content.
        value = value["content"]
    missing = [part for part in RULES_PARTS if not isinstance(value, dict) or part not in value]
    if missing or value.get("format") != RULES_FORMAT or not value.get("levels"):
        named = ", ".join(missing) or "format or levels"
        message = f"The agent's rules do not fit {RULES_FORMAT} ({named}). {AGAIN}"
        raise SystemExit(message)
    return value


def staged_item(current: dict[str, Any], rules: object) -> dict[str, Any]:
    """The rules item with `rules` as its content, as a new version of the same item."""
    content = dict(current["content"])
    content["content"] = rules
    return {"ref": current.get("ref"), "kind": current["kind"], "content": content}


def main() -> None:
    request = read_request()
    rules = proposed_rules(request["inputs"]["proposal"])
    write_result({"rules": staged_item(request["inputs"]["rules"], rules)})


if __name__ == "__main__":
    main()
