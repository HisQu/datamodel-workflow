"""The configured SHACL engine (`data.checks.shacl_engine`), behind one interface.

Each engine returns pySHACL-shaped results graphs, so `shapes.py` reads every finding
the same way, and a note for the check's summary when more than one engine ran.
"""

from __future__ import annotations

from dataclasses import dataclass
from importlib.metadata import version
from typing import TYPE_CHECKING, Protocol, final

from dmw.data.checks.dataset.embedded.shacl.literal_forms import with_checked_string_literals
from dmw.data.checks.dataset.embedded.shacl.pyshacl_validation import pyshacl_results
from dmw.kernel.config import ShaclEngineName
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from rdflib import Graph

    from dmw.data.checks.dataset.embedded.shapes_data import ShapesData


@dataclass(frozen=True, slots=True)
class ShapesValidation:
    results: tuple[Graph, ...]
    note: str
    """Empty when one engine ran every shape; otherwise which engine ran what, and why."""


class ShaclValidator(Protocol):
    @property
    def engine(self) -> ShaclEngineName: ...

    @property
    def libraries(self) -> tuple[str, ...]:
        """The distributions it runs on, for the report's engine description."""
        ...

    def validate(self, shapes: Graph, data: ShapesData) -> ShapesValidation: ...


@final
@dataclass(frozen=True, slots=True)
class PyshaclValidator:
    engine: ShaclEngineName
    libraries: tuple[str, ...] = ("pyshacl",)

    def validate(self, shapes: Graph, data: ShapesData) -> ShapesValidation:
        if self.engine is ShaclEngineName.PYSHACL_OXIGRAPH:
            results = native_pyshacl_results(shapes, data)
        else:
            results = pyshacl_results(data.dataset(), shapes)
        return ShapesValidation((results,), note="")


def native_pyshacl_results(shapes: Graph, data: ShapesData) -> Graph:
    """pySHACL on the run's Oxigraph shapes graph, its string literals in rdflib's form."""
    return with_native_literals(pyshacl_results(data.oxigraph_dataset(), shapes), data)


def with_native_literals(results: Graph, data: ShapesData) -> Graph:
    return with_checked_string_literals(results, (data.checked, *data.context.values()))


def shacl_validator(engine: ShaclEngineName) -> ShaclValidator:
    """The validator for `engine`. rudof is an optional dependency, imported only when
    chosen; a missing `pyrudof` fails here, when the engine is built, not in a run."""
    if engine is ShaclEngineName.RUDOF:
        try:
            from dmw.data.checks.dataset.embedded.shacl.rudof_validation import RudofValidator  # noqa: PLC0415
        except ModuleNotFoundError as missing:
            raise DmwError(
                ErrorCode.CONFIGURATION_INVALID,
                'data.checks.shacl_engine is "rudof", but pyrudof is not installed '
                "(install dmw[rudof]).",
                cause=missing,
            ) from missing
        return RudofValidator()
    return PyshaclValidator(engine)


def library_versions(validator: ShaclValidator) -> tuple[str, ...]:
    return tuple(f"{name} {version(name)}" for name in validator.libraries)
