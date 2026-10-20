"""The source revision, when converting a local RG_data clone."""

from __future__ import annotations

import subprocess
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path


def source_commit(source: Path) -> str | None:
    source = source.resolve()
    for root in (source, *source.parents):
        if (root / ".git").exists():
            if source not in (root, root / "rg_xml", root / "rg_json"):
                return None
            result = subprocess.run(  # noqa: S603 - fixed read-only Git command
                ["git", "-C", str(root), "rev-parse", "HEAD"],  # noqa: S607
                check=False,
                capture_output=True,
                text=True,
            )
            return result.stdout.strip() if result.returncode == 0 else None
    return None
