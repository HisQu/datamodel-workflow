"""Command line: pick the documents a seed imports from a finished conversion.

    python -m dmw_rg.sample --conversion-directory <converted> --output-file <sample.jsonl>
        [--per-volume 40] [--volume "RG 1" …] [--include-keys-from <folder>]
        [--include-example-sources <seed folder>] [--all]

The sample is deterministic: from each chosen volume (by default RG 1 to RG 9; RG 10's
open anomalies are left out, tools/rg/README.md) it takes `--per-volume` documents spread
evenly over the volume, in source order. Documents named by saved example runs
(`--include-keys-from`: every `*.json` file's `corpus_keys`) and those an RG seed's few-shot
examples name as their source (`--include-example-sources`) are always added, so their
references resolve. `--all` writes every document of every volume. The output is import
records (D-7), one per line, in volume order: the input of `dmw-seed-processes
--corpus-documents`.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Final

from dmw_rg.conversion_output import ConversionOutputError, open_conversion

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw_rg.conversion_output import ConversionOutput, VolumeOutput

DEFAULT_PER_VOLUME: Final = 40
DEFAULT_VOLUMES: Final = tuple(f"RG {number}" for number in range(1, 10))
RECORDING_KEYS_FIELD: Final = "corpus_keys"
DOCUMENT_RECORDS: Final = "document-records.json"
DOCUMENT_RECORDS_FORMAT: Final = "dmw-seed-document-records/1"
EXAMPLES_FOLDER: Final = Path("rg-derived") / "items" / "few-shot-examples"
"""Where an RG seed keeps its document records and its few-shot examples (server/seed/rg)."""


class SampleError(Exception):
    """The sample cannot be made as asked; the message says why."""


@dataclass(frozen=True, slots=True)
class SampleRequest:
    volumes: tuple[str, ...] | None
    """`None`: every volume."""
    per_volume: int | None
    """`None`: every document of a chosen volume."""
    included_keys: frozenset[str]


@dataclass(frozen=True, slots=True)
class SampleResult:
    documents: int
    included_keys_found: int


def write_sample(
    conversion: ConversionOutput, request: SampleRequest, output: Path
) -> SampleResult:
    """Write the sample to `output` (a new file); `SampleError` if a named volume or an
    included key is missing."""
    known = {volume.name for volume in conversion.volumes}
    unknown = sorted(set(request.volumes or ()) - known)
    if unknown:
        message = f"no volume named {', '.join(unknown)}; the conversion has {sorted(known)}"
        raise SampleError(message)
    found: set[str] = set()
    written = 0
    with output.open("xb") as file:
        for volume in conversion.volumes:
            chosen = request.volumes is None or volume.name in request.volumes
            for index, line in enumerate(volume.documents.lines()):
                key = _key(line)
                if key in request.included_keys:
                    found.add(key)
                elif not (chosen and _picked(index, volume, request.per_volume)):
                    continue
                file.write(line)
                written += 1
    missing = sorted(request.included_keys - found)
    if missing:
        output.unlink()
        message = f"keys the sample must hold are not in the conversion: {', '.join(missing)}"
        raise SampleError(message)
    return SampleResult(documents=written, included_keys_found=len(found))


def recording_keys(directory: Path) -> frozenset[str]:
    """The `corpus_keys` of every saved run (`*.json`) in `directory`."""
    keys: set[str] = set()
    for path in sorted(directory.glob("*.json")):
        value = json.loads(path.read_bytes()).get(RECORDING_KEYS_FIELD, [])
        if not isinstance(value, list) or not all(isinstance(key, str) for key in value):
            message = f"{path}: `{RECORDING_KEYS_FIELD}` must be a list of keys"
            raise SampleError(message)
        keys.update(value)
    return frozenset(keys)


def example_source_keys(seed: Path) -> frozenset[str]:
    """The keys of the documents an RG seed's few-shot examples name as their `source`: each
    document record whose version an example names, as seed/rg/document_records.py selects
    them. A record no example names adds nothing; a load gives an example whose source the
    corpus lacks no loaded version (server seeding/document_versions.py)."""
    records = json.loads((seed / DOCUMENT_RECORDS).read_bytes())
    if records.get("format") != DOCUMENT_RECORDS_FORMAT:
        message = f"{seed / DOCUMENT_RECORDS} is no {DOCUMENT_RECORDS_FORMAT} file"
        raise SampleError(message)
    sources = {
        json.loads(path.read_bytes()).get("source")
        for path in sorted((seed / EXAMPLES_FOLDER).glob("*.json"))
    }
    return frozenset(
        record["key"] for record in records["documents"] if record["version"] in sources
    )


def _picked(index: int, volume: VolumeOutput, per_volume: int | None) -> bool:
    """Whether the document at `index` is one of `per_volume` spread evenly over the volume:
    those at `i * count // per_volume` for i = 0 … per_volume - 1."""
    count = volume.documents.line_count
    if per_volume is None or per_volume >= count:
        return True
    # The smallest i with i * count // per_volume >= index; picked if it lands exactly.
    step = -(-index * per_volume // count)
    return step < per_volume and step * count // per_volume == index


def _key(line: bytes) -> str:
    key = json.loads(line)["key"]
    if not isinstance(key, str):
        message = "an import record has no text key"
        raise SampleError(message)
    return key


def add_sample_arguments(parser: argparse.ArgumentParser) -> None:
    """The options `sample` and `prepare` share: how many, which runs' keys, or all."""
    parser.add_argument(
        "--per-volume",
        type=_at_least_one,
        default=DEFAULT_PER_VOLUME,
        help=f"documents per chosen volume (default {DEFAULT_PER_VOLUME})",
    )
    parser.add_argument(
        "--include-keys-from",
        type=Path,
        default=None,
        help="a folder of saved runs whose `corpus_keys` the sample must contain",
    )
    parser.add_argument(
        "--include-example-sources",
        type=Path,
        default=None,
        help="an RG seed folder whose few-shot examples' source documents the sample must contain",
    )
    parser.add_argument(
        "--all", action="store_true", help="every document of every volume (no sample)"
    )


