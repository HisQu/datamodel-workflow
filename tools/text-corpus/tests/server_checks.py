"""The server's own checks on an import: its JSON Lines parser with the shipped limits, and
its check of pre-split segment trees against the text (content D-7, Q-31)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.content.corpus.import_input import ImportLimits, parse_json_lines
from dmw.content.corpus.input_segments import input_segment_trees
from dmw.content.domain.segmentation import SegmentationConfiguration
from dmw.kernel.config import load_settings

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.content.domain.documents import Segment

_CONTENT: Final = load_settings(local_configuration_file=None).content
LIMITS: Final = ImportLimits(
    maximum_import_bytes=_CONTENT.maximum_import_bytes,
    maximum_documents_per_import=_CONTENT.maximum_documents_per_import,
    maximum_document_characters=_CONTENT.maximum_document_characters,
)


def server_accepts(content: bytes, segmentation: object) -> Mapping[str, Segment]:
    """The checked trees by key; raises the server's `DmwError` if it would refuse."""
    records = parse_json_lines(content, LIMITS)
    configuration = SegmentationConfiguration.model_validate(segmentation)
    trees = input_segment_trees(
        records, configuration, maximum_segment_depth=_CONTENT.maximum_segment_depth
    )
    assert trees is not None
    return trees
