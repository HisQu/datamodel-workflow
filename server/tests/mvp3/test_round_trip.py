"""Opt-in acceptance of docs/mvp3/build-plan.md, The round-trip test (fictional data).

just rs-up
DMW_TEST_MONGO_URL=<disposable Mongo> DMW_TEST_QLEVER_URL=http://127.0.0.1:10216
DMW_TEST_RESEARCHSPACE_URL=http://localhost:10217 uv run pytest tests/mvp3 -s

A failing step is recorded and the next one still runs, so one run names every gap; step 12
cleans up whatever happened before. `just rs-down` stops the stack afterwards.
"""

from __future__ import annotations

import traceback
from functools import partial
from typing import TYPE_CHECKING

import pytest

from tests.mvp3.content_steps import (
    step_1_mirror_and_import,
    step_2_two_pcs,
    step_3_extract_and_release,
    step_4_move_upstream,
    step_5_automatic_update,
    step_6_impact_and_release,
)
from tests.mvp3.live_stack import MISSING_FLAGS, SKIP_REASON, live_stack
from tests.mvp3.researchspace_stack import companion_settings
from tests.mvp3.researchspace_steps import (
    ResearchSpaceRun,
    step_7_researchspace,
    step_8_correct_in_dmw,
    step_9_save_in_researchspace,
    step_10_model_edit,
    step_11_curator_accepts,
    step_12_clean_up,
)

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from tests.mvp3.live_stack import RoundTrip

pytestmark = [
    pytest.mark.mongo_integration,
    pytest.mark.skipif(bool(MISSING_FLAGS), reason=SKIP_REASON),
]


def _run(state: RoundTrip, name: str, step: Callable[[], None]) -> None:
    print(f"START {name}", flush=True)  # noqa: T201 - acceptance transcript
    try:
        step()
    except (Exception, pytest.fail.Exception) as error:  # noqa: BLE001 - collect step failures
        state.gaps.append(f"{name}: {type(error).__name__}: {error}")
        traceback.print_exception(error)
        print(state.gaps[-1], flush=True)  # noqa: T201 - acceptance transcript
    else:
        print(f"PASS {name}", flush=True)  # noqa: T201 - acceptance transcript


def test_round_trip(tmp_path: Path) -> None:
    """Spec: the twelve steps of the build plan's round-trip table, in order."""
    with live_stack(tmp_path, companion_settings()) as state:
        run = ResearchSpaceRun()
        content = (
            step_1_mirror_and_import,
            step_2_two_pcs,
            step_3_extract_and_release,
            step_4_move_upstream,
            step_5_automatic_update,
            step_6_impact_and_release,
        )
        researchspace = (
            step_7_researchspace,
            step_8_correct_in_dmw,
            step_9_save_in_researchspace,
            step_10_model_edit,
            step_11_curator_accepts,
        )
        try:
            for content_step in content:
                _run(state, content_step.__name__, partial(content_step, state))
            for researchspace_step in researchspace:
                _run(state, researchspace_step.__name__, partial(researchspace_step, state, run))
        finally:
            _run(state, step_12_clean_up.__name__, partial(step_12_clean_up, state, run))
        if state.gaps:
            pytest.fail("Round-trip gaps:\n" + "\n".join(state.gaps))
