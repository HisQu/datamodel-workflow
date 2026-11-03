"""`just tool-wheels` builds the first-party packages tools pin from their Git commits
(security review H-2). The manifest pins each package to a full commit and the version tools
pin, and a built wheel of another version is refused. A package of this repository is pinned
to its reviewed wheel's digest, which a connector release carries (plan CI-4.6), and a build
of another digest is refused. The script is standard library only; it is loaded from the
repository's `scripts/` folder."""

from __future__ import annotations

import hashlib
import importlib.util
import shutil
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


def test_the_converters_tools_pin_are_this_repository_s_reviewed_wheels() -> None:
    module = _tool_wheels()
    packages = module.read_manifest(module.MANIFEST_FILE.read_text(encoding="utf-8"))
    checkout = {p.name: p for p in packages if isinstance(p, module.CheckoutPackage)}

    assert checkout["dmw-text-corpus"].path == "tools/text-corpus"
    assert checkout["dmw-annual-reports"].path == "tools/annual-reports"


def test_a_package_of_this_repository_needs_its_reviewed_digest() -> None:
    module = _tool_wheels()

    with pytest.raises(ValueError, match="sha256"):
        module.read_manifest('[[packages]]\nname = "x"\nversion = "1.0"\npath = "tools/x"\n')
    with pytest.raises(ValueError, match="sha256"):
        module.read_manifest(
            f'[[packages]]\nname = "x"\nversion = "1.0"\npath = "../x"\nsha256 = "{"a" * 64}"\n'
        )


@pytest.mark.skipif(shutil.which("uv") is None, reason="uv builds the wheels")
def test_this_checkout_builds_exactly_the_reviewed_wheels(tmp_path: Path) -> None:
    module = _tool_wheels()
    packages = module.read_manifest(module.MANIFEST_FILE.read_text(encoding="utf-8"))
    for package in packages:
        if not isinstance(package, module.CheckoutPackage):
            continue
        wheel = module.checkout_wheel(package.name, tmp_path)

        assert hashlib.sha256(wheel.read_bytes()).hexdigest() == package.sha256, package.name


@pytest.mark.skipif(
    sys.platform == "win32" or shutil.which("uv") is None,
    reason="uv and POSIX executable file bits are required",
)
def test_checkout_wheel_bytes_do_not_depend_on_host_executable_bits(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """WSL executable bits must not change the reviewed wheel or the original source."""
    module = _tool_wheels()
    packages = module.read_manifest(module.MANIFEST_FILE.read_text(encoding="utf-8"))
    package = next(p for p in packages if p.name == "dmw-text-corpus")
    source = tmp_path / "checkout" / package.path
    shutil.copytree(
        module.REPOSITORY_ROOT / package.path, source, ignore=shutil.ignore_patterns(".venv")
    )
    files = [file for file in source.rglob("*") if file.is_file()]
    for file in files:
        file.chmod(0o755)
    monkeypatch.setattr(module, "REPOSITORY_ROOT", tmp_path / "checkout")

    wheel, built = module.build(package, tmp_path / "wheels", rebuild=True)

    assert built
    assert hashlib.sha256(wheel.read_bytes()).hexdigest() == package.sha256
    assert all(file.stat().st_mode & 0o111 == 0o111 for file in files)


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
