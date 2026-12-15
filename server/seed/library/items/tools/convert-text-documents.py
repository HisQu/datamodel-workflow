# /// dmw-tool
# format = "dmw-tool/1"
# item_id = "01a17af9-081d-72ed-bd7f-bcfb0bbc4849"
# name = "convert_text_documents"
# description = "Convert TXT, Markdown, HTML, DOCX and PDF files from the selected source version."
# runtime = "python"
# model_use = "none"
#
# [translations."de"]
# name = "convert_text_documents"
# description = "Konvertiert TXT-, Markdown-, HTML-, DOCX- und PDF-Dateien der ausgewählten Quellversion."
# input_labels = {"documents" = "Quelldateien", "rules" = "Segmentierungsregeln"}
# input_descriptions = {"documents" = "Die Quellversion, die konvertiert wird: ein hochgeladener Ordner oder ein Repository.", "rules" = "Die geprüften Regeln, die jedes Dokument in Einträge und Abschnitte teilen."}
# output_labels = {"corpus" = "Dokumente", "findings" = "Befunde"}
# output_descriptions = {"corpus" = "Die konvertierten Dokumente, zum Import ins Korpus vorgeschlagen.", "findings" = "Anzahlen, Abschnittsgrößen und was genauer anzusehen ist, für die Person, die den Import prüft."}
#
# [inputs.documents]
# label = "Source files"
# accepts = ["source_version"]
# required = true
# description = "The source version to convert: an uploaded folder or a repository."
#
# [inputs.rules]
# label = "Segmentation rules"
# accepts = ["item"]
# required = true
# description = "The reviewed rules that split each document into entries and segments."
#
# [outputs.corpus]
# label = "Documents"
# kind = "corpus_import"
# description = "The converted documents, proposed for import into the corpus."
#
# [outputs.findings]
# label = "Findings"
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
#   "dmw-text-corpus==0.2.0",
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
"""Convert the text documents of a hosted source version into DMW documents.

A thin wrapper around the converter package dmw_text_corpus (tools/text-corpus in the DMW
repository), pinned above to the version reviewed with this tool, together with the
readers its output depends on. The connector stages the files of the bound source version
for this run and checks each against its commit (content.md D-18); the tool reads only
them. The reviewed segmentation rules say how files become documents and documents become
segments. The outputs are the corpus import (each document with its segment tree, file
name, digests and, for PDFs, the page map) and the findings, written for the person who
checks them.
"""

import json
from pathlib import Path

from dmw_text_corpus.conversion import convert, input_segmentation
from dmw_text_corpus.findings import FindingCode, Findings
from dmw_text_corpus.rules import RulesError, rules_from_value
from dmw_tool_sdk import (
    file_reference,
    output_folder,
    read_request,
    report_progress,
    write_result,
)


def staged_directory(value: object) -> Path:
    """The run folder's copy of the source version's files."""
    if not isinstance(value, dict) or value.get("format") != "dmw-local-source-version/1":
        message = "The documents must be a staged source version (dmw-local-source-version/1)."
        raise SystemExit(message)
    directory = value.get("directory")
    if not isinstance(directory, str) or not Path(directory).is_dir():
        message = "The staged source version has no folder of files."
        raise SystemExit(message)
    return Path(directory)


NAMED_LEFT_OUT = 5
"""Skipped files the sentence names; the rest are counted."""


def left_out_sentence(findings: Findings) -> str:
    """One sentence naming the files of a type the rules don't read, or "" for none."""
    skipped = [f.where for f in findings.findings if f.code is FindingCode.FILE_SKIPPED]
    if not skipped:
        return ""
    rest = len(skipped) - NAMED_LEFT_OUT
    named = ", ".join(skipped[:NAMED_LEFT_OUT]) + (f" and {rest} more" if rest > 0 else "")
    noun = "file" if len(skipped) == 1 else "files"
    return (
        f"Left out {len(skipped)} {noun} of a type this import doesn't read "
        f"(it reads {', '.join(sorted(findings.rules.file_suffixes))}): {named}."
    )


def conversion_title(findings: Findings) -> str:
    """The findings' heading, naming the files converted, not the source version's id."""
    names = [Path(summary.path).name for summary in findings.files]
    if not names:
        return "Conversion of the upload"
    if len(names) == 1:
        return f"Conversion of {names[0]}"
    rest = len(names) - 1
    return f"Conversion of {names[0]} and {rest} more {'file' if rest == 1 else 'files'}"


def nothing_to_import(findings: Findings, left_out: str) -> str:
    """Why no document came out, and what helps instead of trying again."""
    unreadable = any(f.code is FindingCode.FILE_UNREADABLE for f in findings.findings)
    if not findings.files and not unreadable:
        return (
            "No document to import: none of the files is a type this import reads. "
            f"Trying again won't help; upload files of a type it reads instead. {left_out}"
        ).rstrip()
    return (
        "No document to import: the files hold no text DMW can read, such as scans "
        "without a text layer or damaged files. Trying again won't help; upload other "
        "files, or run text recognition (OCR) outside DMW and upload its text. "
        f"{left_out}"
    ).rstrip()


SAMPLE_CHARACTERS = 3000
"""How much of the largest document the findings show when the segments look poor."""


def looks_poor(findings: Findings) -> bool:
    """No level above the last cut anything (flat paragraphs), or a segment is above the
    rules' size bound: the segments likely miss the text's structure."""
    upper = {level.segment_type for level in findings.rules.levels[:-1]}
    flat = bool(upper) and not upper & findings.segment_sizes.keys()
    return flat or any(f.code is FindingCode.SEGMENT_LARGE for f in findings.findings)


def poor_segments_note(documents: Path) -> str:
    """The sentence that says the segments look poor, and the opening of the largest
    document with its line breaks, which a person or an agent can read the structure from."""
    key, text = "", ""
    with documents.open(encoding="utf-8") as lines:
        for line in lines:
            record = json.loads(line)
            if len(record["text"]) > len(text):
                key, text = record["key"], record["text"]
    sample = text[:SAMPLE_CHARACTERS].replace("```", "'''")
    return (
        "The segments look poor: the rules found little of the text's structure. "
        'To let an agent propose better rules, choose "Switch process schema…", open '
        '"DMW basis · Corpus" and pick "Improve the segmentation"; it keeps this upload.\n\n'
        f"### Text sample (the opening of {key})\n\n```text\n{sample}\n```"
    )


def main() -> None:
    request = read_request()
    documents_input = request["inputs"]["documents"]
    source = staged_directory(documents_input)
    try:
        rules = rules_from_value(request["inputs"]["rules"]["content"]["content"])
    except RulesError as error:
        message = (
            f"The segmentation rules can't be used: {error}. If an agent proposed them, run "
            '"Propose segmentation rules" again and say in its comment what to fix.'
        )
        raise SystemExit(message) from error
    documents = output_folder("corpus") / "documents.jsonl"
    # The Thread's step shows the files converted of all as a progress bar (F67).
    findings = convert(source, rules, documents, progress=report_progress)
    report = findings.report(conversion_title(findings))
    left_out = left_out_sentence(findings)
    if findings.document_count == 0:
        # Nothing to import is no passing failure: the first sentence says what helps.
        message = f"{nothing_to_import(findings, left_out)}\n\n{report}"
        raise SystemExit(message)
    if left_out:
        report = f"{left_out}\n\n{report}"
    if looks_poor(findings):
        report = f"{report}\n{poor_segments_note(documents)}\n"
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
