"""The corpus step of a seed load (process_seeding.py): import the seed's documents into the
project's corpus, in bounded chunks, and, once the load is through, record their checked
source evidence as one provenance-bearing merge (ADR-0027 provisional)."""

from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
from typing import TYPE_CHECKING, Final

from dmw.seeding.failures import SeedingFailedError

if TYPE_CHECKING:
    from collections.abc import Iterator

    from dmw.seeding.api_client import DmwApiClient
    from dmw.seeding.process_seed import CorpusSeed

CORPUS_IMPORT_CHUNK_DOCUMENTS: Final = 2000
"""A batch took about 50 s in a local rehearsal, syncing Git objects to disk.
The client waits 120 s."""


@dataclass(frozen=True, slots=True)
class CorpusSeedReport:
    corpus_id: str
    corpus_version: str
    corpus_changed: bool
    source_provenance: str | None = None


def import_corpus(api: DmwApiClient, project_id: str, corpus: CorpusSeed) -> CorpusSeedReport:
    existing = [entry for entry in api.corpora(project_id) if entry.name == corpus.name]
    summary = (
        existing[0] if existing else api.create_corpus(project_id, corpus.name, corpus.segmentation)
    )
    if corpus.documents_json_lines is None:
        return CorpusSeedReport(
            corpus_id=summary.corpus_id,
            corpus_version=summary.latest_version,
            corpus_changed=not existing,
        )
    version, changed = summary.latest_version, not existing
    for chunk in _document_chunks(corpus.documents_json_lines):
        imported = api.import_json_lines(summary.corpus_id, chunk)
        version, changed = imported.version, changed or imported.created_version
    return CorpusSeedReport(
        corpus_id=summary.corpus_id,
        corpus_version=version,
        corpus_changed=changed,
        source_provenance=None
        if corpus.source_dropped is None
        else f"not recorded; DROPPED: {corpus.source_dropped}",
    )


def record_seed_source(
    api: DmwApiClient, report: CorpusSeedReport, corpus: CorpusSeed
) -> CorpusSeedReport:
    """Record the imported documents' source evidence on the corpus, once the load is through;
    the report as it is when the seed has no source or loaded no documents."""
    if corpus.source is None or corpus.documents_json_lines is None:
        return report
    recorded = api.json(
        "POST",
        f"/corpora/{report.corpus_id}/seed-source",
        json_body={
            "source": corpus.source.model_dump(mode="json"),
            "documents_json_lines": corpus.documents_json_lines.decode(),
            "expected_version": report.corpus_version.split("@", 1)[1],
        },
    )
    if not isinstance(recorded, dict) or not isinstance(recorded.get("version"), str):
        message = "The server returned no version for the seed source import."
        raise SeedingFailedError(message)
    source = corpus.source
    scope = "all" if source.selection == "all" else f"sample of {len(source.selection)}"
    return CorpusSeedReport(
        report.corpus_id,
        str(recorded["version"]),
        report.corpus_changed,
        f"{source.repository}@{source.commit} ({scope}; historical derivation unverified)",
    )


def _document_chunks(documents_json_lines: bytes) -> Iterator[bytes]:
    """Yield one request batch without materializing all split lines and chunks."""
    lines: list[bytes] = []
    for line in BytesIO(documents_json_lines):
        lines.append(line)
        if len(lines) == CORPUS_IMPORT_CHUNK_DOCUMENTS:
            yield b"".join(lines)
            lines.clear()
    if lines:
        yield b"".join(lines)
