"""Spec (tests/time_limits.py): a test's bound covers its fixtures' setup as well as its call. A
test that installs the library, or names a longer `time_limit`, outlasts the run's
`faulthandler_timeout` in setup; any other test is still ended at that bound. A test past its
bound, its own or the run's, is ended with the hang guard's traceback on stderr."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

SERVER = Path(__file__).resolve().parents[2]
RUN_BOUND_SECONDS = "1"
SETUP_SECONDS = "3"
CASE = """\
import os
import time

import pytest


@pytest.fixture
def slow_setup():
    time.sleep(float(os.environ["SLOW_SETUP_SECONDS"]))


{mark}
def test_slow_setup(slow_setup):
    pass
"""


def run_case(directory: Path, mark: str) -> subprocess.CompletedProcess[str]:
    (directory / "test_case.py").write_text(CASE.format(mark=mark), encoding="utf-8")
    (directory / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
    environment = {
        **os.environ,
        "PYTHONPATH": os.pathsep.join(filter(None, [str(SERVER), os.environ.get("PYTHONPATH")])),
        "SLOW_SETUP_SECONDS": SETUP_SECONDS,
    }
    return subprocess.run(  # noqa: S603 - pytest on a generated test in a temporary folder
        [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "-p",
            "tests.time_limits",
            "-p",
            "no:cacheprovider",
            "-c",
            str(directory / "pytest.ini"),
            "--override-ini",
            f"faulthandler_timeout={RUN_BOUND_SECONDS}",
            "--override-ini",
            "faulthandler_exit_on_timeout=true",
            str(directory / "test_case.py"),
        ],
        cwd=directory,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )


@pytest.mark.parametrize("mark", ["@pytest.mark.library_install", "@pytest.mark.time_limit(60)"])
def test_a_longer_bound_covers_a_slow_fixture_setup(tmp_path: Path, mark: str) -> None:
    finished = run_case(tmp_path, mark)
    assert finished.returncode == 0, finished.stdout + finished.stderr
    assert "1 passed" in finished.stdout


@pytest.mark.parametrize(
    ("mark", "dumped"),
    [("", "Timeout (0:00:01)!"), ("@pytest.mark.time_limit(2)", "Timeout (0:00:02)!")],
)
def test_a_setup_past_its_bound_is_ended_with_the_hang_guards_traceback(
    tmp_path: Path, mark: str, dumped: str
) -> None:
    ended = run_case(tmp_path, mark)
    assert ended.returncode != 0, ended.stdout + ended.stderr
    assert dumped in ended.stderr
    assert "slow_setup" in ended.stderr
