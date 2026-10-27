"""Semantic version labels: `major.minor.patch`, starting at 1.0.0 (ADR-0033 D1, D2). Pure."""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum
from typing import Final, Self, override

_LABEL: Final = re.compile(r"^(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})$")


class VersionBump(StrEnum):
    """How big a merged change is (semver.org), least to most."""

    PATCH = "patch"
    """Editorial: only names, descriptions or annotations changed."""
    MINOR = "minor"
    """Compatible: something was added, or the method may have changed."""
    MAJOR = "major"
    """Incompatible: something was removed or renamed, or a signature changed."""

    @property
    def size(self) -> int:
        return _SIZES[self]


_SIZES: Final = {VersionBump.PATCH: 0, VersionBump.MINOR: 1, VersionBump.MAJOR: 2}


def largest_bump(bumps: tuple[VersionBump, ...] | frozenset[VersionBump]) -> VersionBump | None:
    """The largest of `bumps`; None for none."""
    return max(bumps, key=lambda bump: bump.size, default=None)


@dataclass(frozen=True, slots=True, order=True)
class SemanticVersion:
    major: int
    minor: int
    patch: int

    @classmethod
    def parse(cls, text: str) -> Self:
        match = _LABEL.match(text)
        if match is None:
            message = f"not a semantic version: {text!r}"
            raise ValueError(message)
        return cls(int(match.group(1)), int(match.group(2)), int(match.group(3)))

    def after(self, bump: VersionBump) -> SemanticVersion:
        """The next version for a change of this size."""
        if bump is VersionBump.MAJOR:
            return SemanticVersion(self.major + 1, 0, 0)
        if bump is VersionBump.MINOR:
            return SemanticVersion(self.major, self.minor + 1, 0)
        return SemanticVersion(self.major, self.minor, self.patch + 1)

    @override
    def __str__(self) -> str:
        return f"{self.major}.{self.minor}.{self.patch}"


INITIAL_VERSION: Final = SemanticVersion(1, 0, 0)
"""Every item, corpus and the project content start here (Johannes, F29)."""