def sample_request(
    conversion: ConversionOutput, arguments: argparse.Namespace, volumes: Sequence[str] = ()
) -> SampleRequest:
    """The request the shared options ask for. Without named `volumes`, RG 1 to RG 9 as far
    as the conversion has them."""
    included = (
        recording_keys(arguments.include_keys_from)
        if arguments.include_keys_from is not None
        else frozenset()
    ) | (
        example_source_keys(arguments.include_example_sources)
        if arguments.include_example_sources is not None
        else frozenset()
    )
    if arguments.all:
        return SampleRequest(volumes=None, per_volume=None, included_keys=included)
    present = {volume.name for volume in conversion.volumes}
    chosen = tuple(volumes) or tuple(name for name in DEFAULT_VOLUMES if name in present)
    return SampleRequest(volumes=chosen, per_volume=arguments.per_volume, included_keys=included)


def _at_least_one(text: str) -> int:
    value = int(text)
    if value < 1:
        message = "must be at least 1"
        raise argparse.ArgumentTypeError(message)
    return value


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Pick the RG documents a seed imports.")
    parser.add_argument("--conversion-directory", type=Path, required=True)
    parser.add_argument("--output-file", type=Path, required=True, help="a new file")
    parser.add_argument(
        "--volume",
        action="append",
        dest="volumes",
        default=[],
        help='a volume to sample, such as "RG 4"; repeat it (default RG 1 to RG 9)',
    )
    add_sample_arguments(parser)
    parsed = parser.parse_args(arguments)
    try:
        conversion = open_conversion(parsed.conversion_directory)
        request = sample_request(conversion, parsed, parsed.volumes)
        result = write_sample(conversion, request, parsed.output_file)
    except (ConversionOutputError, SampleError, FileExistsError) as error:
        sys.stderr.write(f"error: {error}\n")
        return 1
    report = {
        "documents": result.documents,
        "included_keys": result.included_keys_found,
        "output_file": str(parsed.output_file),
    }
    sys.stdout.write(json.dumps(report, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
