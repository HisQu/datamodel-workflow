# /// dmw-tool
# format = "dmw-tool/1"
# item_id = "01a157fb-c0ab-7a7e-8855-ef40f368431e"
# name = "convert_text_documents"
# description = "Convert a folder of TXT, Markdown, HTML, DOCX or PDF files into documents."
# runtime = "python"
# model_use = "none"
#
# [inputs.documents]
# accepts = ["text"]
# required = true
# description = "A folder or file in the PC owner's workspace, by path; files stay on the PC."
#
# [inputs.rules]
# accepts = ["item"]
# required = true
# description = "The reviewed segmentation rules (dmw-text-segmentation/1)."
#
# [outputs.corpus]
# kind = "corpus_import"
#
# [outputs.findings]
# kind = "text"
# description = "Counts, segment sizes and what needs a look, for the person checking the import."
#
# [limits]
# timeout_seconds = 1800
# memory_megabytes = 2048
# output_megabytes = 256
# ///
# /// script
# requires-python = "==3.13.*"
# dependencies = [
#   "dmw-text-corpus==0.1.0",
#   "beautifulsoup4==4.15.0",
#   "soupsieve==3.0.3",
#   "typing-extensions==4.16.0",
#   "charset-normalizer==3.5.2",
#   "mammoth==1.13.0",
#   "cobble==0.1.4",
#   "markdownify==1.2.3",
#   "six==1.17.0",
#   "pdfminer.six==20260107",
#   "cryptography==50.0.2",
#   "cffi==2.1.1",
#   "pycparser==3.11",
# ]
#
# [tool.uv]
# exclude-newer = "2026-10-20T00:00:00Z"
# ///
"""Convert a folder of text documents from the PC owner's workspace into DMW documents.

A thin wrapper around the converter package dmw_text_corpus (tools/text-corpus in the DMW
repository), pinned above to the version reviewed with this tool, together with the
readers its output depends on. The reviewed segmentation rules say how files become
documents and documents become segments. The outputs are the corpus import (each document
with its segment tree, file name, digests and, for PDFs, page map) and the findings,
written for the person who checks them.
"""

from pathlib import Path

from dmw_text_corpus.conversion import convert, input_segmentation
from dmw_text_corpus.rules import rules_from_value
from dmw_tool_sdk import file_reference, output_folder, read_request, write_result


def main() -> None:
    request = read_request()
    workspace = request["workspace"]
    if workspace is None:
        message = (
            "This tool reads a folder of your workspace. Choose a permission profile that "
            'opens one to reviewed tools (item_tools_workspace = "read") under Go live.'
        )
        raise SystemExit(message)
    root = Path(workspace["path"]).resolve()
    named = request["inputs"]["documents"].strip().strip("/")
    source = (root / named).resolve()
    if not source.is_relative_to(root) or not source.exists():
        message = f"{named!r} is no folder or file in the workspace {root}."
        raise SystemExit(message)
    rules = rules_from_value(request["inputs"]["rules"]["content"]["content"])
    documents = output_folder("corpus") / "documents.jsonl"
    findings = convert(source, rules, documents)
    report = findings.report(f"Conversion of `{named or '.'}`")
    if findings.document_count == 0:
        message = f"No documents to import.\n\n{report}"
        raise SystemExit(message)
    write_result(
        {
            "corpus": {
                "documents": file_reference(documents),
                "document_count": findings.document_count,
                "segmentation": input_segmentation(rules),
            },
            "findings": report,
        }
    )


if __name__ == "__main__":
    main()
