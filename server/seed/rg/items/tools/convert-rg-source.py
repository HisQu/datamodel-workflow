# /// dmw-tool
# format = "dmw-tool/1"
# item_id = "01a17e05-0f00-75e0-8961-abb1bb6a944c"
# name = "convert_rg_source"
# description = "Convert the selected RG source version into document records and report the findings."
# runtime = "python"
# model_use = "none"
#
# [translations."de"]
# name = "convert_rg_source"
# description = "Konvertiert die ausgewählte RG-Quellversion in Dokumentdatensätze und meldet die Befunde."
#
# [inputs.source]
# accepts = ["source_version"]
# required = true
#
# [outputs.corpus]
# kind = "corpus_import"
#
# [outputs.report]
# kind = "text"
#
# [limits]
# timeout_seconds = 900
# memory_megabytes = 1536
# output_megabytes = 256
# ///
# /// script
# requires-python = "==3.13.*"
# dependencies = ["dmw-rg==0.1.0"]
# [tool.uv]
# exclude-newer = "2026-10-20T00:00:00Z"
# ///
# ruff: noqa: ERA001 -- the dmw-tool header is connector metadata, not commented-out code.
"""Local, network-free connector entrypoint for a reviewed RG source update."""

from __future__ import annotations

import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING

from dmw_rg import CONVERTER_VERSION
from dmw_rg.conversion import convert_corpus
from dmw_rg.conversion_output import open_conversion
from dmw_rg.source import SourceError
from dmw_tool_sdk import file_reference, output_folder, read_request, write_result

if TYPE_CHECKING:
    from dmw_rg.output import JsonValue


def source_version(value: object) -> tuple[Path, str]:
    if not isinstance(value, dict) or value.get("format") != "dmw-local-source-version/1":
        message = "Source must be a dmw-local-source-version/1 descriptor."
        raise SystemExit(message)
    directory = value.get("directory")
    if not isinstance(directory, str) or not Path(directory).is_absolute():
        message = "Source directory must be an absolute path to an existing directory."
        raise SystemExit(message)
    source = Path(directory)
    if not source.is_dir():
        message = "Source directory does not exist or is not a directory."
        raise SystemExit(message)
    commit = value.get("commit")
    if not isinstance(commit, str) or not commit.strip():
        message = "Source descriptor must name its commit."
        raise SystemExit(message)
    if not (source / "rg_json").is_dir():
        message = "Source directory has no rg_json directory."
        raise SystemExit(message)
    return source / "rg_json", commit


def finding_counts(manifest: dict[str, JsonValue], field: str) -> dict[str, int]:
    counts = manifest["counts"]
    if isinstance(counts, dict) and isinstance(values := counts.get(field), dict):
        return {name: count for name, count in values.items() if isinstance(count, int)}
    message = f"Converter manifest has no {field} counts."
    raise ValueError(message)


def main() -> None:
    request = read_request()
    source, commit = source_version(request["inputs"]["source"])
    corpus_folder = output_folder("corpus")
    documents = corpus_folder / "documents.jsonl"
    with TemporaryDirectory(prefix="conversion-", dir=corpus_folder) as temporary:
        try:
            manifest = convert_corpus(source, Path(temporary))
        except SourceError as error:
            message = f"RG source conversion stopped: {error}"
            raise SystemExit(message) from error
        conversion = open_conversion(Path(temporary))
        with documents.open("wb") as outgoing:
            for volume in conversion.volumes:
                with volume.documents.path.open("rb") as incoming:
                    shutil.copyfileobj(incoming, outgoing)
        severity_counts = finding_counts(manifest, "findings_by_severity")
        code_counts = finding_counts(manifest, "findings_by_code")
        report = [
            "Conversion completed with error findings; curator review required."
            if severity_counts.get("error", 0)
            else "Conversion completed without error findings.",
            f"Converter version: {CONVERTER_VERSION}",
            f"Source commit: {commit}",
            f"Documents: {conversion.document_count}",
            "Documents by volume:",
            *[f"  {volume.name}: {volume.documents.line_count}" for volume in conversion.volumes],
            "Findings by severity:",
            *[f"  {name}: {severity_counts.get(name, 0)}" for name in ("error", "warning", "info")],
            "Findings by code:",
            *[f"  {name}: {count}" for name, count in sorted(code_counts.items())],
        ]
        document_count = conversion.document_count
    write_result(
        {
            "corpus": {
                "documents": file_reference(documents),
                "document_count": document_count,
                "segmentation": None,
            },
            "report": "\n".join(report) + "\n",
        }
    )


if __name__ == "__main__":
    main()
