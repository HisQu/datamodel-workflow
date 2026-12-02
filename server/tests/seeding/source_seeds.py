"""A fictional seed whose one-document corpus carries source evidence, at a chosen commit: the
fixture of the seed-source and corpus-move tests."""

from __future__ import annotations

import shutil
from typing import TYPE_CHECKING

from dmw.content.public.corpus import SegmentationConfiguration
from dmw.content.public.versioning import canonical_json_bytes
from dmw.kernel.digests import sha256_digest
from dmw.kernel.json_forms import compact_json_text, readable_json_bytes
from dmw.seeding.process_seed import git_blob_id
from tests.seed.seed_files import SEED_DIRECTORY

if TYPE_CHECKING:
    from pathlib import Path

RECORDED_COMMIT = "a" * 40
"""The source commit the project's corpus records from its first load."""
OTHER_COMMIT = "b" * 40
"""Another commit of the same source: a load from it would rewrite the documents' texts."""


def upstream(tmp_path: Path) -> Path:
    """The local repository a test's source follows; the seed's evidence names it."""
    return tmp_path / "upstream"


def fictional_source_seed(
    tmp_path: Path,
    commit: str,
    *,
    all_records: bool,
    segmentation: bytes | None = None,
    text: str = "Fabelbach, a fictional entry.",
) -> Path:
    directory = tmp_path / "seed"
    (directory / "items/tools").mkdir(parents=True)
    tool = SEED_DIRECTORY.parent / "rg/items/tools/convert-rg-source.py"
    shutil.copyfile(tool, directory / "items/tools/converter.py")
    (directory / "corpus").mkdir()
    segmentation = segmentation or (SEED_DIRECTORY / "corpus/segmentation.json").read_bytes()
    (directory / "corpus/segmentation.json").write_bytes(segmentation)
    record = {"key": "fictional-1", "text": text, "metadata": {"volume": "1"}}
    payload = compact_json_text(record).encode() + b"\n"
    (directory / "corpus/documents.jsonl").write_bytes(payload)
    source = {
        "repository": str(upstream(tmp_path)),
        "commit": commit,
        "converter": "01a17e05-0f00-75e0-8961-abb1bb6a944c@" + git_blob_id(tool.read_bytes()),
        "converter_version": "fixture-converter/1",
        "selection": "all" if all_records else ["fictional-1"],
        "payload_sha256": sha256_digest(payload),
        "verification": [
            {
                "fact": "commit",
                "status": "verified",
                "note": "Fictional source fixture at this commit.",
            }
        ],
        "segmentation_sha256": sha256_digest(
            canonical_json_bytes(
                SegmentationConfiguration.model_validate_json(segmentation).model_dump(mode="json")
            )
        ),
    }
    (directory / "corpus/source.json").write_bytes(readable_json_bytes(source))
    (directory / "seed.json").write_bytes(
        readable_json_bytes(
            {
                "format": "dmw-seed/2",
                "corpus_source": "corpus/source.json",
            }
        )
    )
    return directory
