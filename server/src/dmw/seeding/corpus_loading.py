"""The corpus step of a seed load (process_seeding.py): import the seed's documents into the
project's corpus, in bounded chunks, and, once the load is through, record their checked
source evidence as one provenance-bearing merge (ADR-0027 provisional).

An existing corpus takes documents only from the source commit it records: the import upserts
by key, so documents of another commit would replace its texts under whatever was made on them
(F158 part 2b, the orchestrator, 3 Nov). A move is asked for explicitly (`move_source`)."""

from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
from typing import TYPE_CHECKING, Final

from dmw.kernel.json_forms import compact_json_text
from dmw.kernel.refs import CollectionVersionRef
from dmw.seeding.failures import SeedingFailedError

if TYPE_CHECKING:
    from collections.abc import Iterator

    from dmw.content.public.corpus import SeedSource
    from dmw.seeding.api_client import CorpusSummary, DmwApiClient
    from dmw.seeding.process_seed import CorpusSeed

CORPUS_IMPORT_CHUNK_DOCUMENTS: Final = 2000
"""A batch took about 50 s in a local rehearsal, syncing Git objects to disk.
The client waits 120 s."""
MERGED_IMPORTS_READ: Final = 200
"""How many of the project's merged corpus imports, newest first, a load looks through for the
source its corpus records; one recorded further back counts as none, and the load refuses."""
OPEN_PROPOSALS_READ: Final = 200
"""How many of the project's open corpus change sets a move looks through for its own."""


@dataclass(frozen=True, slots=True)
class CorpusSeedReport:
    corpus_id: str
    corpus_version: str
    corpus_changed: bool
    source_provenance: str | None = None


def import_corpus(
    api: DmwApiClient, project_id: str, corpus: CorpusSeed, *, move_source: bool = False
) -> CorpusSeedReport:
    existing = [entry for entry in api.corpora(project_id) if entry.name == corpus.name]
    if existing and corpus.documents_json_lines and not move_source:
        _require_recorded_source(api, project_id, existing[0].corpus_id, corpus.source)
    if existing and corpus.documents_json_lines and move_source:
        return _moved_corpus(api, project_id, existing[0], corpus)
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
    for index, chunk in enumerate(_document_chunks(corpus.documents_json_lines)):
        # An existing corpus takes the seed's segmentation with the first chunk, on the version
        # read above, so the source evidence recorded after it matches (D-7; Sol round 1, P1).
        settle = {
            "segmentation": compact_json_text(corpus.segmentation.model_dump(mode="json")),
            "expected_version": str(CollectionVersionRef.parse(version).commit),
        }
        imported = api.import_json_lines(
            summary.corpus_id, chunk, **({} if index > 0 or not existing else settle)
        )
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
            "expected_version": str(CollectionVersionRef.parse(report.corpus_version).commit),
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


def recorded_source_commit(api: DmwApiClient, project_id: str, corpus_id: str) -> str | None:
    """The source commit of the newest merged import into the corpus that records one: the
    seed source a load recorded (`record_seed_source`) or a source update's."""
    merged = api.json(
        "GET",
        f"/projects/{project_id}/corpus-change-sets",
        query={"state": "merged", "limit": str(MERGED_IMPORTS_READ)},
    )
    for listed in merged if isinstance(merged, list) else []:
        identifier = listed.get("change_set_id") if isinstance(listed, dict) else None
        if not isinstance(identifier, str):
            continue
        read = api.json("GET", f"/content/corpus-change-sets/{identifier}", query={"limit": "1"})
        if not isinstance(read, dict) or read.get("corpus_id") != corpus_id:
            continue
        provenance = read.get("provenance")
        version = provenance.get("source_version") if isinstance(provenance, dict) else None
        if isinstance(version, dict) and isinstance(new := version.get("new"), str):
            return new
    return None


def _require_recorded_source(
    api: DmwApiClient, project_id: str, corpus_id: str, source: SeedSource | None
) -> None:
    """Refuse documents whose source commit is not the one the corpus records: another
    commit, one where it records none, or none (no evidence) where it records one. Without
    evidence on either side, as the fictional seeds load, nothing is compared."""
    recorded = recorded_source_commit(api, project_id, corpus_id)
    if recorded == (None if source is None else source.commit):
        return
    held = "records no source commit" if recorded is None else f"records {recorded}"
    given = (
        "carry no source evidence"
        if source is None
        else f"come from {source.repository}@{source.commit}"
    )
    message = (
        f"The corpus {corpus_id} {held}; these documents {given}, and importing them would "
        "replace its documents' texts. Load the documents of the recorded commit, or pass "
        "--move-corpus-source to move it."
    )
    raise SeedingFailedError(message)


def _moved_corpus(
    api: DmwApiClient, project_id: str, summary: CorpusSummary, corpus: CorpusSeed
) -> CorpusSeedReport:
    """A move of an existing corpus goes through review (Q-30) with its impact report
    (Q-115 (b)): propose every document as one corpus change set and stop, naming what it
    changes and what rests on it, for a curator to merge or scrap in the app. A move already
    waiting is reported again, not proposed twice. Once the corpus holds these documents,
    nothing is proposed or imported: the caller records their source on the version read."""
    assert corpus.documents_json_lines is not None  # noqa: S101 - the caller checked it
    source = corpus.source
    title = f"Move {corpus.name} to {'another source' if source is None else source.commit}"
    whole = source is not None and source.selection == "all"
    waiting = _open_proposal(api, project_id, title) or api.propose_json_lines(
        summary.corpus_id,
        corpus.documents_json_lines,
        proposal_title=title,
        # A full source is the whole corpus: the curator sees its removals in the same review.
        mode="replace_all" if whole else "upsert",
        segmentation=compact_json_text(corpus.segmentation.model_dump(mode="json")),
    )
    if waiting is None:
        return CorpusSeedReport(summary.corpus_id, summary.latest_version, corpus_changed=False)
    read = api.json("GET", f"/content/corpus-change-sets/{waiting}", query={"limit": "1"})
    impact = api.json("GET", f"/content/corpus-change-sets/{waiting}/impact")
    documents = read.get("counts", {}) if isinstance(read, dict) else {}
    anchors = impact.get("counts", {}) if isinstance(impact, dict) else {}
    moved = isinstance(read, dict) and read.get("corpus_moved") is True
    message = (
        f"The corpus move waits for review as corpus change set {waiting}. Documents: "
        + _counted(documents, ("added", "modified", "removed", "unchanged"))
        + ". What rests on the changed documents: "
        + _counted(anchors, ("unchanged", "moved", "changed", "removed"))
        + (
            ". The corpus changed since it was proposed: scrap it and load again"
            if moved
            else ". A curator merges or scraps it in the app; after a merge, load again with "
            "--move-corpus-source to record the source"
        )
        + "."
    )
    raise SeedingFailedError(message)


def _open_proposal(api: DmwApiClient, project_id: str, title: str) -> str | None:
    """The project's open corpus change set of this title, as a load left it, even one whose
    answer it never received (a proxy's timeout); None if there is none."""
    listed = api.json(
        "GET",
        f"/projects/{project_id}/corpus-change-sets",
        query={"state": "open", "limit": str(OPEN_PROPOSALS_READ)},
    )
    for entry in listed if isinstance(listed, list) else []:
        if isinstance(entry, dict) and entry.get("title") == title:
            identifier = entry.get("change_set_id")
            return identifier if isinstance(identifier, str) else None
    return None


def _counted(counts: object, names: tuple[str, ...]) -> str:
    found = counts if isinstance(counts, dict) else {}
    return ", ".join(f"{found.get(name, 0)} {name}" for name in names)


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
