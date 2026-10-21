"""Extract pinned ResearchSpace resources and generate local search overrides."""

import argparse
import hashlib
import json
import re
import subprocess
import tempfile
import uuid
from pathlib import Path, PurePosixPath
from typing import TypedDict
from zipfile import ZipFile

from dmw_researchspace.rewrite import rewrite

MANIFEST = Path(__file__).parent / "search/manifest.json"
WAR_PREFIX = "WEB-INF/classes/org/researchspace/apps/"


class Entry(TypedDict):
    source: str
    sha256: str
    queries: int


def verified_overrides(war: Path, entries: list[Entry]) -> dict[Path, bytes]:
    """Verify every raw entry before producing any runtime overrides."""
    verified: list[tuple[Entry, bytes, Path]] = []
    with ZipFile(war) as archive:
        for entry in entries:
            source = PurePosixPath(entry["source"])
            if (
                source.is_absolute()
                or ".." in source.parts
                or len(source.parts) < 3
                or source.parts[0] not in {"default", "system", "help"}
            ):
                raise ValueError(f"Unsafe ResearchSpace source: {source}")
            raw = archive.read(WAR_PREFIX + source.as_posix())
            actual = hashlib.sha256(raw).hexdigest()
            if actual != entry["sha256"]:
                raise ValueError(
                    f"ResearchSpace SHA-256 mismatch for {source}: "
                    f"expected {entry['sha256']}, got {actual}"
                )
            verified.append((entry, raw, Path(*source.parts[1:])))
    result = {}
    for entry, raw, target in verified:
        if target in result:
            raise ValueError(f"Conflicting ResearchSpace override: {target}")
        result[target] = rewrite(raw, trig=target.suffix == ".trig", expected=entry["queries"])
    return result


def docker(*args: str) -> None:
    subprocess.run(["docker", *args], check=True, capture_output=True, text=True)  # noqa: S603,S607


def prepare(output: Path, compose: Path) -> None:
    images = re.findall(
        r"ghcr\.io/hisqu/rs-dmw-fork@sha256:[0-9a-f]{64}", compose.read_text(encoding="utf-8")
    )
    if len(images) != 1:
        raise ValueError("Compose must pin exactly one ResearchSpace image by SHA-256")
    entries: list[Entry] = json.loads(MANIFEST.read_text(encoding="utf-8"))
    name = "dmw-rs-extract-" + uuid.uuid4().hex
    with tempfile.TemporaryDirectory(prefix="dmw-rs-extract-") as scratch:
        war = Path(scratch) / "ROOT.war"
        docker("create", "--name", name, images[0])
        try:
            docker("cp", f"{name}:/var/lib/jetty/webapps/ROOT.war", str(war))
            overrides = verified_overrides(war, entries)
        finally:
            docker("rm", "--volumes", name)
    for target, content in overrides.items():
        destination = output / target
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(content)
    templates = output / "data/templates"
    templates.mkdir(parents=True, exist_ok=True)
    (output / "config").mkdir(exist_ok=True)
    ui = output / "config/ui.prop"
    if not ui.exists():
        ui.write_text(
            "preferredLabels = <http://www.w3.org/2000/01/rdf-schema#label>,"
            "<http://www.w3.org/2004/02/skos/core#prefLabel>,"
            "<http://purl.org/dc/terms/title>\n",
            encoding="utf-8",
        )
    print(f"Verified and rewrote {len(overrides)} ResearchSpace resources")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--compose",
        type=Path,
        default=Path(__file__).resolve().parents[3] / "compose.researchspace.yml",
    )
    args = parser.parse_args()
    prepare(args.output, args.compose)
