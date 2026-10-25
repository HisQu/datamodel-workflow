"""The conversion against the server's own import code: parser, limits and segmenter."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

from dmw.content.corpus.import_input import CorpusImportRecord
from dmw.content.corpus.input_segments import InputSegment, input_segment_trees
from dmw.content.corpus.segmenter import prepare_segmentation, segment_text
from dmw.content.domain.segmentation import SegmentationConfiguration, SegmentSource
from dmw.kernel.config import load_settings

from dmw_rg.conversion_output import ChunkLimits, open_conversion
from dmw_rg.dry_run import dry_run
from dmw_rg.output import file_sha256, json_file_bytes, json_line_bytes

if TYPE_CHECKING:
    from pathlib import Path


def test_the_server_accepts_the_documents_and_cuts_the_source_segments(
    converted_directory: Path,
) -> None:
    report = dry_run(
        open_conversion(converted_directory),
        load_settings(local_configuration_file=None).content,
        ChunkLimits(maximum_bytes=400, maximum_documents=3),
        sample_size=None,
    )
    assert report.passed, report
    assert report.chunks > 1
    assert report.documents_checked == 8
    assert report.segments_checked == 23


def test_a_segment_the_server_cuts_differently_is_reported(converted_directory: Path) -> None:
    # The first RG 2 entry has a non-ASCII head; claim the source split it one code point
    # later, and keep the manifest consistent so only the comparison can notice.
    relative_path = "segments/rg2.jsonl"
    expected_file = converted_directory / relative_path
    lines = expected_file.read_bytes().splitlines(keepends=True)
    first = json.loads(lines[0])
    first["segments"][0]["end"] += 1
    expected_file.write_bytes(json_line_bytes(first) + b"".join(lines[1:]))
    manifest_file = converted_directory / "manifest.json"
    manifest = json.loads(manifest_file.read_bytes())
    for volume in manifest["volumes"]:
        if volume["segments"]["path"] == relative_path:
            volume["segments"]["sha256"] = file_sha256(expected_file)
    manifest_file.write_bytes(json_file_bytes(manifest))

    report = dry_run(
        open_conversion(converted_directory),
        load_settings(local_configuration_file=None).content,
        ChunkLimits(maximum_bytes=1_000_000, maximum_documents=100),
        sample_size=None,
    )
    assert not report.passed
    assert report.segment_mismatch_count == 1
    assert report.segment_mismatches[0].startswith("10208693:")


def test_a_sample_checks_that_many_documents(converted_directory: Path) -> None:
    report = dry_run(
        open_conversion(converted_directory),
        load_settings(local_configuration_file=None).content,
        ChunkLimits(maximum_bytes=1_000_000, maximum_documents=100),
        sample_size=3,
    )
    assert report.passed
    assert report.documents_checked == 3


def test_the_source_split_imports_as_pre_split_segments(converted_directory: Path) -> None:
    """Q-31: the source's own split (`segments/`), given as each document's tree under the
    `entry` segment, passes the server's pre-split check and equals what the rules cut."""
    conversion = open_conversion(converted_directory)
    rules = SegmentationConfiguration.model_validate_json(conversion.segmentation_text)
    pre_split = SegmentationConfiguration(
        format="dmw-segmentation/1",
        document_segment_type=rules.document_segment_type,
        rules={},
        source=SegmentSource.INPUT,
    )
    records: list[CorpusImportRecord] = []
    for volume in conversion.volumes:
        children_by_key = {
            line["key"]: line["segments"]
            for line in map(json.loads, volume.expected_segments.lines())
        }
        for document_line in volume.documents.lines():
            document = json.loads(document_line)
            children = tuple(
                InputSegment(
                    type=child["type"],
                    ordinal=child["ordinal"],
                    start=child["start"],
                    end=child["end"],
                )
                for child in children_by_key[document["key"]]
            )
            records.append(
                CorpusImportRecord.model_validate(
                    {
                        **document,
                        "segments": InputSegment(
                            type=pre_split.document_segment_type,
                            start=0,
                            end=len(document["text"]),
                            children=children,
                        ),
                    }
                )
            )

    trees = input_segment_trees(
        records,
        pre_split,
        maximum_segment_depth=load_settings(
            local_configuration_file=None
        ).content.maximum_segment_depth,
    )

    prepared_rules = prepare_segmentation(rules)
    assert trees is not None
    assert len(trees) == 8
    for record in records:
        assert trees[record.key] == segment_text(record.text, prepared_rules), record.key
