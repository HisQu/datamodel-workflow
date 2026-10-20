"""Command line: prepare the documents `just seed-rg` loads.

    python -m dmw_rg.prepare --rg-data <RG_data folder> --work-directory <folder>
        --include-keys-from <saved runs folder> [--per-volume 40 | --all]

Converts current `<RG_data>/rg_xml` (legacy clones: `rg_json`) once into a
`<work>/conversion-<digest>` folder. The digest includes the converter version, source
commit and volume files, so a changed RG_data or converter converts again
and an unchanged one never does. A conversion is written beside it first and moved into
place when complete, so a stopped run leaves nothing in the way. Then it writes
`<work>/sample.jsonl` (or `all.jsonl` with `--all`) afresh and prints its path.
"""

from __future__ import annotations

import argparse
import hashlib
import shutil
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Final

from dmw_rg import CONVERTER_VERSION
from dmw_rg.conversion import OutputDirectoryNotEmptyError, convert_corpus
from dmw_rg.conversion_output import ConversionOutputError, open_conversion
from dmw_rg.output import MANIFEST_FILE_NAME, file_sha256
from dmw_rg.provenance import source_commit
from dmw_rg.sample import SampleError, add_sample_arguments, sample_request, write_sample
from dmw_rg.source import SourceError, find_volumes

SOURCE_FOLDER: Final = "rg_xml"
DIGEST_CHARACTERS: Final = 16
PARTIAL_SUFFIX: Final = ".partial"


def source_digest(source_directory: Path) -> str:
    """Of the converter version and each volume file the converter reads."""
    digest = hashlib.sha256(CONVERTER_VERSION.encode())
    digest.update((source_commit(source_directory) or "").encode())
    for volume in find_volumes(source_directory):
        digest.update(f"\0{volume.path.name}\0{file_sha256(volume.path)}".encode())
    return digest.hexdigest()[:DIGEST_CHARACTERS]


def converted(rg_data: Path, work_directory: Path) -> Path:
    """The conversion of this RG_data, made now if there is none yet."""
    source = rg_data / SOURCE_FOLDER
    if not source.is_dir() or not _current_xml(source):
        source = rg_data / "rg_json"
    if not source.is_dir():
        message = (
            f"No rg_xml or rg_json folder in {rg_data}. Clone HisQu/RG_data there, or name its "
            "folder with RG_DATA_DIRECTORY (docs/demo/rg/README.md)."
        )
        raise SourceError(message)
    conversion = work_directory / f"conversion-{source_digest(source)}"
    if not (conversion / MANIFEST_FILE_NAME).is_file():
        partial = conversion.with_name(conversion.name + PARTIAL_SUFFIX)
        shutil.rmtree(partial, ignore_errors=True)
        convert_corpus(source, partial)
        partial.rename(conversion)
    return conversion


def _current_xml(source: Path) -> bool:
    """Old clones also contain XML, in the unsupported pre-overhaul formats."""
    volume = find_volumes(source)[0]
    with volume.path.open("rb") as file:
        elements = ET.iterparse(file, events=("start",))  # noqa: S314 - local RG clone
        _, root = next(elements)
        _, first = next(elements, ("start", ET.Element("empty")))
    return bool(root.tag == "rg" and first.tag == "petentenvita")


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Prepare the RG documents a seed loads.")
    parser.add_argument("--rg-data", type=Path, required=True, help="a clone of HisQu/RG_data")
    parser.add_argument("--work-directory", type=Path, required=True)
    add_sample_arguments(parser)
    parsed = parser.parse_args(arguments)
    output = parsed.work_directory / ("all.jsonl" if parsed.all else "sample.jsonl")
    try:
        conversion = open_conversion(converted(parsed.rg_data, parsed.work_directory))
        output.unlink(missing_ok=True)
        write_sample(conversion, sample_request(conversion, parsed), output)
    except (
        SourceError,
        SampleError,
        ConversionOutputError,
        OutputDirectoryNotEmptyError,
    ) as error:
        sys.stderr.write(f"error: {error}\n")
        return 1
    sys.stdout.write(f"{output}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
