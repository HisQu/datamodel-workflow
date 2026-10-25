"""Read checked seed corpus evidence, including sidecars from corpus preparation."""

import json
from pathlib import Path

from dmw.content.public.corpus import SeedSource, SegmentationConfiguration
from dmw.content.public.versioning import canonical_json_bytes
from dmw.kernel.digests import sha256_digest
from dmw.seeding.failures import SeedingFailedError


def read_source(path: Path | None, documents: Path | None) -> SeedSource | None:
    sidecar = (
        None if documents is None else documents.with_suffix(documents.suffix + ".source.json")
    )
    if sidecar is not None and sidecar.is_file():
        path = sidecar
    if path is None:
        return None
    try:
        document = json.loads(path.read_bytes())
        if document is None:
            return None
        source = SeedSource.model_validate(document)
    except (OSError, ValueError) as error:
        message = f"Seed corpus source {path} cannot be read: {error}"
        raise SeedingFailedError(message) from error
    # Legacy external records cannot borrow another selection's source claim.
    if (
        documents is not None
        and (sidecar is None or not sidecar.is_file())
        and documents.is_file()
        and sha256_digest(documents.read_bytes()) != source.payload_sha256
    ):
        return None
    return source


def check_source(
    source: SeedSource | None, payload: bytes | None, segmentation: SegmentationConfiguration
) -> None:
    if source is None or payload is None:
        return
    if sha256_digest(payload) != source.payload_sha256:
        message = "Seed corpus payload digest differs from its source provenance."
        raise SeedingFailedError(message)
    if (
        sha256_digest(canonical_json_bytes(segmentation.model_dump(mode="json")))
        != source.segmentation_sha256
    ):
        message = "Seed corpus segmentation digest differs from its source provenance."
        raise SeedingFailedError(message)
