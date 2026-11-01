"""External pins have one declaring file; every other copy is read from it or asserted equal to it
(code-structure-2026-10-25 §1.6). A pin that drifts between two files is a build nobody chose."""

from __future__ import annotations

import importlib
import json
import re
import tomllib
from pathlib import Path
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from types import ModuleType

REPOSITORY: Final = Path(__file__).resolve().parents[3]
SERVER_DEFAULTS: Final = REPOSITORY / "server/src/dmw/kernel/configuration_defaults.toml"
CONNECTOR_SCHEMA: Final = REPOSITORY / "connector/schema/connector-config.schema.json"
FULL_COMMIT: Final = re.compile(r"[0-9a-f]{40}")
IMAGE_LINE: Final = re.compile(
    r"^\s*(?:FROM\s+|COPY\s+--from=|image:\s*(?:&\S+\s+)?)(?P<image>\S+)"
)


def _read(relative: str) -> str:
    return (REPOSITORY / relative).read_text(encoding="utf-8")


def _gta_in_connector_schema() -> dict[str, str]:
    properties = json.loads(CONNECTOR_SCHEMA.read_text(encoding="utf-8"))["$defs"][
        "GtaConfiguration"
    ]["properties"]
    return {
        "requirement": properties["requirement"]["default"],
        "exclude_newer": properties["exclude_newer"]["default"],
    }


def test_the_gta_pin_of_the_server_equals_the_connectors() -> None:
    defaults = tomllib.loads(SERVER_DEFAULTS.read_text(encoding="utf-8"))["threads"]["server_keys"]
    connector = _gta_in_connector_schema()

    assert defaults["gta_requirement"] == connector["requirement"]
    assert defaults["gta_exclude_newer"] == connector["exclude_newer"]
    assert FULL_COMMIT.search(connector["requirement"]) is not None


def test_the_nrese_image_tag_derives_from_the_commit_in_the_justfile_alone() -> None:
    justfile = _read("justfile")
    commits = re.findall(r'^nrese_commit := "([0-9a-f]{40})"$', justfile, re.MULTILINE)
    exchange = _read("compose.exchange.yml")

    assert len(commits) == 1
    assert re.search(r"^nrese_image := .*nrese_commit", justfile, re.MULTILINE)
    assert "image: ${DMW_NRESE_IMAGE:-" in exchange
    # No second copy of the commit or of a built tag in the files that run the image.
    for name in ("justfile", "compose.exchange.yml", "compose.yaml", "compose.researchspace.yml"):
        text = _read(name)
        assert commits[0][:7] not in text.replace(f'nrese_commit := "{commits[0]}"', ""), name
        assert "dmw-nrese:q79" not in text.replace('"dmw-nrese:q79-"', ""), name


def test_the_embedding_version_of_the_justfile_is_the_one_tools_are_built_with() -> None:
    wheels = tomllib.loads(_read("scripts/tool_wheels.toml"))["packages"]
    embedding = next(package for package in wheels if package["name"] == "embedding")
    declared = re.search(
        r'^embedding_package_version := "([^"]+)"$', _read("justfile"), re.MULTILINE
    )

    assert declared is not None
    assert declared[1] == embedding["version"]


def test_the_connector_reserves_every_first_party_wheel_name_from_the_index() -> None:
    """A name tools pin that is missing here could resolve from a package index (SOT-05)."""
    wheels = tomllib.loads(_read("scripts/tool_wheels.toml"))["packages"]
    source = _read("connector/src/tools/python/localWheelSources.ts")
    reserved = re.search(r"^const firstPartyNames = \[([^\]]*)\];$", source, re.MULTILINE)

    assert reserved is not None
    assert sorted(re.findall(r'"([^"]+)"', reserved[1])) == sorted(p["name"] for p in wheels)


# ---------------------------------------------------------------- versions.toml


def _pinned_versions() -> ModuleType:
    """scripts/pinned_versions.py, the one reader of versions.toml, as the scripts import it."""
    return importlib.import_module("pinned_versions")


PINNED: Final = _pinned_versions()
VERSIONS: Final = PINNED.load(REPOSITORY)


def _image_problems(path: Path) -> list[str]:
    """Each image line names its versions.toml entry in the comment above and runs its digest."""
    problems: list[str] = []
    lines = path.read_text(encoding="utf-8").splitlines()
    for number, line in enumerate(lines):
        match = IMAGE_LINE.match(line)
        if match is None or match["image"].startswith(("*", "${")):
            continue  # no image, a YAML alias, or an image built locally
        if line.lstrip().startswith("COPY") and re.fullmatch(r"[\w.-]+", match["image"]):
            continue  # a build stage of the same Dockerfile
        where = f"{path.relative_to(REPOSITORY).as_posix()}:{number + 1}"
        pointer = re.fullmatch(r'\s*# pinned in versions\.toml: image "([^"]+)"', lines[number - 1])
        image = VERSIONS.images.get(pointer[1]) if pointer else None
        if image is None:
            problems.append(f"{where}: {match['image']} names no image of versions.toml above it")
        elif match["image"] != image.reference:
            problems.append(f"{where}: {match['image']}, versions.toml pins {image.reference}")
    return problems


def test_every_image_dmw_runs_is_the_one_versions_toml_pins() -> None:
    files = PINNED.copies(PINNED.IMAGE_FILES, REPOSITORY)

    assert [problem for path in files for problem in _image_problems(path)] == []
    assert {path.name for path in files} >= {"compose.yaml", "Dockerfile"}


