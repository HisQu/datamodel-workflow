"""`just text-corpus-prepare`: what the connector needs to ingest your own text documents.

Builds the text converter's wheel into `.local/dmw/wheels/`, the folder
`[tool_runtimes.python] find_links` names, so the reviewed tool `convert_text_documents`
can install it. The documents themselves are uploaded in the web app (Dokumente, Importieren,
Lokal) and reach the tool per run, staged from the upload's commit (content.md D-18); nothing
is copied onto the PC.

Standard library only; uv does the building.
"""

from __future__ import annotations

import sys
from typing import Final

from local_setup import REPOSITORY_ROOT, WHEELS_DIRECTORY
from mvp2_prepare import build_converter_wheel, say

CONVERTER_DIRECTORY: Final = REPOSITORY_ROOT / "tools" / "text-corpus"
CONVERTER_WHEELS: Final = "dmw_text_corpus-*.whl"


def main() -> int:
    say("Building the text converter's wheel...")
    wheel = build_converter_wheel(WHEELS_DIRECTORY, CONVERTER_DIRECTORY, CONVERTER_WHEELS)
    say(f"    {wheel.name} in {WHEELS_DIRECTORY}")
    say("\nReady. Restart `just connector-run` if it runs, so it reads the settings again.")
    say("Then, on Dokumente: Importieren, Lokal, and choose your folder.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
