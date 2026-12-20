"""Spec (tests/coroutine_marks.py, #303): a test that carries the asyncio mark, its own or its
module's, but is no coroutine function fails on every platform, also where a skip mark would skip
it; under xdist too, as the gate runs. Coroutine tests and unmarked tests run as before. The case
runs through the suite's own root conftest, so the suite is shown to load the check."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

SERVER = Path(__file__).resolve().parents[2]
CASE = """\
import pytest

pytestmark = pytest.mark.asyncio


@pytest.mark.skip(reason="runs on another platform")
def test_skipped_slip():
    pass


def test_slip():
    pass


async def test_coroutine():
    pass
"""
UNMARKED = """\
def test_plain():
    pass
"""


def test_an_asyncio_mark_on_a_plain_function_fails_even_where_it_would_be_skipped(
    tmp_path: Path,
) -> None:
    (tmp_path / "test_marked.py").write_text(CASE, encoding="utf-8")
    (tmp_path / "test_unmarked.py").write_text(UNMARKED, encoding="utf-8")
    (tmp_path / "pytest.ini").write_text(
        "[pytest]\nasyncio_mode = strict\nasyncio_default_fixture_loop_scope = function\n",
        encoding="utf-8",
    )
    environment = {
        # The child is this file's own run: no pytest options or plugins from the environment.
        **{name: value for name, value in os.environ.items() if not name.startswith("PYTEST_")},
        "PYTHONPATH": os.pathsep.join(filter(None, [str(SERVER), os.environ.get("PYTHONPATH")])),
    }
    ran = subprocess.run(  # noqa: S603 - pytest on generated tests in a temporary folder
        [
            *(sys.executable, "-m", "pytest", "-q", "-rA", "--numprocesses=2"),
            *("-p", "tests.conftest", "-p", "no:cacheprovider"),
            *("-c", str(tmp_path / "pytest.ini"), "--rootdir", str(tmp_path)),
        ],
        cwd=tmp_path,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )

    summary = ran.stdout + ran.stderr
    assert ran.returncode == 1, summary
    assert "ERROR test_marked.py::test_skipped_slip - Failed:" in summary
    assert "ERROR test_marked.py::test_slip - Failed:" in summary
    assert "is not a coroutine function" in summary
    assert "PASSED test_marked.py::test_coroutine" in summary
    assert "PASSED test_unmarked.py::test_plain" in summary
