"""The accepted RG D7 fixture mapping contract, independent of fixture data."""

from __future__ import annotations

import importlib
import shutil
import tomllib
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING

import pytest

from dmw.data.knowledge.graphs.mapping import load_provenance_mapping

if TYPE_CHECKING:
    from _pytest.monkeypatch import MonkeyPatch

inputs = importlib.import_module("sandbox_runner.mapping_input")
jobs = importlib.import_module("sandbox_runner.job_body")
seeds = importlib.import_module("sandbox_runner.seeds")
stacks = importlib.import_module("sandbox_runner.stack")
ROOT = Path(__file__).resolve().parents[3]


def fixture_input(folder: Path) -> None:
    (folder / "server/tests/e2e").mkdir(parents=True)
    (folder / "server/seed/rg").mkdir(parents=True)
    shutil.copyfile(
        ROOT / "server/seed/rg/provenance-mapping.toml",
        folder / "server/seed/rg/provenance-mapping.toml",
    )
    (folder / "server/tests/e2e/world.sandbox.toml").write_text(
        'provenance_mapping_file = "server/seed/rg/provenance-mapping.toml"\n',
        encoding="utf-8",
    )


# Spec: accepted descriptor contract refuses config injection and escaped inputs before seeding.
@pytest.mark.parametrize(
    "declaration",
    [
        'other = "x"',
        "provenance_mapping_file = 3",
        'provenance_mapping_file = "../outside.toml"',
        'provenance_mapping_file = "/tmp/mapping.toml"',
        'provenance_mapping_file = "server/src/mapping.toml"',
        'provenance_mapping_file = "https://example.org/mapping.toml"',
        'provenance_mapping_file = "server/seed/missing.toml"',
        'provenance_mapping_file = "x"\nprovenance_mapping_file = "y"',
    ],
)
def test_invalid_declaration_refused(tmp_path: Path, declaration: str) -> None:
    fixture_input(tmp_path)
    (tmp_path / "server/tests/e2e/world.sandbox.toml").write_text(declaration, encoding="utf-8")
    with pytest.raises(inputs.SandboxError):
        inputs.read_mapping(tmp_path, "tests.e2e.world")


# Spec: same verified bytes/configuration before cache lookup, seed build and cached restore.
@pytest.mark.parametrize("cached", [False, True])
def test_stage_server_and_cached_restore_share_mapping(
    tmp_path: Path, monkeypatch: MonkeyPatch, *, cached: bool
) -> None:
    fixture_input(tmp_path)
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    monkeypatch.setattr(stacks, "tool", lambda _: "docker")
    stack = stacks.Stack(tmp_path, scratch, scratch, "mapping-test", {})
    (tmp_path / "scripts/templates").mkdir(parents=True)
    shutil.copyfile(
        ROOT / "scripts/templates/server.toml", tmp_path / "scripts/templates/server.toml"
    )
    monkeypatch.setattr(stack, "default_cookie_name", lambda: "fictional-session")
    expected = (tmp_path / "server/seed/rg/provenance-mapping.toml").read_bytes()

    def observe(*_: object, **__: object) -> None:
        config = tomllib.loads(stack.configuration.read_text(encoding="utf-8"))
        retained = Path(config["data"]["knowledge"]["provenance_mapping_file"])
        assert retained.read_bytes() == expected
        assert (
            load_provenance_mapping(str(retained)).terms.assertion_class
            == load_provenance_mapping(
                str(tmp_path / "server/seed/rg/provenance-mapping.toml")
            ).terms.assertion_class
        )

    monkeypatch.setattr(
        seeds, "run_seed_command", lambda argv, *_: load_provenance_mapping(argv[-1])
    )
    monkeypatch.setattr(seeds, "snapshot_key", lambda *_, **__: "mapping-key")
    monkeypatch.setattr(seeds, "stored", lambda *_: object() if cached else None)
    monkeypatch.setattr(seeds, "build", observe)
    monkeypatch.setattr(seeds, "restore", observe)
    monkeypatch.setattr(jobs, "git_objects", lambda: tmp_path)
    result = jobs.seed_stack(stack, seeds.recipe("staged:tests.e2e.world"), "app", scratch)
    observe()
    assert result["restored"] is cached
    assert result["provenance_mapping"]["file"] == "server/seed/rg/provenance-mapping.toml"
    # The hold step constructs a new Stack over the same scratch/configuration.
    stack = stacks.Stack(tmp_path, scratch, scratch, "mapping-test", {})
    monkeypatch.setattr(stack, "default_cookie_name", lambda: "fictional-session")
    stack.configuration.write_text(stack.server_configuration(), encoding="utf-8")
    assert (
        "provenance_mapping_file"
        not in tomllib.loads(stack.configuration.read_text(encoding="utf-8"))["data"]["knowledge"]
    )
    retained = jobs.configure_provenance(stack, seeds.recipe("staged:tests.e2e.world"))
    observe()
    assert retained.digest == result["provenance_mapping"]["sha256"]


