#!/usr/bin/env python3
from __future__ import annotations

import pathlib
import sys

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "src"))

# Direct script invocation establishes the repository import path first.
from datamodel_workflow.e2e_batch_runner import main  # noqa: E402


if __name__ == "__main__":
    raise SystemExit(main())
