# /// dmw-tool
# format = "dmw-tool/1"
# item_id = "01a158ba-27e7-7550-a673-1d9c481bb1fd"
# name = "import_document_records"
# description = "Read document records from a file in the workspace and hand them to DMW, which checks them when it proposes the import."
# runtime = "python"
# model_use = "none"
#
# [translations."de"]
# name = "import_document_records"
# description = "Liest Dokumentdatensätze aus einer Datei im Arbeitsverzeichnis und übergibt sie DMW, das sie beim Vorschlag prüft."
# input_labels = {"path" = "Datensatzdatei"}
# input_descriptions = {"path" = "Die Datei im Arbeitsverzeichnis mit den Dokumentdatensätzen, ein Datensatz je Zeile, wie DMW sie exportiert."}
# output_labels = {"corpus" = "Dokumente", "report" = "Bericht"}
# output_descriptions = {"corpus" = "Die Dokumentdatensätze wie gelesen; DMW prüft sie beim Vorschlag des Imports gegen das Korpus.", "report" = "Wie viele Datensätze gelesen wurden; keine Dokumentinhalte."}
#
# [inputs.path]
# label = "Records file"
# accepts = ["text"]
# required = true
# description = "The file in the workspace that holds the document records, one record per line, as DMW exports them."
#
# [outputs.corpus]
# label = "Documents"
# kind = "corpus_import"
# description = "The document records as read; DMW checks them against the corpus when it proposes the import."
#
# [outputs.report]
# label = "Report"
# kind = "text"
# description = "How many records were read; no document contents."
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

"""Hand a workspace file of document records to DMW. DMW's corpus import is the only validator
of the records (CP-15): it checks them, with the corpus's segmentation, when it proposes the
import, and the review shows its findings. This tool claims nothing about them."""

import shutil
from pathlib import Path
from dmw_tool_sdk import read_request, write_result, output_folder, file_reference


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
    destination = output_folder("corpus") / "documents.jsonl"
    shutil.copyfile(source, destination)
    with source.open("rb") as incoming:
        read = sum(1 for line in incoming if line.strip())
    if read == 0:
        raise SystemExit("The file holds no document records.")
    report = (
        f"Records read: {read}. DMW checks them against the corpus when it proposes the "
        "import; the review shows what it found."
    )
    return {
        "corpus": {
            "documents": file_reference(destination),
            "document_count": read,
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
