"""Compatibility entry point for the snapshot gate."""

import sys

from gate_runner.cli import main
from gate_runner.outcomes import (  # noqa: F401 - pytest plugin hooks
    pytest_collection_modifyitems,
    pytest_runtest_makereport,
    pytest_sessionfinish,
)

if __name__ == "__main__":
    sys.exit(main())
