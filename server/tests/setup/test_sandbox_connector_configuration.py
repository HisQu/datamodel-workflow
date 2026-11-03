"""A held stack's connectors (scripts/sandbox_runner/connectors.py): their configuration lets
uv find the checkout's tool wheels, as a developer's connector does."""

from __future__ import annotations

import importlib
import tomllib
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path
    from types import ModuleType

connectors: ModuleType = importlib.import_module("sandbox_runner.connectors")


# Spec: the orchestrator, 3 Nov 2026, from review loop L-A: Modelling (new) stopped at
# `equivalent_terms.embed` on a held stack, because its tool pins `embedding[encode]==0.5.0` and
# the connector's uv found no such package ("you require embedding ∅"). The release carries only
# this repository's own tool wheels; `embedding` is a `just tool-wheels` wheel in the checkout's
# `.local/dmw/wheels` (connector-installer.md, D-14). A held stack's connector lists that folder
# as uv's find_links, and keeps its other settings.
def test_a_held_stacks_connector_finds_the_checkouts_tool_wheels(tmp_path: Path) -> None:
    wheels = tmp_path / ".local" / "dmw" / "wheels"
    wheels.mkdir(parents=True)
    (wheels / "embedding-0.5.0-py3-none-any.whl").write_bytes(b"")
    found = tomllib.loads(connectors.with_tool_wheels(connectors.CONFIGURATION, tmp_path))
    assert found["tool_runtimes"]["python"]["find_links"] == [wheels.as_posix()]
    assert found["tool_consent"]["page"]["open_browser"] == "never"


def test_without_built_wheels_the_configuration_stays_as_it_was(tmp_path: Path) -> None:
    configuration = connectors.with_tool_wheels(connectors.CONFIGURATION, tmp_path)
    assert configuration == connectors.CONFIGURATION
