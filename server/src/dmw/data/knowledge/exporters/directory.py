"""Hand-off by files (K-7): the package's N-Quads and TriG into a configured directory, for
QLever's index build (`qlever index` reads N-Quads) or any other tool that loads files.

Each file is written next to its final name and then renamed over it, so a reader never
sees half a file, and writing the same version again gives the same bytes.
"""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Literal, final

from dmw.data.knowledge.domain.exports import GraphReceipt
from dmw.kernel.digests import sha256_digest
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.rdf import canonical_n_triples

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from dmw.data.knowledge.exporters.ports import ExportPackage
    from dmw.kernel.config import DirectoryTargetSettings
    from dmw.kernel.rdf import Iri


@final
class DirectoryExporter:
    __slots__ = ("_settings",)

    def __init__(self, settings: DirectoryTargetSettings) -> None:
        self._settings = settings

    @property
    def target_id(self) -> str:
        return self._settings.id

    @property
    def title(self) -> str:
        return self._settings.title

    @property
    def kind(self) -> Literal["directory"]:
        return "directory"

    async def read_back(self, graphs: Sequence[Iri]) -> dict[str, str | None]:
        """A file hand-off cannot be read back, so the guard has nothing to compare."""
        del graphs
        return {}

    async def export(self, package: ExportPackage) -> tuple[GraphReceipt, ...]:
        await asyncio.to_thread(self._write, package)
        receipts: list[GraphReceipt] = []
        for graph, quads in sorted(package.graphs.items()):
            body = canonical_n_triples(quads)
            receipts.append(
                GraphReceipt(
                    graph=graph.value,
                    digest=sha256_digest(body),
                    triples=body.count(b"\n"),
                    status=None,
                )
            )
        return tuple(receipts)

    def _write(self, package: ExportPackage) -> None:
        directory = self._settings.directory
        try:
            directory.mkdir(parents=True, exist_ok=True)
            _replace(directory / f"{package.file_stem}.nq", package.n_quads)
            _replace(directory / f"{package.file_stem}.trig", package.trig)
        except OSError as error:
            raise DmwError(
                ErrorCode.EXPORT_TARGET_FAILED,
                f"The export target '{self._settings.id}' could not write its files.",
                details={"target_id": self._settings.id, "reason": type(error).__name__},
            ) from None


def _replace(path: Path, content: bytes) -> None:
    partial = path.with_name(f"{path.name}.partial")
    partial.write_bytes(content)
    partial.replace(path)
