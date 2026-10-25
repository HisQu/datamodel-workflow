"""Invented corpora for tests. No real records: every name, place and text is made up.

`REGISTER_*` is shaped like the RG case study: each entry has a head (the petitioner) and
numbered subentries, each subentry one petition. `FLAT_*` is a plain stack of notes.
"""

from __future__ import annotations

from typing import Final

from dmw.content.public.corpus import CorpusImportRecord, SegmentationConfiguration, SplitRule

REGISTER_SEGMENTATION: Final = SegmentationConfiguration(
    format="dmw-segmentation/1",
    document_segment_type="entry",
    rules={
        "entry": SplitRule(
            boundary_pattern=r"(?m)^\d+\.\s",
            leading_segment_type="head",
            repeated_segment_type="subentry",
            trim_whitespace=True,
        ),
    },
)

REGISTER_WITH_SENTENCES_SEGMENTATION: Final = SegmentationConfiguration(
    format="dmw-segmentation/1",
    document_segment_type="entry",
    rules={
        "entry": SplitRule(
            boundary_pattern=r"(?m)^\d+\.\s",
            leading_segment_type="head",
            repeated_segment_type="subentry",
            trim_whitespace=True,
        ),
        "subentry": SplitRule(
            boundary_pattern=r"(?m)(?:^|; )(?P<start>\S)",
            leading_segment_type=None,
            repeated_segment_type="clause",
            trim_whitespace=True,
        ),
    },
)

FLAT_SEGMENTATION: Final = SegmentationConfiguration(
    format="dmw-segmentation/1", document_segment_type="note", rules={}
)

REGISTER_ENTRY_TEXT: Final = (
    "Ortwin Fabelmann, cleric of the invented diocese of Nirgendwo.\n"
    "1. Asks for a benefice in Sonstwo; granted.\n"
    "2. Asks for a dispensation; refused."
)

REGISTER_RECORDS: Final = (
    CorpusImportRecord(key="1/1", text=REGISTER_ENTRY_TEXT, metadata={"volume": "1"}),
    CorpusImportRecord(
        key="1/2",
        text="Imma Erfunden, abbess of a made-up convent.\n1. Asks for protection.",
        metadata={"volume": "1"},
    ),
    CorpusImportRecord(key="1/3", text="Konrad Beispiel, layman. No petitions recorded."),
)

FLAT_RECORDS: Final = (
    CorpusImportRecord(key="note-a", text="A fictional note about nothing in particular."),
    CorpusImportRecord(key="note-b", text="Another invented note.\n1. Not a subentry here."),
)
