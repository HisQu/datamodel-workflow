"""The seed's sample: deterministic, spread over each volume, and always holding the
documents saved example runs name."""

from __future__ import annotations

import argparse
import json
import shutil
from typing import TYPE_CHECKING

import pytest

from dmw_rg.conversion_output import open_conversion
from dmw_rg.prepare import converted
from dmw_rg.prepare import main as prepare_main
from dmw_rg.sample import (
    SampleError,
    SampleRequest,
    main,
    recording_keys,
    sample_request,
    write_sample,
)
from dmw_rg.source import SourceError
from tests.conftest import FIXTURE_SOURCE_DIRECTORY

if TYPE_CHECKING:
    from pathlib import Path


def _keys(path: Path) -> list[str]:
    return [json.loads(line)["key"] for line in path.read_bytes().splitlines()]


def _all_keys(converted_directory: Path) -> dict[str, list[str]]:
    conversion = open_conversion(converted_directory)
    return {
        volume.name: [json.loads(line)["key"] for line in volume.documents.lines()]
        for volume in conversion.volumes
    }


def test_a_sample_spreads_evenly_and_is_the_same_bytes_every_time(
    converted_directory: Path, tmp_path: Path
) -> None:
    keys = _all_keys(converted_directory)
    volume, documents = max(keys.items(), key=lambda pair: len(pair[1]))
    request = SampleRequest(volumes=(volume,), per_volume=2, included_keys=frozenset())
    first, second = tmp_path / "first.jsonl", tmp_path / "second.jsonl"

    result = write_sample(open_conversion(converted_directory), request, first)
    write_sample(open_conversion(converted_directory), request, second)

    assert result.documents == 2
    assert _keys(first) == [documents[0], documents[len(documents) // 2]]
    assert first.read_bytes() == second.read_bytes()


def test_without_named_volumes_the_sample_takes_every_volume_rg_10_included(
    converted_directory: Path, tmp_path: Path
) -> None:
    """Spec (orchestrator's rg-regest-split brief, 26 Nov): RG 10 shows Max's head/regest
    split, so the seed's default sample holds RG 10 beside RG 1 to RG 9."""
    keys = _all_keys(converted_directory)
    arguments = argparse.Namespace(
        per_volume=1, include_keys_from=None, include_example_sources=None, all=False
    )
    conversion = open_conversion(converted_directory)
    output = tmp_path / "sample.jsonl"

    write_sample(conversion, sample_request(conversion, arguments), output)

    assert "RG 10" in keys
    assert _keys(output) == [documents[0] for documents in keys.values()]


def test_keys_of_saved_runs_are_added_from_any_volume(
    converted_directory: Path, tmp_path: Path
) -> None:
    keys = _all_keys(converted_directory)
    volumes = sorted(keys)
    wanted = keys[volumes[-1]][-1]
    runs = tmp_path / "runs"
    runs.mkdir()
    (runs / "a-run.json").write_text(json.dumps({"corpus_keys": [wanted]}), encoding="utf-8")
    output = tmp_path / "sample.jsonl"
    request = SampleRequest(volumes=(volumes[0],), per_volume=1, included_keys=recording_keys(runs))

    result = write_sample(open_conversion(converted_directory), request, output)

    assert _keys(output) == [keys[volumes[0]][0], wanted]
    assert result.included_keys_found == 1


def test_the_documents_the_seeds_examples_name_as_their_source_are_added(
    converted_directory: Path, tmp_path: Path
) -> None:
    """Spec (DMW's orchestrator and F158's coder, 3 Nov): `just seed-rg` loads the documents
    the RG seed's few-shot examples name as their `source`, selected as
    seed/rg/document_records.py selects them (a document record whose version an example
    names), so a sample-loaded RG keeps its examples (seeding/document_versions.py: a source
    the corpus lacks gets no loaded version). A record no example names adds nothing."""
    keys = _all_keys(converted_directory)
    volumes = sorted(keys)
    named, unnamed = keys[volumes[-1]][-1], keys[volumes[-1]][-2]
    seed = tmp_path / "seed"
    examples = seed / "rg-derived" / "items" / "few-shot-examples"
    examples.mkdir(parents=True)
    digest = "sha256:" + "0" * 64
    records = [
        {"key": named, "text_sha256": digest, "version": f"named@{'1' * 40}"},
        {"key": unnamed, "text_sha256": digest, "version": f"unnamed@{'2' * 40}"},
    ]
    document_records = {"format": "dmw-seed-document-records/1", "documents": records}
    (seed / "document-records.json").write_text(json.dumps(document_records), encoding="utf-8")
    for name, source in (("an-example", f"named@{'1' * 40}"), ("sourceless", None)):
        (examples / f"{name}.json").write_text(json.dumps({"source": source}), encoding="utf-8")
    arguments = argparse.Namespace(
        per_volume=1, include_keys_from=None, include_example_sources=seed, all=False
    )
    conversion = open_conversion(converted_directory)
    output = tmp_path / "sample.jsonl"

    write_sample(conversion, sample_request(conversion, arguments, (volumes[0],)), output)

    assert _keys(output) == [keys[volumes[0]][0], named]


def test_a_key_the_conversion_lacks_is_refused_and_nothing_is_left(
    converted_directory: Path, tmp_path: Path
) -> None:
    output = tmp_path / "sample.jsonl"
    request = SampleRequest(volumes=None, per_volume=1, included_keys=frozenset({"19999999"}))

    with pytest.raises(SampleError, match="19999999"):
        write_sample(open_conversion(converted_directory), request, output)

    assert not output.exists()


def test_all_writes_every_document_in_volume_order(
    converted_directory: Path, tmp_path: Path
) -> None:
    output = tmp_path / "all.jsonl"

    exit_code = main(
        [
            "--conversion-directory",
            str(converted_directory),
            "--output-file",
            str(output),
            "--all",
        ]
    )

    assert exit_code == 0
    conversion = open_conversion(converted_directory)
    assert _keys(output) == [
        json.loads(line)["key"]
        for volume in conversion.volumes
        for line in volume.documents.lines()
    ]


def test_an_unknown_volume_is_refused(converted_directory: Path, tmp_path: Path) -> None:
    request = SampleRequest(volumes=("RG 99",), per_volume=1, included_keys=frozenset())

    with pytest.raises(SampleError, match="RG 99"):
        write_sample(open_conversion(converted_directory), request, tmp_path / "s.jsonl")


def test_prepare_converts_once_per_source_and_writes_the_sample(tmp_path: Path) -> None:
    work = tmp_path / "work"
    rg_data = tmp_path / "RG_data"
    shutil.copytree(FIXTURE_SOURCE_DIRECTORY, rg_data / "rg_json")
    base = ["--rg-data", str(rg_data), "--work-directory", str(work)]

    assert prepare_main([*base, "--per-volume", "1"]) == 0
    assert prepare_main([*base, "--all"]) == 0

    assert len(list(work.glob("conversion-*"))) == 1
    sample, everything = _keys(work / "sample.jsonl"), _keys(work / "all.jsonl")
    assert 0 < len(sample) < len(everything)


def test_prepare_says_where_rg_data_should_be(tmp_path: Path) -> None:
    with pytest.raises(SourceError, match="RG_DATA_DIRECTORY"):
        converted(tmp_path, tmp_path / "work")
