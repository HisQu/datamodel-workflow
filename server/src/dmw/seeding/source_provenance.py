"""Read checked seed corpus evidence, including sidecars from corpus preparation."""

import json
from dataclasses import dataclass
from pathlib import Path

from dmw.content.public.corpus import SeedSource, SegmentationConfiguration
from dmw.content.public.versioning import canonical_json_bytes
from dmw.kernel.digests import sha256_digest
from dmw.seeding.failures import SeedingFailedError


@dataclass(frozen=True, slots=True)
class SourceEvidence:
    source: SeedSource | None
    dropped: str | None = None
    """Why the seed's descriptor was not used: it describes other documents."""


def corpus_source(
    descriptor: Path | None,
    documents: Path | None,
    payload: bytes | None,
    segmentation: SegmentationConfiguration,
) -> SourceEvidence:
    """The evidence for the corpus loaded: the named documents' own sidecar, else the seed's
    descriptor. Evidence that does not match its own documents fails the load. The seed's
    descriptor against other named documents is dropped and reported: legacy external
    records cannot borrow another selection's source claim."""
    sidecar = (
        None if documents is None else documents.with_suffix(documents.suffix + ".source.json")
    )
    own = sidecar is not None and sidecar.is_file()
    path = sidecar if own else descriptor
    source = None if path is None else _read(path)
    if path is None or source is None or payload is None:
        return SourceEvidence(source)
    if sha256_digest(payload) != source.payload_sha256:
        if documents is not None and not own:
            return SourceEvidence(None, dropped=f"{path.name} describes other documents")
        message = "Seed corpus payload digest differs from its source provenance."
        raise SeedingFailedError(message)
    if (
        sha256_digest(canonical_json_bytes(segmentation.model_dump(mode="json")))
        != source.segmentation_sha256
    ):
        message = "Seed corpus segmentation digest differs from its source provenance."
        raise SeedingFailedError(message)
    return SourceEvidence(source)


def _read(path: Path) -> SeedSource | None:
    try:
        document = json.loads(path.read_bytes())
        return None if document is None else SeedSource.model_validate(document)
    except (OSError, ValueError) as error:
        message = f"Seed corpus source {path} cannot be read: {error}"
        raise SeedingFailedError(message) from error
