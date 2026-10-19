"""Command line: convert the RG volume files.

    python -m dmw_rg.convert --source-directory <rg_json> --output-directory <new directory>

Prints a run report (counts, seconds, peak memory) as JSON. The report is not written into
the output: it holds a time, and the output must be the same bytes on every run.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from dmw_rg.conversion import OutputDirectoryNotEmptyError, convert_corpus
from dmw_rg.process_memory import peak_resident_bytes
from dmw_rg.source import SourceError


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Convert RG volume files into DMW import input.")
    parser.add_argument(
        "--source-directory",
        type=Path,
        required=True,
        help="Directory with rg1.json … rg10.json (v1's legacy/corpus/RG_data/rg_json).",
    )
    parser.add_argument(
        "--output-directory",
        type=Path,
        required=True,
        help="A new or empty directory for the output.",
    )
    parsed = parser.parse_args(arguments)
    started = time.perf_counter()
    try:
        manifest = convert_corpus(parsed.source_directory, parsed.output_directory)
    except (SourceError, OutputDirectoryNotEmptyError) as error:
        sys.stderr.write(f"error: {error}\n")
        return 1
    report = {
        "counts": manifest["counts"],
        "output_directory": str(parsed.output_directory),
        "peak_resident_mebibytes": round(peak_resident_bytes() / 2**20, 1),
        "seconds": round(time.perf_counter() - started, 2),
    }
    sys.stdout.write(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
