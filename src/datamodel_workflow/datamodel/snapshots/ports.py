"""Small structural contracts and data shared by snapshot I/O boundaries."""

from __future__ import annotations
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from typing import Literal, Protocol
from urllib.parse import urlsplit
from datamodel_workflow.core.context import RefType
from datamodel_workflow.datamodel.snapshots.models import PinnedSource, SnapshotManifest

Freshness = Literal["verified", "stale"]


@dataclass(frozen=True)
class ResolvedRef:
    repository: str
    ref_type: RefType
    ref_name: str
    commit_sha: str
    freshness: Freshness
    ref_moved: bool = False


@dataclass(frozen=True)
class ResolvedFile:
    source: PinnedSource
    ref: ResolvedRef

    @property
    def freshness(self) -> Freshness:
        return self.ref.freshness

    @property
    def ref_moved(self) -> bool:
        return self.ref.ref_moved


@dataclass(frozen=True)
class PinnedDirectoryFile:
    name: str
    path: str
    blob_sha: str


@dataclass(frozen=True)
class HttpRdfResponse:
    requested_url: str
    final_url: str
    media_type: str
    rdf_format: str
    raw: bytes


@dataclass(frozen=True)
class LinkedDataPolicy:
    enabled: bool = False
    max_documents: int = 24
    max_total_bytes: int = 8_000_000
    max_document_bytes: int = 2_000_000
    max_triples: int = 100_000
    max_depth: int = 3
    timeout_seconds: float = 8.0
    max_redirects: int = 8
    max_attempts: int = 48
    max_total_seconds: float = 90.0
    refresh_seconds: int = 3600
    document_sources: tuple[tuple[str, str], ...] = ()

    def __post_init__(self) -> None:
        if (
            self.max_documents < 1
            or self.max_total_bytes < 1
            or self.max_document_bytes < 1
            or self.max_triples < 1
            or self.max_depth < 0
            or self.timeout_seconds <= 0
            or self.max_redirects < 0
            or self.max_attempts < 1
            or self.max_total_seconds <= 0
            or self.refresh_seconds < 0
        ):
            raise ValueError(
                "Linked Data bounds must be positive (depth and redirects may be zero)"
            )
        sources = self.document_sources
        if isinstance(sources, Mapping):
            sources = tuple(sources.items())
        if not isinstance(sources, (tuple, list)):
            raise ValueError(
                "document_sources must map document IRIs to retrieval URLs"
            )
        entries: list[tuple[str, str]] = []
        for entry in sources:
            if not isinstance(entry, (tuple, list)) or len(entry) != 2:
                raise ValueError(
                    "document_sources entries must pair a document IRI and retrieval URL"
                )
            document_iri, retrieval_url = entry
            if not isinstance(document_iri, str) or not isinstance(retrieval_url, str):
                raise ValueError("document_sources entries must contain URL strings")
            for url in (document_iri, retrieval_url):
                parts = urlsplit(url)
                if (
                    url != url.strip()
                    or any(character.isspace() for character in url)
                    or parts.scheme not in {"http", "https"}
                    or not parts.hostname
                    or parts.username
                    or parts.password
                    or parts.fragment
                ):
                    raise ValueError(
                        "document_sources require anonymous HTTP(S) document URLs"
                    )
            entries.append((document_iri, retrieval_url))
        if len({document_iri for document_iri, _ in entries}) != len(entries):
            raise ValueError("document_sources document IRIs must be distinct")
        object.__setattr__(self, "document_sources", tuple(sorted(entries)))

    def recorded_policy(self) -> dict[str, bool | int | float | dict[str, str]]:
        """Record retrieval overrides when they are part of the selected policy."""
        result = asdict(self)
        if self.document_sources:
            result["document_sources"] = dict(self.document_sources)
        else:
            result.pop("document_sources")
        return result


class SourceReader(Protocol):
    def resolve_ref(
        self,
        repository: str,
        ref_type: RefType,
        ref_name: str,
        *,
        allow_stale: bool = False,
    ) -> ResolvedRef: ...
    def read_pinned_file(
        self, repository: str, commit_sha: str, path: str
    ) -> PinnedSource: ...


class ContentStore(Protocol):
    def get_source(
        self, repository: str, commit_sha: str, path: str
    ) -> PinnedSource | None: ...
    def get_manifest(self, closure_sha256: str) -> SnapshotManifest | None: ...
    def put_manifest(self, manifest: SnapshotManifest) -> None: ...
    def get_linked_blob(self, sha256: str) -> bytes | None: ...
    def put_linked_blob(self, content: bytes) -> str: ...
    def get_recent_discovery(self, key: str) -> str | None: ...
    def put_recent_discovery(self, key: str, closure_sha256: str) -> None: ...


class LinkedDataReader(Protocol):
    def __call__(self, url: str, policy: LinkedDataPolicy, /) -> HttpRdfResponse: ...
