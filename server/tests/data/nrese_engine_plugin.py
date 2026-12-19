"""`python -m pytest -p tests.data.nrese_engine_plugin` with DMW_TEST_NRESE_ROOT set: the check
engine runs every check on the NRESE engine instead of the embedded one, so the suite's own
assertions become the NRESE engine's parity test (design.md §7, slice 3: questions and RL
reasoning). Shapes checks need SHACL on NRESE (slice 5); a test that runs one fails here.
"""

from __future__ import annotations

import os
from typing import TYPE_CHECKING, Final

import dmw.data.checks.engine as engine_module
from dmw.data.checks.dataset.nrese.engine import NreseEngine
from dmw.data.nrese.client import NreseClient

if TYPE_CHECKING:
    import pytest

    from dmw.kernel.config import ShaclEngineName

_SECONDS: Final = 30.0


def pytest_configure(config: pytest.Config) -> None:  # noqa: ARG001 - pytest's hook signature
    root = os.environ["DMW_TEST_NRESE_ROOT"]
    client = NreseClient(root, token=None, response_limit_bytes=256 * 1024 * 1024)
    build = client.build(_SECONDS).version

    def nrese_engine(shacl_engine: ShaclEngineName) -> NreseEngine:  # noqa: ARG001
        return NreseEngine(client, build=build, query_timeout_ms=600_000)

    vars(engine_module)["EmbeddedEngine"] = nrese_engine
