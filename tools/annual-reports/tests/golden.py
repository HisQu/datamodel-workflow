"""Regenerate the golden outputs in `tests/golden/` from the fixture report.

    uv run python -m tests.golden

Run it only when a change of the output is intended, and review the diff before committing.
"""

from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

from tests.conftest import GOLDEN_DIRECTORY, convert_fixture, prepare_fixture


def main() -> int:
    with tempfile.TemporaryDirectory() as temporary:
        pdf_directory, reports_file = prepare_fixture(Path(temporary))
        shutil.rmtree(GOLDEN_DIRECTORY, ignore_errors=True)
        convert_fixture(pdf_directory, reports_file, GOLDEN_DIRECTORY)
    sys.stdout.write(f"wrote {GOLDEN_DIRECTORY}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
