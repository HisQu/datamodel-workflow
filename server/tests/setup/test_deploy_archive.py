"""Deploy archives work in fresh worktrees, without a pre-existing .local folder, and carry NRESE's
build of the pin where the commit's server image installs it (ADR-0049 decision 4)."""

from __future__ import annotations

import hashlib
import importlib
import json
import subprocess
import tarfile
import time
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

if TYPE_CHECKING:
    from types import ModuleType

SCRIPTS: Final = Path(__file__).resolve().parents[3] / "scripts"


def committed(repository: Path, files: dict[str, str]) -> str:
    """A disposable repository containing only fictional archive inputs."""
    repository.mkdir()
    # Keep git archive independent of the host's core.autocrlf setting.
    for name, content in {".gitattributes": "* -text\n", **files}.items():
        path = repository / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8", newline="\n")
    commands = (
        ("init", "--quiet"),
        ("add", "."),
        (
            "-c",
            "user.name=Fictional Builder",
            "-c",
            "user.email=builder@example.invalid",
            "commit",
            "--quiet",
            "-m",
            "Fictional archive input",
        ),
        ("rev-parse", "HEAD"),
    )
    for arguments in commands:
        result = subprocess.run(  # noqa: S603 - git on disposable test repositories
            ["git", *arguments],  # noqa: S607 - git is a required development tool
            cwd=repository,
            check=True,
            capture_output=True,
            text=True,
        )
    return result.stdout.strip()


# Spec: tooling-fixes brief: deploy-archive in a worktree without .local creates the
# folder and publishes its complete archive, without leaving a .partial file.
def test_deploy_archive_creates_its_missing_output_folder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.syspath_prepend(str(SCRIPTS))
    deploy = importlib.import_module("deploy_archive")
    gta = tmp_path / "gta"
    gta_commit = committed(gta, {"gta.txt": "Fictional GTA\n"})
    requirement = f"gta @ git+ssh://git@example.invalid/gta.git@{gta_commit}"
    checkout = tmp_path / "dmw"
    commit = committed(
        checkout,
        {
            "README.md": "Fictional DMW\n",
            "server/Dockerfile": "FROM fictional\n",
            "server/src/dmw/kernel/configuration_defaults.toml": (
                f'[threads.server_keys]\ngta_requirement = "{requirement}"\n'
            ),
        },
    )
    monkeypatch.setattr(deploy, "REPOSITORY_ROOT", checkout)
    monkeypatch.setattr(deploy, "mirrored", lambda _commit: gta)
    output_folder = checkout / ".local"
    assert not output_folder.exists()

    assert deploy.main([commit]) == 0

    output = output_folder / f"dmw-{commit[:12]}.tar.gz"
    assert list(output_folder.iterdir()) == [output]
    with tarfile.open(output, "r:gz") as archive:
        for name, expected in {
            "dmw/README.md": b"Fictional DMW\n",
            "dmw/server/gta/gta.txt": b"Fictional GTA\n",
            "dmw/server/gta/.dmw-requirement": f"{requirement}\n".encode(),
        }.items():
            content = archive.extractfile(name)
            assert content is not None
            assert content.read() == expected
        # F160: the deploy names its commit, which the server image carries to the help menu.
        build = archive.extractfile("dmw/server/build.json")
        assert build is not None
        assert json.loads(build.read()) == {"commit": commit}


PIN: Final = "f" * 40
RECORDED: Final = hashlib.sha256(b"fictional NRESE").hexdigest()


def _nrese_commit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, recorded: str | None = RECORDED
) -> tuple[ModuleType, str]:
    """deploy_archive over a fictional commit whose server image installs NRESE at `PIN`, its
    binary's sha256 `recorded` beside it, with the artefacts kept under tmp_path; the module and
    the commit."""
    monkeypatch.syspath_prepend(str(SCRIPTS))
    deploy = importlib.import_module("deploy_archive")
    gta = tmp_path / "gta"
    # As GTA's own tree: no .gitattributes.
    gta_commit = committed(gta, {".gitattributes": "", "gta.txt": "Fictional GTA\nline two\n"})
    requirement = f"gta @ git+ssh://git@example.invalid/gta.git@{gta_commit}"
    checkout = tmp_path / "dmw"
    versions = (
        'python = "3.13"\nimage = []\ntool = []\naction = []\n'
        f'[[built_image]]\nname = "nrese"\ncommit = "{PIN}"\n'
        + (f'sha256 = "{recorded}"\n' if recorded else "")
    )
    commit = committed(
        checkout,
        {
            "server/Dockerfile": "RUN if [ -d /context/nrese ]; then true; fi\n",
            "versions.toml": versions,
            "server/src/dmw/kernel/configuration_defaults.toml": (
                f'[threads.server_keys]\ngta_requirement = "{requirement}"\n'
            ),
        },
    )
    monkeypatch.setattr(deploy, "REPOSITORY_ROOT", checkout)
    monkeypatch.setattr(deploy, "mirrored", lambda _commit: gta)
    monkeypatch.setattr(deploy, "ARTEFACTS", tmp_path / "artefacts")
    return deploy, commit


def _built(folder: Path, pin: str, binary: bytes = b"fictional NRESE") -> None:
    """A complete fictional artefact of `pin`, as `just nrese-artefact` keeps it."""
    folder.mkdir(parents=True)
    digest = hashlib.sha256(binary).hexdigest()
    (folder / "nrese-server").write_bytes(binary)
    (folder / "nrese-server.sha256").write_text(f"{digest}  nrese-server\n")
    (folder / "LICENSE-MIT").write_text("Fictional MIT\n")
    (folder / "LICENSE-APACHE").write_text("Fictional Apache\n")
    (folder / "build.json").write_text(f'{{"commit": "{pin}", "sha256": "{digest}"}}')


