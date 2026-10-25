"""External pins have one declaring file; every other copy is read from it or asserted equal to it
(code-structure-2026-10-25 §1.6). A pin that drifts between two files is a build nobody chose."""

from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path
from typing import Final

REPOSITORY: Final = Path(__file__).resolve().parents[3]
SERVER_DEFAULTS: Final = REPOSITORY / "server/src/dmw/kernel/configuration_defaults.toml"
CONNECTOR_SCHEMA: Final = REPOSITORY / "connector/schema/connector-config.schema.json"
FULL_COMMIT: Final = re.compile(r"[0-9a-f]{40}")
IMAGE_DIGEST: Final = re.compile(r"adfreiburg/qlever@(sha256:[0-9a-f]{64})")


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


def test_the_qlever_digest_is_the_same_in_every_compose_file() -> None:
    digests = [
        digest
        for name in ("compose.exchange.yml", "compose.researchspace.yml")
        for digest in IMAGE_DIGEST.findall(_read(name))
    ]

    assert len(digests) == 3
    assert len(set(digests)) == 1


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
