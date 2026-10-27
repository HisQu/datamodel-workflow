"""Keep the text-corpus seed's process definitions canonical and pinned to each other's
current versions, and its segmentation rules the converter's defaults.

Run from `server/`:

    uv run python seed/text-corpus/repin.py           # rewrite files in place
    uv run python seed/text-corpus/repin.py --check   # report only; exit 1 if anything is off

The seed pins the DMW library, whose "Ingest text documents" reads the role
`segmentation_rules`; the seed binds it to its own *Segmentation rules*. This runs the
library's steps (`seed/library/repin.py`) on this folder, and writes those rules, like the
library's starter, from the converter's `tools/text-corpus/dmw_text_corpus/default_rules.json`.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from types import ModuleType

SEED_DIRECTORY: Final = Path(__file__).resolve().parent
RULES_ARTIFACT: Final = SEED_DIRECTORY / "items" / "artifacts" / "segmentation-rules.json"
RULES_ITEM_ID: Final = "01a157fb-c0ac-7c30-995f-0ec72669a809"
RULES_DESCRIPTION: Final = (
    "The reviewed rules by which the converter cuts text documents into segments, starting "
    "from its defaults."
)
"""One sentence of at most 200 characters (process shape PS-1)."""


def _library_repin() -> ModuleType:
    """The library seed's repin module, which this seed's steps are."""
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
    library = _library_repin()
    rules = library.segmentation_rules_artifact(RULES_ITEM_ID, RULES_DESCRIPTION)
    return int(
        library.repin_seed(
            SEED_DIRECTORY,
            {RULES_ARTIFACT: rules},
            "Canonicalise and repin the text-corpus seed.",
        )
    )


if __name__ == "__main__":
    sys.exit(main())
