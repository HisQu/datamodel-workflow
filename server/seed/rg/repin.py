"""Keep the RG seed's process definitions canonical and pinned to each other's current
versions: RG's own Workflows, steps and tools (F63; until 29 Oct 2026 the "RG library").

Run from `server/`:

    uv run python seed/rg/repin.py           # rewrite files in place
    uv run python seed/rg/repin.py --check   # report only; exit 1 if anything is off

This runs the DMW library's steps (`seed/library/repin.py`) on this folder.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from types import ModuleType

SEED_DIRECTORY: Final = Path(__file__).resolve().parent


def _library_repin() -> ModuleType:
    """The DMW library seed's repin module, which this seed's steps are."""
    specification = importlib.util.spec_from_file_location(
        "library_repin", SEED_DIRECTORY.parent / "library" / "repin.py"
    )
    if specification is None or specification.loader is None:
        message = "seed/library/repin.py is missing"
        raise FileNotFoundError(message)
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    return module


def main() -> int:
    return int(
        _library_repin().repin_seed(
            SEED_DIRECTORY, {}, "Canonicalise and repin the RG seed's process definitions."
        )
    )


if __name__ == "__main__":
    sys.exit(main())