# Spec: absence is explicit and changed bytes cannot retain a mapping identity.
def test_mapping_identity_tracks_bytes_and_absence(
    tmp_path: Path, monkeypatch: MonkeyPatch
) -> None:
    assert inputs.read_mapping(tmp_path, "tests.e2e.world") is None
    fixture_input(tmp_path)
    first = inputs.read_mapping(tmp_path, "tests.e2e.world")
    mapping = tmp_path / "server/seed/rg/provenance-mapping.toml"
    mapping.write_bytes(mapping.read_bytes() + b"\n# changed input\n")
    second = inputs.read_mapping(tmp_path, "tests.e2e.world")
    assert first is not None
    assert second is not None
    assert first.identity != second.identity
    # Gate snapshots deliberately omit .git. Object ids are independent inputs at
    # precisely that boundary; descriptor bytes, pinned versions and hashing stay real.
    monkeypatch.setattr(
        seeds,
        "subprocess",
        SimpleNamespace(
            run=lambda *_, **__: SimpleNamespace(
                returncode=0,
                stdout="1" * 40 + "\n" + "2" * 40 + "\n",
                stderr="",
            )
        ),
    )
    recipe = seeds.recipe("staged:tests.e2e.world")
    assert seeds.snapshot_key(recipe, ROOT, "HEAD", ROOT, first) != seeds.snapshot_key(
        recipe, ROOT, "HEAD", ROOT, second
    )
    assert seeds.snapshot_key(recipe, ROOT, "HEAD", ROOT, first) != seeds.snapshot_key(
        recipe, ROOT, "HEAD", ROOT
    )


# Spec: declared input must not escape through a linked mapping or descriptor ancestor.
def test_mapping_links_refused(tmp_path: Path) -> None:
    fixture_input(tmp_path)
    mapping = tmp_path / "server/seed/rg/provenance-mapping.toml"
    target = tmp_path / "outside.toml"
    mapping.rename(target)
    mapping.symlink_to(target)
    with pytest.raises(inputs.SandboxError, match="links"):
        inputs.read_mapping(tmp_path, "tests.e2e.world")
    tests = tmp_path / "server/tests/e2e"
    tests.rename(tmp_path / "linked-fixtures")
    tests.symlink_to(tmp_path / "linked-fixtures", target_is_directory=True)
    with pytest.raises(inputs.SandboxError, match="links"):
        inputs.read_mapping(tmp_path, "tests.e2e.world")


# Spec: `rg-demo` binds RG's shipped provenance-mapping.toml and runs seed-rg + seed-rg-demo.
def test_rg_demo_recipe_binds_rg_provenance_mapping(
    tmp_path: Path, monkeypatch: MonkeyPatch
) -> None:
    fixture_input(tmp_path)
    (tmp_path / "scripts/templates").mkdir(parents=True)
    shutil.copyfile(
        ROOT / "scripts/templates/server.toml", tmp_path / "scripts/templates/server.toml"
    )
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    monkeypatch.setattr(stacks, "tool", lambda _: "docker")
    stack = stacks.Stack(tmp_path, scratch, scratch, "rg-demo-test", {})
    monkeypatch.setattr(stack, "default_cookie_name", lambda: "fictional-session")
    monkeypatch.setattr(
        seeds, "run_seed_command", lambda argv, *_: load_provenance_mapping(argv[-1])
    )
    recipe = seeds.recipe("rg-demo")
    assert isinstance(recipe, seeds.ApiSeed)
    assert recipe.projects[0].recipe == "seed-rg"
    assert recipe.projects[0].follow_up_recipes == ("seed-rg-demo",)
    mapping = jobs.configure_provenance(stack, recipe)
    assert mapping is not None
    assert mapping.declaration == "server/seed/rg/provenance-mapping.toml"
    config = tomllib.loads(stack.configuration.read_text(encoding="utf-8"))
    retained = Path(config["data"]["knowledge"]["provenance_mapping_file"])
    expected_bytes = (tmp_path / "server/seed/rg/provenance-mapping.toml").read_bytes()
    assert retained.read_bytes() == expected_bytes
