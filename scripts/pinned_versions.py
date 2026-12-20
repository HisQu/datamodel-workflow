"""The versions DMW pins, read from their one owner, versions.toml at the repository root.

`python scripts/pinned_versions.py image mongo` prints an image reference for shell recipes.

Standard library only: `just` runs the scripts that import this without the server's packages.
"""

from __future__ import annotations

import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Final

VERSIONS_FILE: Final = "versions.toml"
REPOSITORY_ROOT: Final = Path(__file__).resolve().parent.parent
IMAGE_FILES: Final = (
    "compose*.y*ml",
    "*/Dockerfile",
    "connector/packaging/unix/Dockerfile",
    ".github/workflows/*.y*ml",
)
"""Files that run images and cannot read versions.toml: each image line names its entry."""
DOCUMENT_FILES: Final = (
    "README.md",
    "*/README.md",
    "docs/distribution.md",
)
"""Instructions that name pinned versions for people to install or copy."""
IMAGE_POINTER: Final = '# pinned in versions.toml: image "{name}"'
"""The comment above each image line in IMAGE_FILES."""


@dataclass(frozen=True)
class PinnedImage:
    name: str
    repository: str
    digest: str
    tag: str | None
    """None for an image pinned by hand: `hand_pinned` says why no tag names it."""

    @property
    def reference(self) -> str:
        """What Docker pulls: the repository at the digest."""
        return f"{self.repository}@{self.digest}"

    @property
    def tagged(self) -> str | None:
        return None if self.tag is None else f"{self.repository}:{self.tag}"


@dataclass(frozen=True)
class PinnedVersions:
    python: str
    tools: dict[str, str]
    """Tool name to version: uv, node, just."""
    images: dict[str, PinnedImage]
    actions: dict[str, str]
    """GitHub Action to the ref the workflows use."""
    built_images: dict[str, str]
    """Image DMW builds itself to the commit of its source: nrese (OWL-RS)."""
    built_digests: dict[str, str]
    """Built image to the sha256 of its binary, where one is recorded."""

    @property
    def node_major(self) -> int:
        return int(self.tools["node"].split(".", 1)[0])


def parse(text: str) -> PinnedVersions:
    data = tomllib.loads(text)
    built = data.get("built_image", [])  # a sandbox's app commit may predate this table
    images = {
        entry["name"]: PinnedImage(
            name=entry["name"],
            repository=entry["repository"],
            digest=entry["digest"],
            tag=entry.get("tag"),
        )
        for entry in data["image"]
    }
    return PinnedVersions(
        python=data["python"],
        tools={entry["name"]: entry["version"] for entry in data["tool"]},
        images=images,
        actions={entry["name"]: entry["ref"] for entry in data["action"]},
        built_images={entry["name"]: entry["commit"] for entry in built},
        built_digests={entry["name"]: entry["sha256"] for entry in built if "sha256" in entry},
    )


def load(root: Path = REPOSITORY_ROOT) -> PinnedVersions:
    return parse((root / VERSIONS_FILE).read_text(encoding="utf-8"))


def copies(patterns: tuple[str, ...], root: Path = REPOSITORY_ROOT) -> list[Path]:
    return sorted({path for pattern in patterns for path in root.glob(pattern)})


def main(arguments: list[str]) -> int:
    """`python scripts/pinned_versions.py image <name>` prints the reference Docker pulls."""
    images = load().images
    if len(arguments) != 2 or arguments[0] != "image" or arguments[1] not in images:
        sys.stderr.write(f"usage: pinned_versions.py image {{{','.join(images)}}}\n")
        return 2
    sys.stdout.write(f"{images[arguments[1]].reference}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
