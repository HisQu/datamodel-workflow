"""What a corpus version holds, in counts and kinds only (mcp-endpoint.md, `describe_corpus`):
its documents, its segments by type and the metadata keys, never a text. The count comes from
the listing; types and keys from the first `DESCRIBED_DOCUMENTS`, so a large corpus answers
quickly."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.content.domain.documents import Segment
    from dmw.content.services.corpus.corpora import CorpusService
    from dmw.kernel.refs import CollectionVersionRef

DESCRIBED_DOCUMENTS: Final = 200


@dataclass(frozen=True, slots=True)
class CorpusDescription:
    version: CollectionVersionRef
    documents: int
    described_documents: int
    """The documents `segment_types` and `metadata_keys` count."""
    segment_types: Mapping[str, int]
    """Each segment type, the document's own included, with its number of segments."""
    metadata_keys: tuple[str, ...]


async def describe_corpus_version(
    corpora: CorpusService, version: CollectionVersionRef
) -> CorpusDescription:
    total = (await corpora.list_documents(version, offset=0, limit=1)).total_document_count
    types: Counter[str] = Counter()
    keys: set[str] = set()
    described = 0
    async for found in corpora.iter_documents(version):
        keys.update(found.document.metadata)
        pending: list[Segment] = [found.document.root_segment]
        while pending:
            segment = pending.pop()
            types[segment.segment_type] += 1
            pending.extend(segment.children)
        described += 1
        if described >= DESCRIBED_DOCUMENTS:
            break
    return CorpusDescription(
        version, total, described, dict(sorted(types.items())), tuple(sorted(keys))
    )
