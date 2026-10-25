"""Refresh registry manifest digests in the compose files and Dockerfiles.

Run: python scripts/refresh_image_digests.py [--check]
Tags live in the preceding `# tag:` comment. Pin the multi-platform manifest, so Docker
still selects the host platform. Requires Docker Buildx; does not pull image layers.

An image no tag can name (a moved `latest`, a private build, a local build) carries a
`# hand-pinned: <why>` comment instead. It is never refreshed and the reason stays visible.
A YAML alias of an image defined above (`image: *name`) needs no pin of its own.
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILES = (
    "compose.yaml",
    "compose.exchange.yml",
    "compose.researchspace.yml",
    "frontend/Dockerfile",
    "server/Dockerfile",
)
IMAGE_LINE = re.compile(
    r"^(?P<prefix>\s*(?:FROM\s+|COPY\s+--from=|image:\s*(?:&\S+\s+)?))(?P<image>\S+)(?P<suffix>.*)$"
)
DIGEST = re.compile(r"^Digest:\s+(sha256:[0-9a-f]{64})\s*$", re.MULTILINE)
TAG_COMMENT = "# tag: "
HAND_PINNED_COMMENT = "# hand-pinned: "


def resolve_digest(tag: str) -> str:
    docker = shutil.which("docker")
    if docker is None:
        message = "Docker Buildx is required to refresh image digests."
        raise RuntimeError(message)
    result = subprocess.run(  # noqa: S603 - fixed argv, tracked image tags, no shell
        [docker, "buildx", "imagetools", "inspect", tag],
        check=True,
        capture_output=True,
        text=True,
        timeout=90,
    )
    match = DIGEST.search(result.stdout)
    if match is None:
        message = f"No manifest digest returned for {tag}."
        raise ValueError(message)
    return match.group(1)


def refresh_file(content: str, digests: dict[str, str]) -> str:
    lines: list[str] = []
    for line in content.splitlines():
        match = IMAGE_LINE.match(line)
        if match is None:
            lines.append(line)
            continue
        image = match["image"]
        # COPY from a local build stage is not a registry image.
        if match["prefix"].lstrip().startswith("COPY") and ":" not in image and "/" not in image:
            lines.append(line)
            continue
        previous = lines[-1].strip() if lines else ""
        # An alias of an image defined above, or an image that is pinned by hand on purpose.
        if image.startswith("*") or previous.startswith(HAND_PINNED_COMMENT):
            lines.append(line)
            continue
        if previous.startswith(TAG_COMMENT):
            tag = previous.removeprefix(TAG_COMMENT)
        elif "@" in image:
            message = f"Pinned image {image} has no preceding tag comment."
            raise ValueError(message)
        else:
            tag = image
            indentation = line[: len(line) - len(line.lstrip())]
            lines.append(f"{indentation}{TAG_COMMENT}{tag}")
        if "@" in tag or ":" not in tag.rsplit("/", 1)[-1]:
            message = f"Expected an explicit image tag, got {tag}."
            raise ValueError(message)
        if tag not in digests:
            digests[tag] = resolve_digest(tag)
        repository = tag.rsplit(":", 1)[0]
        lines.append(f"{match['prefix']}{repository}@{digests[tag]}{match['suffix']}")
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check", action="store_true", help="Fail if current tags resolve to different pins."
    )
    args = parser.parse_args()
    digests: dict[str, str] = {}
    # Resolve all tags successfully before changing any file.
    updates = {ROOT / name: refresh_file((ROOT / name).read_text(), digests) for name in FILES}
    stale = [path for path, content in updates.items() if path.read_text() != content]
    if args.check and stale:
        parser.exit(1, "Image digests are stale. Run python scripts/refresh_image_digests.py.\n")
    if not args.check:
        for path in stale:
            path.write_text(updates[path])
    for tag, digest in digests.items():
        sys.stdout.write(f"{tag} -> {digest}\n")


if __name__ == "__main__":
    main()
