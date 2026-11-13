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
    assert embedding.version == "0.5.1"
    assert embedding.commit == "803a4617e3afebee08c1a5cc4f6edb46afae8177"
    assert embedding.git.startswith("ssh://git@github.com/HisQu/")
    # The reviewed bytes a release carries (the orchestrator, 4 Nov 06:59): the wheel built
    # from that commit on 3 Nov, already in the shared checkout's find_links folder.
    assert embedding.sha256 == "4fd2edd73100548974746690c6771d2baa9234be0ccff5bd7b003c37a7552f31"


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


@pytest.mark.parametrize(
    ("installed", "builds_with"),
    [
        ("uv 0.9.17 (2b5d65e61 2025-12-09)\n", ["uv"]),
        ("uv 0.12.9 (fictional 2026-11-01)\n", ["uv", "tool", "run", "uv@0.9.17"]),
        ("uv 0.9.1\n", ["uv", "tool", "run", "uv@0.9.17"]),
    ],
)
def test_wheels_are_built_with_the_pinned_uv_whichever_uv_is_installed(
    installed: str, builds_with: list[str]
) -> None:
    # Spec: #212: the reviewed digests are uv 0.9.17's builds (versions.toml); another installed
    # uv runs that version itself, so the README's uv needs no version of its own.
    module = _tool_wheels()

    assert module.uv_command("uv", installed, "0.9.17") == builds_with


def test_the_pinned_uv_is_versions_toml_s() -> None:
    module = _tool_wheels()

    assert module.PINNED_UV == _load("pinned_versions").load().tools["uv"]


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


# Spec: the orchestrator, 4 Nov 2026 06:59 (connector 0.1.8, option A): a release carries a
# package from another Git repository, such as `embedding`, as the reviewed bytes the manifest
# pins, passed in because a release job has no access to that repository. Its builds aren't
# reproducible (two builds of one commit, two digests), so nothing else will do: a missing
# wheel, another version, other bytes or two candidates stop the release.
REVIEWED: Final = b"the reviewed wheel's bytes"
WHEEL: Final = "dmw_fictional-1.0-py3-none-any.whl"


def _pinned(module: ModuleType, sha256: str = hashlib.sha256(REVIEWED).hexdigest()) -> object:
    return module.GitPackage(
        name="dmw-fictional", version="1.0", git=SOURCE, commit=COMMIT, sha256=sha256
    )


def _folder(tmp_path: Path, files: dict[str, bytes]) -> Path:
    folder = tmp_path / "given"
    folder.mkdir()
    for name, content in files.items():
        (folder / name).write_bytes(content)
    return folder


def test_a_release_carries_a_git_package_as_its_reviewed_bytes(tmp_path: Path) -> None:
    module = _tool_wheels()
    given = _folder(tmp_path, {WHEEL: REVIEWED, "dmw_fictional-0.9-py3-none-any.whl": b"older"})

    carried = module.carry_reviewed_wheels([_pinned(module)], given, tmp_path / "out")

    assert [path.name for path in carried] == [WHEEL]
    assert (tmp_path / "out" / WHEEL).read_bytes() == REVIEWED
    assert sorted(path.name for path in (tmp_path / "out").iterdir()) == [WHEEL]


@pytest.mark.parametrize(
    ("files", "refusal"),
    [
        ({WHEEL: b"another build of the same commit"}, "sha256"),
        ({"dmw_fictional-0.9-py3-none-any.whl": REVIEWED}, "no wheel"),
        ({}, "no wheel"),
        ({WHEEL: REVIEWED, "dmw_fictional-1.0-py3-none-win_amd64.whl": REVIEWED}, "2 wheels"),
        # Packaging carries only `*.whl` (package-sea.mjs): a `.WHL` it would drop without a word.
        ({WHEEL.removesuffix(".whl") + ".WHL": REVIEWED}, "no wheel"),
    ],
    ids=["other bytes", "other version", "missing", "two candidates", "upper-case suffix"],
)
def test_a_release_refuses_anything_but_the_reviewed_bytes(
    tmp_path: Path, files: dict[str, bytes], refusal: str
) -> None:
    module = _tool_wheels()
    given = _folder(tmp_path, files)

    with pytest.raises(RuntimeError, match=refusal):
        module.carry_reviewed_wheels([_pinned(module)], given, tmp_path / "out")
    assert not (tmp_path / "out").exists() or not any((tmp_path / "out").iterdir())


def test_a_release_refuses_a_git_package_with_no_reviewed_digest(tmp_path: Path) -> None:
    module = _tool_wheels()
    given = _folder(tmp_path, {WHEEL: REVIEWED})

    with pytest.raises(RuntimeError, match="no reviewed sha256"):
        module.carry_reviewed_wheels([_pinned(module, sha256="")], given, tmp_path / "out")


def test_a_git_package_s_digest_is_a_full_sha256() -> None:
    module = _tool_wheels()
    entry = f'name = "x"\nversion = "1.0"\ngit = "{SOURCE}"\ncommit = "{COMMIT}"'

    assert module.read_manifest(f"[[packages]]\n{entry}\n")[0].sha256 == ""
    with pytest.raises(ValueError, match="sha256"):
        module.read_manifest(f'[[packages]]\n{entry}\nsha256 = "abc"\n')
