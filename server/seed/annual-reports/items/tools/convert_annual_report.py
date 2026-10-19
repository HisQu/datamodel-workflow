# /// dmw-tool
# format = "dmw-tool/1"
# item_id = "01a154bc-e163-715a-b054-d92f592b47df"
# name = "convert_annual_report"
# description = "Convert one annual report PDF into chapter documents and the converter's findings."
# runtime = "python"
# model_use = "none"
#
# [inputs.report]
# accepts = ["workspace_file"]
# required = true
# description = "The PDF, chosen in the PC owner's workspace; it never leaves the PC."
#
# [inputs.sources]
# accepts = ["item"]
# required = true
# description = "The reviewed source list: the reports by SHA-256, and how to convert each."
#
# [outputs.corpus]
# kind = "corpus_import"
#
# [outputs.findings]
# kind = "text"
# description = "What the converter left out or was unsure of, for the person checking it."
#
# [limits]
# timeout_seconds = 1800
# memory_megabytes = 2048
# output_megabytes = 256
# ///
# /// script
# requires-python = "==3.13.*"
# dependencies = [
#   "dmw-annual-reports==1.1.0",
#   "pdfplumber==0.11.10",
#   "pdfminer.six==20260107",
#   "pypdfium2==5.14.0",
#   "pillow==13.0.0",
#   "charset-normalizer==3.5.2",
#   "cryptography==50.0.2",
#   "cffi==2.1.1",
#   "pycparser==3.11",
# ]
#
# [tool.uv]
# exclude-newer = "2026-10-19T00:00:00Z"
# ///
"""Convert one annual report from the PC owner's workspace into DMW chapter documents.

A thin wrapper around the converter package dmw_ar (tools/annual-reports in the DMW
repository), pinned above to the version reviewed with this tool, together with the PDF
libraries its output depends on. The PDF must be one the reviewed source list names: it
is found there by its SHA-256, so the list's settings apply exactly, including the
chapters left out because they are about named persons (Bayer's note 34 among them). The
outputs are the corpus import (one document per chapter, with its pre-cut segments and
page map) and the findings, written for the person who checks them.
"""

import shutil

from dmw_ar.conversion import convert_report_files
from dmw_ar.dmw_import import INPUT_SEGMENTATION, findings_report, write_import_records
from dmw_ar.reading.pdfplumber_reader import PdfplumberReader
from dmw_ar.reports import reports_from_value
from dmw_tool_sdk import file_reference, input_file, output_folder, read_request, write_result


def main() -> None:
    request = read_request()
    report = request["inputs"]["report"]
    sources = reports_from_value(request["inputs"]["sources"]["content"]["content"])
    digest = report["sha256"].removeprefix("sha256:")
    source = next((candidate for candidate in sources if candidate.sha256 == digest), None)
    if source is None:
        message = (
            f"{report['path']} is no report of the source list (SHA-256 {digest}). Add it to "
            "the source list, have that reviewed, and run the step again."
        )
        raise SystemExit(message)
    conversion = output_folder("conversion")
    convert_report_files([(source, input_file("report"))], conversion, PdfplumberReader())
    documents = output_folder("corpus") / "documents.jsonl"
    count = write_import_records(conversion, source.id, documents)
    findings = findings_report(conversion, source)
    shutil.rmtree(conversion)
    write_result(
        {
            "corpus": {
                "documents": file_reference(documents),
                "document_count": count,
                "segmentation": INPUT_SEGMENTATION,
            },
            "findings": findings,
        }
    )


if __name__ == "__main__":
    main()
