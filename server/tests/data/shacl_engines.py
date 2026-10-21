"""The SHACL engine a check engine test builds its engine with."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from dmw.kernel.config import ShaclEngineName


@dataclass(slots=True)
class EngineUnderTest:
    """Set by the `every_shacl_engine` fixture; tests run one at a time."""

    engine: ShaclEngineName = ShaclEngineName.PYSHACL_OXIGRAPH


ENGINE_UNDER_TEST: Final = EngineUnderTest()
