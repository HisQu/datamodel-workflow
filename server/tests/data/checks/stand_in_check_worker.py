"""A check worker with stand-in work, for `test_check_worker.py`: the model's first source
name says what the run does. Run as `python -m tests.data.checks.stand_in_check_worker`."""

from __future__ import annotations

import os
import threading
from typing import TYPE_CHECKING, Final

from dmw.data.checks.check_worker import serve
from dmw.kernel.checks import CheckReport
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from dmw.kernel.checks import (
        CheckRequest,
        DerivationRule,
        DerivedGraph,
        MaterialisedGraph,
        RdfGraphSource,
    )

CRASH: Final = "crash-the-worker"
"""The worker process dies, as the kernel's out-of-memory killer would end it."""
REFUSE: Final = "refuse-the-run"
OVERRUN: Final = "overrun-the-deadline"
STAND_IN: Final = "stand-in engine"


class StandInWork:
    def run_checks_now(self, request: CheckRequest) -> CheckReport:
        name = request.model[0].name
        if name == CRASH:
            os._exit(3)
        if name == REFUSE:
            raise DmwError(ErrorCode.INVALID_VALUE, "A fictional refusal.", details={"x": 1})
        if name == OVERRUN:
            threading.Event().wait()  # never answers: the engine ends this worker
        return CheckReport(STAND_IN, os.getpid(), None, ())

    def materialise_now(self, source: RdfGraphSource) -> MaterialisedGraph:
        raise NotImplementedError(source.name)

    def derive_now(
        self,
        model: tuple[RdfGraphSource, ...],
        data: tuple[RdfGraphSource, ...],
        rules: tuple[DerivationRule, ...],
    ) -> DerivedGraph:
        raise NotImplementedError(len(model) + len(data) + len(rules))


if __name__ == "__main__":
    serve(StandInWork())
