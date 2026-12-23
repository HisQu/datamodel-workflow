"""`just text-corpus-prepare`: what the connector needs to ingest your own text documents.

Builds the text converter's reviewed wheel (scripts/tool_wheels.py) into `.local/dmw/wheels/`, the folder
`[tool_runtimes.python] find_links` names, so the reviewed tool `convert_text_documents`
can install it. The documents themselves are uploaded in the web app (Dokumente, Importieren,
Lokal) and reach the tool per run, staged from the upload's commit (content.md D-18); nothing
is copied onto the PC.

Standard library only; uv does the building.
"""

from __future__ import annotations

import sys

from annual_reports_prepare import say
from local_setup import WHEELS_DIRECTORY
from tool_wheels import checkout_wheel


def main() -> int:
    say("Building the text converter's wheel...")
    wheel = checkout_wheel("dmw-text-corpus", WHEELS_DIRECTORY)
    say(f"    {wheel.name} in {WHEELS_DIRECTORY}")
    say("\nReady. Restart `just connector-run` if it runs, so it reads the settings again.")
    say("Then, on Dokumente: Importieren, Lokal, and choose your folder.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
