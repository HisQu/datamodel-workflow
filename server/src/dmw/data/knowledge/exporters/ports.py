"""The exporter port (K-7, ADR-0014): one interface for every target kind."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from dmw.data.knowledge.domain.exports import ExportTargetKind, GraphReceipt
    from dmw.kernel.rdf import Iri, Quad


@dataclass(frozen=True, slots=True)
class ExportPackage:
    """One dataset version, ready to hand over: its quads by named graph and its canonical
    files. Built from the version's records, so equal versions give equal packages."""

    file_stem: str
    """`<dataset id>-v<number>`."""
    graphs: Mapping[Iri, tuple[Quad, ...]]
    n_quads: bytes
    trig: bytes


class DatasetExporter(Protocol):
    @property
    def target_id(self) -> str: ...

    @property
    def title(self) -> str: ...

    @property
    def kind(self) -> ExportTargetKind: ...

    async def read_back(self, graphs: Sequence[Iri]) -> dict[str, str | None]:
        """What the target holds of each graph now, as a by-value digest (`None` if absent or
        unreadable); empty for a target that cannot be read, such as a file hand-off."""
        ...

    async def export(self, package: ExportPackage) -> tuple[GraphReceipt, ...]:
        """Hand the package to the target; one receipt per graph. A target that refuses
        or cannot be reached is `export_target_failed`, naming the graph and the status."""
        ...
