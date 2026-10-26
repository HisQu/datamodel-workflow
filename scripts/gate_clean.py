"""Entry point for `just gate-clean`: remove what gates that died hard left behind."""

import sys

from gate_runner.stale import main

if __name__ == "__main__":
    sys.exit(main())
