"""`seed.json` and corpus documents named at load time: a seed may keep item files under
separate terms in a folder of their own and still load them as one layer, and may load a
corpus whose text is prepared outside it. Pure; fictional seed files."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Final

import pytest

from dmw.kernel.json_forms import compact_json_text
from dmw.seeding import SeedingFailedError, read_process_seed
from dmw.seeding.process_seed import read_seed_manifest
from dmw.seeding.saved_runs import SavedRun

PROCESSES_SEED: Final = Path(__file__).resolve().parents[2] / "seed" / "processes"
PROMPT: Final = "items/prompts/annotate-entities.md"
ARTIFACT: Final = "items/artifacts/register-abbreviations.json"


@pytest.mark.parametrize("version", [None, "dmw-seed/1", "dmw-seed/2"])
def test_supported_manifests_upgrade_without_changing_item_bytes(
    tmp_path: Path, version: str | None
) -> None:
    """Spec: seed-format brief: legacy and /1 seeds load through the /2 upgrade chain."""
    seed = _seed(tmp_path, {PROMPT: PROMPT})
    document: dict[str, object] = {"items": ["items"]}
    if version is not None:
        document["format"] = version
    (seed / "seed.json").write_text(compact_json_text(document))
    before = (seed / PROMPT).read_bytes()
    manifest = read_seed_manifest(seed)
    assert manifest.format == "dmw-seed/2"
    assert read_process_seed(seed).items[0].path.read_bytes() == before


def test_unknown_manifest_version_is_refused_before_loading_items(tmp_path: Path) -> None:
    """Spec: seed-format brief: unsupported formats fail clearly, never guess a schema."""
    seed = _seed(tmp_path, {PROMPT: PROMPT})
    (seed / "seed.json").write_text('{"format": "dmw-seed/99"}')
    with pytest.raises(SeedingFailedError, match=r"Unsupported seed format.*dmw-seed/99"):
        read_process_seed(seed)


def _seed(root: Path, files: dict[str, str]) -> Path:
    seed = root / "seed"
    for target, source in files.items():
        (seed / target).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(PROCESSES_SEED / source, seed / target)
    return seed


def test_the_folders_seed_json_names_load_as_one_layer(tmp_path: Path) -> None:
    seed = _seed(
        tmp_path,
        {
            "items/prompts/annotate-entities.md": PROMPT,
            "separate/items/artifacts/abbreviations.json": ARTIFACT,
        },
    )
    (seed / "seed.json").write_text(compact_json_text({"items": ["items", "separate/items"]}))

    loaded = read_process_seed(seed)

    assert [layer.name for layer in loaded.layers] == ["items"]
    assert sorted(item.path.name for item in loaded.items) == [
        "abbreviations.json",
        "annotate-entities.md",
    ]


def test_an_item_id_twice_in_the_layer_is_refused(tmp_path: Path) -> None:
    seed = _seed(
        tmp_path,
        {
            "items/prompts/annotate-entities.md": PROMPT,
            "separate/items/prompts/copy.md": PROMPT,
        },
    )
    (seed / "seed.json").write_text(compact_json_text({"items": ["items", "separate/items"]}))

    with pytest.raises(SeedingFailedError, match="same item ID"):
        read_process_seed(seed)


def test_corpus_documents_named_at_load_time_replace_the_seeds_own(tmp_path: Path) -> None:
    seed = _seed(tmp_path, {"items/prompts/annotate-entities.md": PROMPT})
    (seed / "corpus").mkdir()
    shutil.copyfile(
        PROCESSES_SEED / "corpus" / "segmentation.json", seed / "corpus" / "segmentation.json"
    )
    documents = tmp_path / "prepared.jsonl"
    documents.write_text('{"key": "V1/0001", "text": "Ortwin Fabelmann", "metadata": {}}\n')

    without = read_process_seed(seed)
    loaded = read_process_seed(seed, corpus_documents=documents)

    assert without.corpus is not None
    assert without.corpus.documents_json_lines is None
    assert loaded.corpus is not None
    assert loaded.corpus.documents_json_lines == documents.read_bytes()
    with pytest.raises(SeedingFailedError, match="cannot be read"):
        read_process_seed(seed, corpus_documents=tmp_path / "missing.jsonl")


def test_saved_runs_load_in_file_name_order_and_a_bad_one_is_refused(tmp_path: Path) -> None:
    seed = _seed(tmp_path, {"items/prompts/annotate-entities.md": PROMPT})
    runs = seed / "runs"
    runs.mkdir()
    for name, title in (("02-second.json", "Second"), ("01-first.json", "First")):
        run = {
            "format": "dmw-saved-run/1",
            "provenance": {
                "recorded_at": "2026-10-20T09:00:00Z",
                "model": "fictional-agent 1.0",
                "connector_version": "0.1.0",
            },
            "corpus_keys": [],
            "change_sets": [],
            "thread": {"title": title},
        }
        (runs / name).write_text(compact_json_text(run))
    (seed / "seed.json").write_text(compact_json_text({"saved_runs": "runs"}))

    loaded = read_process_seed(seed)

    assert all(isinstance(run, SavedRun) for run in loaded.saved_runs)
    assert [run.thread["title"] for run in loaded.saved_runs if isinstance(run, SavedRun)] == [
        "First",
        "Second",
    ]
    (runs / "03-broken.json").write_text('{"format": "dmw-saved-run/1"}')
    with pytest.raises(SeedingFailedError, match="03-broken"):
        read_process_seed(seed)
    # An explicit opt-out does not even parse incompatible historical recordings.
    without_runs = read_process_seed(seed, without_saved_runs=True)
    assert without_runs.saved_runs == ()
    assert without_runs.layers == loaded.layers
    assert without_runs.corpus == loaded.corpus
