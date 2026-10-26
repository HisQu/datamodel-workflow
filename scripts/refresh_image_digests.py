"""Refresh the image digests versions.toml pins, and their copies.

Run: python scripts/refresh_image_digests.py [--check]
Each [[image]] with a `tag` is resolved to its multi-platform manifest digest, so Docker still
selects the host platform. An image with `hand_pinned` instead is never refreshed. A changed
digest is written to versions.toml and to every copy (pinned_versions.IMAGE_FILES and
DOCUMENT_FILES); server/tests/setup/test_pins.py checks that none was missed. Requires Docker
Buildx; does not pull image layers.
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys

import pinned_versions

DIGEST = re.compile(r"^Digest:\s+(sha256:[0-9a-f]{64})\s*$", re.MULTILINE)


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


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check", action="store_true", help="Fail if a tag now resolves to another digest."
    )
    args = parser.parse_args()
    root = pinned_versions.REPOSITORY_ROOT
    # Resolve every tag before changing any file.
    moved = {
        image.digest: digest
        for image in pinned_versions.load().images.values()
        if image.tagged is not None and (digest := resolve_digest(image.tagged)) != image.digest
    }
    for old, new in moved.items():
        sys.stdout.write(f"{old} -> {new}\n")
    if args.check and moved:
        parser.exit(1, "Image digests are stale. Run python scripts/refresh_image_digests.py.\n")
    if args.check:
        return
    files = [
        root / pinned_versions.VERSIONS_FILE,
        *pinned_versions.copies(pinned_versions.IMAGE_FILES + pinned_versions.DOCUMENT_FILES),
    ]
    for path in files:
        content = path.read_bytes().decode()
        updated = content
        for old, new in moved.items():
            updated = updated.replace(old, new)
        if updated != content:
            path.write_bytes(updated.encode())


if __name__ == "__main__":
    main()
