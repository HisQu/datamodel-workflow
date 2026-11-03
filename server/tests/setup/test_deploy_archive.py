"""Deploy archives work in fresh worktrees, without a pre-existing .local folder."""

from __future__ import annotations

import importlib
import json
import subprocess
import tarfile
from pathlib import Path
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    import pytest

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
