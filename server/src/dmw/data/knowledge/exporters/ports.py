"""The exporter port (K-7, ADR-0014): one interface for every target kind."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.data.knowledge.graphs.rdf import Iri, Quad
    from dmw.data.knowledge.model.exports import ExportTargetKind, GraphReceipt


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

    async def export(self, package: ExportPackage) -> tuple[GraphReceipt, ...]:
        """Hand the package to the target; one receipt per graph. A target that refuses
        or cannot be reached is `export_target_failed`, naming the graph and the status."""
        ...
