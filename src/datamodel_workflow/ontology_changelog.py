"""Extract authored release notes without repository access."""

from __future__ import annotations

import re

_CHANGELOG_HEADER_RE = re.compile(
    r"^##\s+(?P<version>\d+\.\d+\.\d+)\s+\(\d{4}-\d{2}-\d{2}\)\s*$",
    re.MULTILINE,
)


def extract_changelog_entry(changelog_content: str, version: str) -> str:
    """Return the changelog entry body for a given version.

    The changelog is expected to contain entries with headers like:
    `## 1.13.3 (2026-04-02)`

    The returned entry includes everything below that header until the next header.
    Leading/trailing blank lines are trimmed.
    """

    normalized_version = version
    if "_v" in normalized_version:
        normalized_version = normalized_version.rsplit("_v", 1)[1]
    normalized_version = (
        normalized_version[1:]
        if normalized_version.startswith("v")
        else normalized_version
    )
    if not changelog_content.strip() or not normalized_version:
        return ""

    matches = list(_CHANGELOG_HEADER_RE.finditer(changelog_content))
    for idx, match in enumerate(matches):
        if match.group("version") != normalized_version:
            continue

        start = match.end()
        end = (
            matches[idx + 1].start()
            if idx + 1 < len(matches)
            else len(changelog_content)
        )
        return changelog_content[start:end].strip("\n").strip()

    return ""
