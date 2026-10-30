"""Spec: second review of the seed format: a seed source names its Git commit verified only
when the conversion read exactly the commit's volumes, and only then claims `all`, so a
later source connection never takes an incomplete working tree as the full commit. Final
review: the bytes compared are the ones the conversion read, not the files present later.
Fictional volumes only.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Final

import pytest
from dmw.content.public.corpus import SegmentationConfiguration
from dmw.kernel.digests import sha256_digest
from dmw.kernel.json_forms import readable_json_bytes

from dmw_rg.conversion import convert_corpus
from dmw_rg.conversion_output import open_conversion
from dmw_rg.seed_source import write_seed_source
from tests.conftest import FIXTURE_SOURCE_DIRECTORY

CONVERTER_ITEM: Final = (
    Path(__file__).parents[3] / "server/seed/rg/items/tools/convert-rg-source.py"
)


def _git(directory: Path, *arguments: str) -> str:
    result = subprocess.run(  # noqa: S603 - fixed test commands, no shell
        ["git", "-C", str(directory), *arguments],  # noqa: S607
        capture_output=True,
        check=True,
    )
    return result.stdout.decode().strip()


@pytest.mark.parametrize(
    "changed", ["nothing", "deleted volume", "added volume", "converted edit, then restored"]
)
def test_the_commit_is_verified_only_for_its_complete_volume_inventory(
    tmp_path: Path, changed: str
) -> None:
    rg_data = tmp_path / "RG_data"
    shutil.copytree(FIXTURE_SOURCE_DIRECTORY, rg_data / "rg_json")
    if changed == "added volume":
        (rg_data / "rg_json/rg2.json").rename(tmp_path / "rg2.json")
    _git(rg_data, "init", "-q")
    _git(rg_data, "-c", "core.autocrlf=false", "add", "rg_json")
    _git(
        rg_data,
        "-c",
        "user.name=Fictional Preparer",
        "-c",
        "user.email=preparer@example.invalid",
        "commit",
        "-q",
        "-m",
        "Fictional volumes",
    )
    if changed == "deleted volume":
        (rg_data / "rg_json/rg2.json").unlink()
    elif changed == "added volume":
        (tmp_path / "rg2.json").rename(rg_data / "rg_json/rg2.json")
    elif changed == "converted edit, then restored":
        volume = rg_data / "rg_json/rg1.json"
        volume.write_bytes(volume.read_bytes().replace(b"Abardus", b"Edited", 1))
    convert_corpus(rg_data / "rg_json", tmp_path / "converted")
    conversion = open_conversion(tmp_path / "converted")
    if changed == "converted edit, then restored":
        _git(rg_data, "-c", "core.autocrlf=false", "checkout", "--", "rg_json")
    output = tmp_path / "all.jsonl"
    output.write_bytes(
        b"".join(volume.documents.path.read_bytes() for volume in conversion.volumes)
    )

    written = write_seed_source(
        rg_data=rg_data,
        output=output,
        conversion=conversion,
        converter_item=CONVERTER_ITEM,
        repository="https://example.invalid/register.git",
        all_records=True,
        commit=_git(rg_data, "rev-parse", "HEAD"),
    )

    evidence = json.loads(written.read_bytes())
    # Spec: seed-rg must accept prepared source evidence with the RG seed's segmentation.
    seed_segmentation = SegmentationConfiguration.model_validate_json(
        (CONVERTER_ITEM.parents[2] / "corpus/segmentation.json").read_bytes()
    )
    assert evidence["segmentation_sha256"] == sha256_digest(
        readable_json_bytes(seed_segmentation.model_dump(mode="json"))
    )
    (commit,) = [fact for fact in evidence["verification"] if fact["fact"] == "commit"]
    if changed == "nothing":
        assert commit["status"] == "verified"
        assert evidence["selection"] == "all"
    else:
        assert commit["status"] == "unverified"
        assert set(evidence["selection"]) == {
            json.loads(line)["key"] for line in output.read_bytes().splitlines()
        }
