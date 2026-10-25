"""Compatibility entry point for the snapshot gate."""

import sys

from gate_runner.cli import main
from gate_runner.outcomes import pytest_collection_modifyitems  # noqa: F401 - pytest plugin hook

if __name__ == "__main__":
    sys.exit(main())