def test_an_archive_carries_the_pins_nrese_build_with_a_runnable_binary(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    deploy, commit = _nrese_commit(tmp_path, monkeypatch)
    _built(tmp_path / "artefacts" / PIN, PIN)

    assert deploy.main([commit]) == 0

    with tarfile.open(tmp_path / "dmw" / ".local" / f"dmw-{commit[:12]}.tar.gz") as archive:
        binary = archive.getmember("dmw/server/nrese/nrese-server")
        assert binary.mode & 0o111 == 0o111  # executable where the image's build runs it
        names = set(archive.getnames())
    assert {
        f"dmw/server/nrese/{name}"
        for name in ("nrese-server.sha256", "LICENSE-MIT", "LICENSE-APACHE", "build.json")
    } <= names


@pytest.mark.parametrize(
    "kept",
    ["none", "another pin", "a changed binary", "an unreadable record"],
)
def test_an_archive_without_the_pins_nrese_build_is_refused_naming_the_recipe(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], kept: str
) -> None:
    """An operator reads which recipe builds what is missing, and no archive is written."""
    deploy, commit = _nrese_commit(tmp_path, monkeypatch)
    folder = tmp_path / "artefacts" / PIN
    if kept == "another pin":
        _built(folder, "0" * 40)
    if kept == "a changed binary":
        _built(folder, PIN)
        (folder / "nrese-server").write_bytes(b"something else")
    if kept == "an unreadable record":
        _built(folder, PIN)
        (folder / "build.json").write_text("{not json")

    assert deploy.main([commit]) == 1

    # The command that builds this commit's pin, not HEAD's.
    assert f"just nrese-artefact {commit[:12]}" in capsys.readouterr().err
    assert not list((tmp_path / "dmw" / ".local").glob("*.tar.gz*"))


@pytest.mark.parametrize("recorded", [None, "e" * 64])
def test_an_archive_ships_only_the_nrese_bytes_its_commit_records(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    recorded: str | None,
) -> None:
    """Spec (orchestrator, 20 Dec): versions.toml records the binary's sha256 beside the pin, and
    the archive refuses a build with other bytes, naming both; a whole, unchanged build of the
    pin is refused all the same."""
    deploy, commit = _nrese_commit(tmp_path, monkeypatch, recorded)
    _built(tmp_path / "artefacts" / PIN, PIN)

    assert deploy.main([commit]) == 1

    names = f"{RECORDED}; versions.toml at {commit[:12]} records {recorded}"
    assert (names if recorded else f"just nrese-artefact {commit[:12]}") in capsys.readouterr().err
    assert not list((tmp_path / "dmw" / ".local").glob("*.tar.gz*"))


def test_a_commit_packs_to_the_same_bytes_on_another_day(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Spec (orchestrator, 20 Dec): the deploy archive is byte-for-byte reproducible."""
    deploy, commit = _nrese_commit(tmp_path, monkeypatch)
    _built(tmp_path / "artefacts" / PIN, PIN)
    archive = tmp_path / "dmw" / ".local" / f"dmw-{commit[:12]}.tar.gz"
    assert deploy.main([commit]) == 0
    first = archive.read_bytes()
    archive.unlink()
    later = time.time() + 86_400
    monkeypatch.setattr(time, "time", lambda: later)

    assert deploy.main([commit]) == 0

    assert archive.read_bytes() == first


@pytest.mark.parametrize(
    ("config", "attributes"),
    [
        ("[core]\n\tautocrlf = true\n", None),
        ("[core]\n\teol = crlf\n\tattributesFile = {attributes}\n", "* text\n"),
        ("[core]\n\tattributesFile = {attributes}\n", "* export-ignore\n"),
        ("[tar]\n\tumask = 0077\n", None),
    ],
    ids=["autocrlf", "eol crlf for all text", "export-ignore for all", "umask 0077"],
)
def test_no_setting_of_the_packing_machines_git_changes_the_archive(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, config: str, attributes: str | None
) -> None:
    """Spec (orchestrator, 20 Dec): an archive carries the bytes of the commits it packs, whatever
    the packing machine's Git is configured to do; GTA's LF text stays LF where autocrlf is on."""
    deploy, commit = _nrese_commit(tmp_path, monkeypatch)
    _built(tmp_path / "artefacts" / PIN, PIN)
    archive = tmp_path / "dmw" / ".local" / f"dmw-{commit[:12]}.tar.gz"
    machine = tmp_path / "machine"
    machine.mkdir()
    (machine / "attributes").write_text(attributes or "", encoding="utf-8")
    (machine / "unconfigured").write_text("", encoding="utf-8")
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(machine / "unconfigured"))
    assert deploy.main([commit]) == 0
    unconfigured = archive.read_bytes()
    archive.unlink()
    configured = config.format(attributes=(machine / "attributes").as_posix())
    (machine / "configured").write_text(configured, encoding="utf-8")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(machine / "configured"))

    assert deploy.main([commit]) == 0

    assert archive.read_bytes() == unconfigured
    with tarfile.open(archive) as packed:
        gta = packed.extractfile("dmw/server/gta/gta.txt")
        assert gta is not None
        assert gta.read() == b"Fictional GTA\nline two\n"
