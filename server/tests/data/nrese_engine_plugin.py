"""`python -m pytest -p tests.data.nrese_engine_plugin` with DMW_TEST_NRESE_ROOT set: the check
engine runs every check on the NRESE engine instead of the embedded one, so the suite's own
assertions become the NRESE engine's parity test (design.md §7, slice 3: questions and RL
reasoning). A test that fails only because a shapes check ran, and SHACL on NRESE is slice 5,
is reported as an expected failure with that reason; every other failure stays a failure.
"""

from __future__ import annotations

import os
from typing import TYPE_CHECKING, Final

import pytest

import dmw.data.checks.engine as engine_module
from dmw.data.checks.dataset.nrese.engine import NreseEngine
from dmw.data.nrese.client import NreseClient

if TYPE_CHECKING:
    from collections.abc import Generator

    from dmw.kernel.config import ShaclEngineName

_SECONDS: Final = 30.0
_SHACL_NOT_BUILT: Final = "SHACL on NRESE comes in slice 5"


def pytest_configure(config: pytest.Config) -> None:  # noqa: ARG001 - pytest's hook signature
    root = os.environ["DMW_TEST_NRESE_ROOT"]
    client = NreseClient(root, token=None, response_limit_bytes=256 * 1024 * 1024)
    build = client.build(_SECONDS).version

    def nrese_engine(shacl_engine: ShaclEngineName) -> NreseEngine:  # noqa: ARG001
        return NreseEngine(client, build=build, query_timeout_ms=600_000)

    vars(engine_module)["EmbeddedEngine"] = nrese_engine


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(
    item: pytest.Item,  # noqa: ARG001 - pytest's hook signature
    call: pytest.CallInfo[None],  # noqa: ARG001
) -> Generator[None, pytest.TestReport, pytest.TestReport]:
    report = yield
    seen = report.longreprtext + "".join(content for _, content in report.sections)
    if report.failed and report.when == "call" and _SHACL_NOT_BUILT in seen:
        report.outcome = "skipped"
        report.wasxfail = "SHACL on NRESE: slice 5"
    return report
