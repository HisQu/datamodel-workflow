# /// dmw-tool
# format = "dmw-tool/1"
# item_id = "01a158ba-27e7-7550-a673-1d9c481bb1fd"
# name = "import_document_records"
# description = "Read and check document records from a local JSON Lines file and report findings by line."
# runtime = "python"
# model_use = "none"
#
# [translations."de"]
# name = "import_document_records"
# description = "Liest und prüft Dokumentdatensätze aus einer lokalen JSON-Lines-Datei und meldet Befunde je Zeile."
#
# [inputs.path]
# accepts = ["text"]
# required = true
# description = "Path to a UTF-8 JSON Lines file, relative to the workspace."
#
# [outputs.corpus]
# kind = "corpus_import"
# description = "Accepted document records, without conversion, using the destination's segmentation."
#
# [outputs.report]
# kind = "text"
# description = "Counts and rejected line numbers with reasons; no document contents."
#
# [limits]
# timeout_seconds = 120
# memory_megabytes = 512
# output_megabytes = 128
# ///
# /// script
# requires-python = "==3.12.*"
# dependencies = []
# [tool.uv]
# exclude-newer = "2026-10-20T00:00:00Z"
# ///

"""Validate workspace document records and prepare an all-or-nothing import."""

import json
from pathlib import Path
from dmw_tool_sdk import read_request, write_result, output_folder, file_reference


def reject_constant(value):
    raise ValueError("non-standard JSON number")


def unique_members(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON object member")
        result[key] = value
    return result


def workspace_file(request):
    workspace = request["workspace"]
    if not workspace:
        raise ValueError("A workspace must be opened to this tool by the permission profile.")
    supplied = request["inputs"]["path"]
    if not isinstance(supplied, str) or not supplied.strip():
        raise ValueError("Enter a file path relative to the workspace.")
    relative = Path(supplied)
    if relative.is_absolute() or relative.drive or relative.root:
        raise ValueError("The file path must be relative to the workspace.")
    root = Path(workspace["path"]).resolve(strict=True)
    source = (root / relative).resolve(strict=True)
    if not source.is_relative_to(root):
        raise ValueError("The file path resolves outside the workspace.")
    if not source.is_file():
        raise ValueError("The path must name a regular file inside the workspace.")
    return source


def import_records(source):
    seen = {}
    total = 0
    accepted = 0
    rejected = []
    destination = output_folder("corpus") / "documents.jsonl"
    with source.open("rb") as incoming, destination.open("w", encoding="utf-8", newline="\n") as outgoing:
        for total, raw in enumerate(incoming, 1):
            try:
                record = json.loads(
                    raw.decode("utf-8"),
                    parse_constant=reject_constant,
                    object_pairs_hook=unique_members,
                )
                if not isinstance(record, dict):
                    raise ValueError("expected a document object")
                key = record.get("key")
                if not isinstance(key, str) or not key.strip():
                    raise ValueError("key must be a non-empty string")
                if key in seen:
                    raise ValueError(f"duplicate key; first seen on line {seen[key]}")
                seen[key] = total
                if not isinstance(record.get("text"), str):
                    raise ValueError("text must be a string")
                if not isinstance(record.get("metadata"), dict):
                    raise ValueError("metadata must be an object")
                encoded = json.dumps(record, ensure_ascii=True, allow_nan=False)
            except (ValueError, UnicodeError, RecursionError) as error:
                # Never echo document contents or key values in diagnostics.
                reason = (
                    "invalid JSON"
                    if isinstance(error, json.JSONDecodeError)
                    else "invalid UTF-8"
                    if isinstance(error, UnicodeError)
                    else "JSON nesting is too deep"
                    if isinstance(error, RecursionError)
                    else str(error)
                )
                rejected.append(f"Line {total}: {reason}.")
                continue
            outgoing.write(encoded + "\n")
            accepted += 1
    report = (
        f"Lines checked: {total}. Accepted documents: {accepted}. "
        f"Rejected lines: {len(rejected)}.\n"
    )
    if rejected:
        report += "Import stopped. Correct rejected lines and rerun.\n"
        report += "\n".join(rejected)
    elif accepted == 0:
        report += "Import stopped. No documents were accepted."
    else:
        report += "All lines contain unique document records."
    if rejected or accepted == 0:
        raise SystemExit(report)
    return {
        "corpus": {
            "documents": file_reference(destination),
            "document_count": accepted,
            "segmentation": None,
        },
        "report": report,
    }


def main():
    request = read_request()
    source = workspace_file(request)
    write_result(import_records(source))


if __name__ == "__main__":
    main()
