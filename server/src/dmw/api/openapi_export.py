"""Write the API's OpenAPI document to a file: `dmw-export-openapi <output file>`.

The web app generates its API types from this file (architecture §3 row 7, ADR-0006), and
CI fails when the checked-in copy differs from a fresh export. Builds the application
without starting it, so no database or port is needed.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Final

from dmw.api.application import create_app
from dmw.kernel.config import load_settings

EXIT_CODE_USAGE: Final = 2


def export_openapi_document(output_file: Path) -> None:
    document = create_app(load_settings(local_configuration_file=None)).openapi()
    output_file.parent.mkdir(parents=True, exist_ok=True)
    output_file.write_text(
        json.dumps(document, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )


def main() -> int:
    if len(sys.argv) != 2:
        sys.stderr.write("Usage: dmw-export-openapi <output file>\n")
        return EXIT_CODE_USAGE
    export_openapi_document(Path(sys.argv[1]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
