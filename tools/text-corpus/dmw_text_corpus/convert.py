"""Command line: convert a folder (or one file) of text documents into a corpus import.

    uv run python -m dmw_text_corpus.convert --source ../../.local/text-corpus/plays \
        --output-directory ../../.local/text-corpus/converted [--rules rules.json]

`--rules` names a `dmw-text-segmentation/1` file, or the seed's artifact file that holds
one (`server/seed/text-corpus/items/artifacts/segmentation-rules.json`); without it the
default rules apply. The output directory must be new or empty.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from dmw_text_corpus.conversion import (
    DOCUMENTS_FILE_NAME,
    FINDINGS_FILE_NAME,
    SEGMENTATION_FILE_NAME,
    convert,
    input_segmentation,
)
from dmw_text_corpus.output import json_file_bytes
from dmw_text_corpus.rules import RulesError, default_rules_value, rules_from_value

ARTIFACT_FORMAT = "dmw-artifact/1"


def rules_value_of_file(path: Path) -> object:
    """The rules in a rules file, or in a DMW artifact file that holds them."""
    value = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(value, dict) and value.get("format") == ARTIFACT_FORMAT:
        return value.get("content")
    return value


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Convert text documents into a DMW corpus import.")
    parser.add_argument("--source", type=Path, required=True, help="A folder or one file.")
    parser.add_argument("--output-directory", type=Path, required=True)
    parser.add_argument("--rules", type=Path, help="dmw-text-segmentation/1 rules (JSON).")
    parsed = parser.parse_args(arguments)
    output: Path = parsed.output_directory
    if output.exists() and any(output.iterdir()):
        sys.stderr.write(f"error: {output} is not empty\n")
        return 1
    try:
        rules = rules_from_value(
            default_rules_value() if parsed.rules is None else rules_value_of_file(parsed.rules)
        )
    except (RulesError, OSError, ValueError) as error:
        sys.stderr.write(f"error: the rules: {error}\n")
        return 1
    if not parsed.source.exists():
        sys.stderr.write(f"error: {parsed.source} does not exist\n")
        return 1
    output.mkdir(parents=True, exist_ok=True)
    findings = convert(parsed.source, rules, output / DOCUMENTS_FILE_NAME)
    (output / SEGMENTATION_FILE_NAME).write_bytes(json_file_bytes(input_segmentation(rules)))
    report = findings.report(f"Conversion of {parsed.source.name}")
    (output / FINDINGS_FILE_NAME).write_bytes(report.encode())
    sys.stdout.write(f"{findings.document_count} documents in {output / DOCUMENTS_FILE_NAME}\n")
    sys.stdout.write(f"findings: {findings.counts_by_severity() or 'none'}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
