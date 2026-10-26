"""Write a seed-source sidecar for the exact prepared RG selection, never a bare label.

The item pin identifies the wrapper; its package implementation and historical execution
are not established by that pin. The server rechecks payload, segmentation and tool pin.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING

from dmw.content.public.corpus import SeedSource, SegmentationConfiguration, SourceFact
from dmw.content.public.project import read_item_file
from dmw.kernel.digests import sha256_digest
from dmw.kernel.json_forms import readable_json_bytes

from dmw_rg.conversion import convert_corpus
from dmw_rg.conversion_output import open_conversion
from dmw_rg.provenance import source_commit
from dmw_rg.sample import add_sample_arguments, sample_request, write_sample
from dmw_rg.source import VOLUME_FILE_NAME_PATTERN, RgVolume, find_volumes

if TYPE_CHECKING:
    from dmw_rg.conversion_output import ConversionOutput


def write_seed_source(  # noqa: PLR0913 - the prepared output and its immutable inputs
    *,
    rg_data: Path,
    output: Path,
    conversion: ConversionOutput,
    converter_item: Path,
    repository: str,
    all_records: bool,
    commit: str | None = None,
    git_directory: Path | None = None,
) -> Path:
    source = rg_data / "rg_json"
    commit = commit or source_commit(source)
    if commit is None:
        path = output.with_suffix(output.suffix + ".source.json")
        path.write_bytes(b"null\n")
        sys.stderr.write("No Git commit for prepared documents; source provenance left empty.\n")
        return path
    # The commit is the conversion's source only if it holds exactly the converted volumes,
    # each with the bytes read: a volume deleted or added locally leaves it unverified.
    repository_directory = git_directory or rg_data
    checked = _committed_volume_names(repository_directory, commit) == {
        volume.name for volume in conversion.volumes
    }
    for volume in find_volumes(source):
        result = subprocess.run(  # noqa: S603 - fixed read-only Git argument vector
            [  # noqa: S607 - project Git executable; read-only show of a validated volume name
                "git",
                "-C",
                str(repository_directory),
                "show",
                f"{commit}:rg_json/{volume.path.name}",
            ],
            capture_output=True,
            check=False,
        )
        checked = checked and result.returncode == 0 and result.stdout == volume.path.read_bytes()
    content = converter_item.read_bytes()
    tool = read_item_file(content)
    header = f"blob {len(content)}\0".encode()
    reference = (
        f"{tool.item_id}@{hashlib.sha1(header + content, usedforsecurity=False).hexdigest()}"
    )
    payload = output.read_bytes()
    keys = tuple(json.loads(line)["key"] for line in payload.splitlines() if line.strip())
    evidence = SeedSource(
        repository=repository,
        commit=commit,
        converter=reference,
        converter_version=conversion.converter_version,
        # `all` claims the commit's whole source, so only a verified commit may carry it.
        selection="all" if all_records and checked else keys,
        payload_sha256=sha256_digest(payload),
        segmentation_sha256=sha256_digest(
            readable_json_bytes(
                SegmentationConfiguration.model_validate_json(
                    conversion.segmentation_text
                ).model_dump(mode="json")
            )
        ),
        verification=(
            SourceFact(
                fact="repository",
                status="unverified",
                note="Public repository identity supplied to preparation; no remote lookup.",
            ),
            SourceFact(
                fact="commit",
                status="verified" if checked else "unverified",
                note=(
                    "Compared the commit's complete volume inventory and every volume's bytes "
                    "with the conversion input."
                    if checked
                    else "The conversion input differs from the commit's volumes or bytes; "
                    "no baseline may be inferred."
                ),
            ),
            SourceFact(
                fact="converter",
                status="verified",
                note="Exact wrapper item and Git blob; package implementation is a claim.",
            ),
            SourceFact(
                fact="selection",
                status="verified",
                note="Exact payload SHA-256 and selected keys, metadata and segments.",
            ),
            SourceFact(
                fact="segmentation",
                status="verified",
                note="Canonical converter segmentation SHA-256.",
            ),
            SourceFact(
                fact="derivation",
                status="unverified",
                note="No historical execution receipt or locked package implementation is proven.",
            ),
        ),
    )
    path = output.with_suffix(output.suffix + ".source.json")
    path.write_bytes(readable_json_bytes(evidence.model_dump(mode="json")))
    return path


def _committed_volume_names(directory: Path, commit: str) -> set[str] | None:
    """Every volume the commit holds, as cited (`RG 4`); `None` if Git cannot list them."""
    try:
        names = _git(directory, "ls-tree", "-r", "--name-only", commit, "rg_json")
    except subprocess.CalledProcessError:
        return None
    return {volume.name for volume in _committed_volumes(names.decode().splitlines())}


def _committed_volumes(names: list[str]) -> list[RgVolume]:
    """The volume files among a commit's `rg_json/` paths; other files are not volumes."""
    return [
        RgVolume(path=Path(name), number=int(match["number"]))
        for name in names
        if (match := VOLUME_FILE_NAME_PATTERN.fullmatch(name.removeprefix("rg_json/")))
    ]


def _git(directory: Path, *arguments: str) -> bytes:
    result = subprocess.run(  # noqa: S603 - fixed read-only commands, no shell
        ["git", "-C", str(directory), *arguments],  # noqa: S607
        capture_output=True,
        check=True,
    )
    return result.stdout


def main() -> None:
    """Reconstruct evidence at an exact local commit without changing its checkout."""
    parser = argparse.ArgumentParser(description="Prepare seed evidence from exact Git bytes.")
    parser.add_argument("--rg-data", type=Path, required=True)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--work-directory", type=Path, required=True)
    parser.add_argument("--converter-item", type=Path, required=True)
    parser.add_argument("--repository", default="https://github.com/HisQu/RG_data.git")
    parser.add_argument("--seed-directory", type=Path, default=None)
    add_sample_arguments(parser)
    options = parser.parse_args()
    commit = _git(options.rg_data, "rev-parse", f"{options.commit}^{{commit}}").decode().strip()
    options.work_directory.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="dmw-seed-format-") as temporary:
        snapshot = Path(temporary)
        (snapshot / "rg_json").mkdir()
        names = (
            _git(options.rg_data, "ls-tree", "-r", "--name-only", commit, "rg_json")
            .decode()
            .splitlines()
        )
        for volume in _committed_volumes(names):
            name = volume.path.as_posix()
            (snapshot / name).write_bytes(_git(options.rg_data, "show", f"{commit}:{name}"))
        converted = snapshot / "converted"
        convert_corpus(snapshot / "rg_json", converted)
        conversion = open_conversion(converted)
        output = options.work_directory / ("all.jsonl" if options.all else "sample.jsonl")
        output.unlink(missing_ok=True)
        write_sample(conversion, sample_request(conversion, options), output)
        evidence = write_seed_source(
            rg_data=snapshot,
            output=output,
            conversion=conversion,
            converter_item=options.converter_item,
            repository=options.repository,
            all_records=options.all,
            commit=commit,
            git_directory=options.rg_data,
        )
    if options.seed_directory is not None:
        target = options.seed_directory / "corpus/source.json"
        target.write_bytes(evidence.read_bytes())
        manifest = options.seed_directory / "seed.json"
        data = json.loads(manifest.read_bytes())
        data["corpus_source"] = "corpus/source.json"
        manifest.write_bytes(readable_json_bytes(data))
    sys.stdout.write(
        f"Prepared {output.name}: {len(output.read_bytes().splitlines())} records; "
        f"{evidence.name}\n"
    )


if __name__ == "__main__":
    main()
