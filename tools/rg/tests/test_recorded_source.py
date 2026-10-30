"""Spec: papercuts addition: seed preparation uses its recorded commit, never a clone's branch."""

from __future__ import annotations

import contextlib
import json
import shutil
import tempfile
from typing import TYPE_CHECKING

import pytest

from dmw_rg.prepare import main
from dmw_rg.recorded_source import recorded_checkout
from dmw_rg.source import SourceError
from tests.conftest import FIXTURE_SOURCE_DIRECTORY
from tests.test_seed_source import CONVERTER_ITEM, _git

if TYPE_CHECKING:
    from pathlib import Path


@pytest.fixture
def recorded_clone(tmp_path: Path) -> tuple[Path, Path, str]:
    clone = tmp_path / "RG_data"
    shutil.copytree(FIXTURE_SOURCE_DIRECTORY, clone / "rg_json")
    for volume in (clone / "rg_json").glob("*.json"):
        volume.write_bytes(volume.read_bytes().replace(b"\r\n", b"\n"))
    _git(clone, "init", "-q")
    _git(clone, "-c", "core.autocrlf=false", "add", "rg_json")
    _git(
        clone,
        "-c",
        "user.name=Fictional",
        "-c",
        "user.email=fictional@example.invalid",
        "commit",
        "-qm",
        "Recorded source",
    )
    recorded = _git(clone, "rev-parse", "HEAD")
    descriptor = tmp_path / "source.json"
    descriptor.write_text(_descriptor(recorded))
    return clone, descriptor, recorded


def _descriptor(commit: str) -> str:
    """A seed source descriptor (`SeedSource`) recording `commit`; the other facts are fictional."""
    return json.dumps(
        {
            "repository": "https://example.invalid/RG_data.git",
            "commit": commit,
            "converter": f"{'0' * 8}-0000-0000-0000-{'0' * 12}@{'0' * 40}",
            "converter_version": "1",
            "selection": "all",
            "payload_sha256": f"sha256:{'0' * 64}",
            "segmentation_sha256": f"sha256:{'0' * 64}",
        }
    )


@pytest.mark.parametrize("all_records", [False, True])
def test_preparation_uses_recorded_bytes_without_changing_the_input_clone(
    tmp_path: Path, recorded_clone: tuple[Path, Path, str], *, all_records: bool
) -> None:
    clone, descriptor, recorded = recorded_clone
    volume = clone / "rg_json/rg1.json"
    volume.write_bytes(volume.read_bytes().replace(b"Abardus", b"Later branch"))
    _git(clone, "checkout", "-qb", "fix/json-from-unified-xml")
    _git(clone, "-c", "core.autocrlf=false", "add", "rg_json")
    _git(
        clone,
        "-c",
        "user.name=Fictional",
        "-c",
        "user.email=fictional@example.invalid",
        "commit",
        "-qm",
        "Other branch",
    )
    volume.write_bytes(b"Uncommitted, invalid JSON")
    (clone / "rg_json/manifest.json").write_text("untracked invalid manifest")
    before = {
        path.relative_to(clone): path.read_bytes() for path in clone.rglob("*") if path.is_file()
    }
    work = tmp_path / "work"

    assert (
        main(
            [
                "--rg-data",
                str(clone),
                "--recorded-source",
                str(descriptor),
                "--work-directory",
                str(work),
                "--converter-item",
                str(CONVERTER_ITEM),
                *(["--all"] if all_records else ["--per-volume", "1"]),
            ]
        )
        == 0
    )

    output = work / ("all.jsonl" if all_records else "sample.jsonl")
    assert b"Abardus" in output.read_bytes()
    assert b"Later branch" not in output.read_bytes()
    evidence = json.loads(output.with_suffix(".jsonl.source.json").read_bytes())
    assert evidence["commit"] == recorded
    assert (
        next(fact for fact in evidence["verification"] if fact["fact"] == "commit")["status"]
        == "verified"
    )
    if all_records:
        assert evidence["selection"] == "all"
    else:
        assert isinstance(evidence["selection"], list)
    assert before == {
        path.relative_to(clone): path.read_bytes() for path in clone.rglob("*") if path.is_file()
    }


@pytest.mark.parametrize("failed", [False, True])
def test_scratch_checkout_is_removed_on_success_and_consumer_failure(
    recorded_clone: tuple[Path, Path, str], *, failed: bool
) -> None:
    clone, descriptor, _commit = recorded_clone
    with (
        pytest.raises(SourceError) if failed else contextlib.nullcontext(),
        recorded_checkout(clone, descriptor) as checkout,
    ):
        assert (checkout / "rg_json/rg1.json").is_file()
        if failed:
            message = "Fictional consumer failure"
            raise SourceError(message)
    assert not checkout.exists()


@pytest.mark.parametrize(
    "commit", ["fix/json-from-unified-xml", "b5b325e", "0" * 40, "missing-clone"]
)
def test_invalid_or_unavailable_recording_fails_without_falling_back_to_the_clone(
    tmp_path: Path,
    recorded_clone: tuple[Path, Path, str],
    commit: str,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clone, descriptor, recorded = recorded_clone
    if commit == "missing-clone":
        clone = tmp_path / "not-a-clone"
        commit = recorded
    descriptor.write_text(_descriptor(commit))
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    work = tmp_path / "work"
    assert (
        main(
            [
                "--rg-data",
                str(clone),
                "--recorded-source",
                str(descriptor),
                "--work-directory",
                str(work),
            ]
        )
        == 1
    )
    assert "error:" in capsys.readouterr().err
    assert not work.exists()
    assert not list(tmp_path.glob("dmw-rg-source-*"))


def test_checkout_preserves_recorded_bytes_with_a_crlf_global_default(
    tmp_path: Path,
    recorded_clone: tuple[Path, Path, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clone, descriptor, _commit = recorded_clone
    expected = (clone / "rg_json/rg1.json").read_bytes()
    configuration = tmp_path / "fictional-gitconfig"
    configuration.write_text("[core]\n    autocrlf = true\n")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(configuration))
    with recorded_checkout(clone, descriptor) as checkout:
        assert (checkout / "rg_json/rg1.json").read_bytes() == expected
