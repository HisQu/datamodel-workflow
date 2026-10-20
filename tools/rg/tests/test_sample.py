"""The seed's sample: deterministic, spread over each volume, and always holding the
documents saved example runs name."""

from __future__ import annotations

import json
import shutil
from typing import TYPE_CHECKING

import pytest

from dmw_rg.conversion_output import open_conversion
from dmw_rg.prepare import converted
from dmw_rg.prepare import main as prepare_main
from dmw_rg.sample import SampleError, SampleRequest, main, recording_keys, write_sample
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
