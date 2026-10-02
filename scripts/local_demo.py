"""Start, stop or inspect the fictional, isolated frontend design demo."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.local_wp2 import DEMO_PROFILE, main

if __name__ == "__main__":
    raise SystemExit(main(DEMO_PROFILE))
