"""`python -m dmw.data.checks.worker_main SETTINGS_JSON`: the server's check worker
(`check_worker.py`), serving the embedded engine built from `data.checks`. Nothing imports
this module, so the protocol's classes keep their own module name in every frame."""

from __future__ import annotations

import logging
import sys

from dmw.data.checks.check_worker import CheckWork, serve


def _embedded_engine() -> CheckWork:
    """Built once standard output carries frames only (`serve`)."""
    from dmw.data.module import build_check_engine  # noqa: PLC0415 - after the set-aside
    from dmw.kernel.config import CheckSettings  # noqa: PLC0415

    return build_check_engine(CheckSettings.model_validate_json(sys.argv[1]))


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING, stream=sys.stderr)
    serve(_embedded_engine)
