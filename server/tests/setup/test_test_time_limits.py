"""Spec (tests/time_limits.py): a test's longer bound covers its fixtures' setup, where the
shared library install runs. A test that installs the library, or names a longer `time_limit`,
outlasts the run's `faulthandler_timeout` in setup; any other test is still ended at that bound.
A setup past its bound, its own or the run's, is ended with the hang guard's traceback on
stderr. Every test that uses the shared install is a `library_install` test, marked or not."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree

import pytest

from tests import time_limits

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


def run_case(directory: Path, mark: str, *options: str) -> subprocess.CompletedProcess[str]:
    (directory / "test_case.py").write_text(CASE.format(mark=mark), encoding="utf-8")
    (directory / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
    environment = {
        # The child is this file's own run: no pytest options or plugins from the environment.
        **{name: value for name, value in os.environ.items() if not name.startswith("PYTEST_")},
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
            *options,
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


# Spec: the longer bound is written into the JUnit report, where the gate's near-limit warning
# reads it (scripts/gate_runner/outcomes.py; #303: a library install's 3000 s read as 1500 s).
@pytest.mark.parametrize(
    ("mark", "bound"),
    [("@pytest.mark.library_install", "3000"), ("@pytest.mark.time_limit(60)", "60")],
)
def test_a_longer_bound_is_recorded_in_the_junit_report(
    tmp_path: Path, mark: str, bound: str
) -> None:
    report = tmp_path / "report.xml"
    finished = run_case(tmp_path, mark, f"--junitxml={report}")
    assert finished.returncode == 0, finished.stdout + finished.stderr

    recorded = ElementTree.parse(report).getroot().iter("property")  # noqa: S314 - our report
    assert [(each.get("name"), each.get("value")) for each in recorded] == [
        (time_limits.BOUND_PROPERTY, bound)
    ]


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


def test_a_test_using_the_shared_install_is_a_library_install_test_without_its_own_mark() -> None:
    """tests/seed/test_dmw_process_ontology_pins.py uses the shared install and marks only
    `mongo_integration` and its xdist group."""
    collected = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "--collect-only",
            "-p",
            "no:cacheprovider",
            "-m",
            "library_install",
            "tests/seed/test_dmw_process_ontology_pins.py",
        ],
        cwd=SERVER,
        env={name: value for name, value in os.environ.items() if not name.startswith("PYTEST_")},
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )
    assert collected.returncode == 0, collected.stdout + collected.stderr
    assert "test_dmw_process_ontology_pins.py::" in collected.stdout
    assert "deselected" not in collected.stdout
