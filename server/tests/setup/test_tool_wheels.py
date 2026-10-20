"""`just tool-wheels` builds the first-party packages tools pin from their Git commits
(security review H-2). The manifest pins each package to a full commit and the version tools
pin, and a built wheel of another version is refused. The script is standard library only;
it is loaded from the repository's `scripts/` folder."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

if TYPE_CHECKING:
    from types import ModuleType

SCRIPTS: Final = Path(__file__).resolve().parents[3] / "scripts"


def _load(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(name, module)
    spec.loader.exec_module(module)
    return module


def _tool_wheels() -> ModuleType:
    _load("local_setup")
    return _load("tool_wheels")


def test_the_shipped_manifest_pins_the_embedding_package_tools_use() -> None:
    module = _tool_wheels()
    packages = module.read_manifest(module.MANIFEST_FILE.read_text(encoding="utf-8"))

    embedding = next(package for package in packages if package.name == "embedding")
    assert embedding.version == "0.5.0"
    assert embedding.commit == "7144980daa9232c85c7efe5f08cb27fd3ee4aed4"
    assert embedding.git.startswith("ssh://git@github.com/HisQu/")


COMMIT: Final = "a" * 40
SOURCE: Final = "ssh://git@example.invalid/x.git"


@pytest.mark.parametrize(
    ("version", "git", "commit"),
    [("1.0", SOURCE, "main"), (">=1", SOURCE, COMMIT), ("1.0", "file:///tmp/x", COMMIT)],
)
def test_an_unpinned_package_is_refused(version: str, git: str, commit: str) -> None:
    module = _tool_wheels()
    entry = f'name = "x"\nversion = "{version}"\ngit = "{git}"\ncommit = "{commit}"'

    with pytest.raises(ValueError, match=r"version|commit"):
        module.read_manifest(f"[[packages]]\n{entry}\n")


def test_the_version_comes_from_the_wheel_name() -> None:
    module = _tool_wheels()
    package = module.GitPackage(
        name="dmw-fictional.pkg",
        version="0.5.0",
        git="ssh://git@example.invalid/p.git",
        commit=COMMIT,
    )

    wheel = Path("dmw_fictional_pkg-0.5.0-py3-none-any.whl")

    assert module.wheel_version(package, wheel) == "0.5.0"
    with pytest.raises(ValueError, match="not a wheel of"):
        module.wheel_version(package, Path("other-0.5.0-py3-none-any.whl"))
