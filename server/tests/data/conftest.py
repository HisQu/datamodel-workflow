"""Check engine tests run once per SHACL engine where they ask for it (checks.md, SHACL
engines): every engine must give the same results."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.kernel.config import ShaclEngineName
from tests.data.shacl_engines import ENGINE_UNDER_TEST

if TYPE_CHECKING:
    from collections.abc import Iterator


@pytest.fixture(params=list(ShaclEngineName), ids=str)
def every_shacl_engine(request: pytest.FixtureRequest) -> Iterator[ShaclEngineName]:
    engine: ShaclEngineName = request.param
    ENGINE_UNDER_TEST.engine = engine
    yield engine
    ENGINE_UNDER_TEST.engine = ShaclEngineName.PYSHACL_OXIGRAPH