def test_ci_uses_the_pinned_tools_and_actions() -> None:
    problems: list[str] = []
    for path in sorted((REPOSITORY / ".github" / "workflows").glob("*.y*ml")):
        text = path.read_text(encoding="utf-8")
        for action, ref in re.findall(r"uses:\s*([\w.-]+/[\w.-]+)\S*@(\S+)", text):
            if VERSIONS.actions.get(action) != ref:
                problems.append(
                    f"{path.name}: {action}@{ref}, versions.toml: {VERSIONS.actions.get(action)}"
                )
        expected = {
            "node-version": VERSIONS.tools["node"],
            "version": VERSIONS.tools["uv"],
            "just-version": VERSIONS.tools["just"],
        }
        for key, value in re.findall(
            r"^\s*(node-version|version|just-version):\s*\"?([^\"\s]+)", text, re.MULTILINE
        ):
            if value != expected[key]:
                problems.append(f"{path.name}: {key} {value}, versions.toml: {expected[key]}")
        problems += [f"{path.name}: python-version" for _ in re.findall("python-version", text)]

    assert problems == []


def test_the_connector_downloads_the_pinned_uv_for_each_released_system() -> None:
    uv = VERSIONS.tools["uv"]
    entries = tomllib.loads(_read("versions.toml"))["connector_tool"]

    # The release job owns which systems are packaged; translate its artifact names to Node's.
    platforms = re.findall(
        r"^\s+platform: (\S+)\s*$", _read(".github/workflows/connector-release.yml"), re.MULTILINE
    )
    assert platforms, "The connector release job must declare its packaged platforms."
    node_os = {"windows": "win32"}
    node_cpu = {"x86_64": "x64", "aarch64": "arm64"}
    packaged = {
        (node_os.get(os, os), node_cpu[cpu])
        for os, cpu in (platform.split("-", 1) for platform in platforms)
    }
    assert {(e["os"], e["cpu"]) for e in entries if e["name"] == "uv"} >= packaged
    for entry in entries:
        assert entry["url"].startswith(
            f"https://github.com/astral-sh/uv/releases/download/{uv}/uv-"
        )
        assert entry["checksum_source"] == f"{entry['url']}.sha256"
        assert re.fullmatch(r"[0-9a-f]{64}", entry["sha256"])


def test_node_engines_compilers_and_the_web_build_image_follow_the_pins() -> None:
    floor = f">={VERSIONS.node_major}.0.0"
    npm_tools = tomllib.loads(_read("versions.toml"))["npm_tool"]
    for package in ("frontend", "connector"):
        manifest = json.loads(_read(f"{package}/package.json"))
        lock = json.loads(_read(f"{package}/package-lock.json"))

        assert manifest["engines"]["node"] == floor, package
        assert lock["packages"][""]["engines"]["node"] == floor, package
        for tool in npm_tools:
            if package in tool["packages"]:
                assert manifest["devDependencies"][tool["name"]] == tool["version"], package
    assert VERSIONS.images["web-build"].tag.startswith(f"{VERSIONS.tools['node']}-")


def test_python_pins_follow_versions_toml() -> None:
    python = VERSIONS.python
    major, minor = (int(part) for part in python.split("."))
    for path in sorted(
        [REPOSITORY / "server/pyproject.toml", *REPOSITORY.glob("tools/*/pyproject.toml")]
    ):
        project = tomllib.loads(path.read_text(encoding="utf-8"))
        name = path.parent.name
        requires = project.get("project", {}).get("requires-python")

        assert requires in {None, f">={python},<{major}.{minor + 1}"}, name
        assert project["tool"]["ruff"]["target-version"] == f"py{major}{minor}", name
        assert project["tool"]["mypy"]["python_version"] == python, name
    justfile = _read("justfile")

    assert _read("server/.python-version").strip() == python
    assert re.findall(r'^python_version := "([^"]+)"$', justfile, re.MULTILINE) == [python]
    assert f"--python {python}" not in justfile
    assert VERSIONS.images["server"].tag.startswith(f"{python}-")
    assert f"UV_PYTHON=/usr/local/bin/python{python}\n" in _read("server/Dockerfile")
    assert VERSIONS.images["uv"].tag == VERSIONS.tools["uv"]


def test_install_instructions_name_the_pinned_versions() -> None:
    mongo = VERSIONS.images["mongo"]
    series = {".".join(mongo.tag.split(".")[:parts]) for parts in (1, 2, 3)}
    rules = (
        (r"\bmongo:(\d+\.\d[\w.@:-]*)", {f"{mongo.tag}@{mongo.digest}"}),
        (r"\bMongoDB(?: Community Server)? (\d[\d.]*\d|\d)\b", series),
        (r"MongoDB\.Server --exact --version (\S+)", {mongo.tag}),
        (r"\bNode(?:\.js)? (\d+)\b|nvm install (\d+)", {str(VERSIONS.node_major)}),
        (r"\bPython (3\.\d+)\b|--python (3\.\d+)\b", {VERSIONS.python}),
    )
    named = [
        (path.relative_to(REPOSITORY).as_posix(), found, allowed)
        for path in PINNED.copies(PINNED.DOCUMENT_FILES, REPOSITORY)
        for pattern, allowed in rules
        for match in re.finditer(pattern, path.read_text(encoding="utf-8"))
        for found in match.groups()
        if found
    ]

    assert [f"{name}: {found}" for name, found, allowed in named if found not in allowed] == []
    assert len(named) >= 10  # the instructions it governs are still where it looks


def test_each_fleet_download_is_the_pinned_tool_version() -> None:
    for tool in tomllib.loads(_read("versions.toml"))["tool"]:
        assert tool["version"] in tool["url"], tool["name"]
        assert tool["version"] in tool["checksum_source"], tool["name"]
