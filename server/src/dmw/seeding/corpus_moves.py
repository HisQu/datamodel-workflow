"""A move of an existing corpus to documents of another source commit (#201): reviewed, never
direct (Q-30), with its impact report (Q-115 (b)).

The move proposes every document as one corpus change set, under a key that names the corpus,
the target commit and the payload's digest. A repeated or overlapping call with the same
documents returns that change set, never a second one (the corpus change-set service's keyed
proposals). A curator merges or scraps it in the app. Only that change set, merged, lets the
load record the documents' source; a corpus that holds the documents without it is refused,
never advanced unreviewed. Built provisionally, awaiting acceptance."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.kernel.digests import sha256_digest
from dmw.kernel.json_forms import compact_json_text
from dmw.seeding.corpus_loading import CorpusSeedReport
from dmw.seeding.failures import SeedingFailedError

if TYPE_CHECKING:
    from dmw.seeding.api_client import DmwApiClient
    from dmw.seeding.process_seed import CorpusSeed

_DOCUMENT_COUNTS = ("added", "modified", "removed", "unchanged")
_ANCHOR_COUNTS = ("unchanged", "moved", "changed", "removed")


def move_corpus(api: DmwApiClient, project_id: str, corpus: CorpusSeed) -> CorpusSeedReport:
    """The project's corpus once the keyed move of these documents is merged; otherwise
    `SeedingFailedError` naming the change set waiting for review, or why nothing moves."""
    documents, source = corpus.documents_json_lines, corpus.source
    if documents is None or source is None:
        message = (
            "A move needs the seed's documents and their source evidence (corpus/source.json)."
        )
        raise SeedingFailedError(message)
    existing = [entry for entry in api.corpora(project_id) if entry.name == corpus.name]
    if not existing:
        message = f"The project has no corpus {corpus.name!r} to move; nothing was written."
        raise SeedingFailedError(message)
    summary = existing[0]
    proposed = api.propose_json_lines(
        summary.corpus_id,
        documents,
        proposal_title=f"Move {corpus.name} to {source.commit}",
        client_key=f"corpus-move:{summary.corpus_id}:{source.commit}:{sha256_digest(documents)}",
        # A full source is the whole corpus: the curator sees its removals in the same review.
        mode="replace_all" if source.selection == "all" else "upsert",
        segmentation=compact_json_text(corpus.segmentation.model_dump(mode="json")),
    )
    if proposed is None:
        message = (
            f"The corpus {summary.corpus_id} already holds these documents, but no reviewed move "
            "of them was merged, so their source is not recorded; nothing was written."
        )
        raise SeedingFailedError(message)
    path = f"/content/corpus-change-sets/{proposed}"
    read = api.json("GET", path, query={"limit": "1"})
    view = read if isinstance(read, dict) else {}
    change_set = view.get("change_set")
    state = change_set.get("state") if isinstance(change_set, dict) else None
    if state == "merged":
        return CorpusSeedReport(summary.corpus_id, summary.latest_version, corpus_changed=False)
    impact = api.json("GET", f"{path}/impact")
    anchors = impact.get("counts") if isinstance(impact, dict) else None
    next_step = (
        "It was scrapped, so it is not proposed again; reopen it in the app to review it again"
        if state == "scrapped"
        else "The corpus changed since it was proposed: scrap it and load again"
        if view.get("corpus_moved") is True
        else "A curator merges or scraps it in the app; after a merge, load again with "
        "--move-corpus-source to record the source"
    )
    message = (
        f"The corpus move is corpus change set {proposed} ({state}). Documents: "
        f"{_counted(view.get('counts'), _DOCUMENT_COUNTS)}. What rests on the changed "
        f"documents: {_counted(anchors, _ANCHOR_COUNTS)}. {next_step}."
    )
    raise SeedingFailedError(message)


def _counted(counts: object, names: tuple[str, ...]) -> str:
    found = counts if isinstance(counts, dict) else {}
    return ", ".join(f"{found.get(name, 0)} {name}" for name in names)
