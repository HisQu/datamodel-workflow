"""Isolated developer research trial launcher and adapters."""

import sys
from pathlib import Path

# Direct module launches use the same source package as pytest and application CLIs.
SOURCE_ROOT = str(Path(__file__).resolve().parents[2] / "src")
if SOURCE_ROOT not in sys.path:
    sys.path.insert(0, SOURCE_ROOT)
