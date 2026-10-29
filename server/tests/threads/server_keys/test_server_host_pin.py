"""The server and the connector pin the same GTA (ADR-0020, ADR-0023): one provider layer,
upgraded together."""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING

from dmw.threads.server_keys import installed_gta
from dmw.threads.server_keys.hosts import gta_command
from tests.support import at, settings_with_local_configuration

if TYPE_CHECKING:
    import pytest

CONNECTOR_CONFIGURATION_SCHEMA = (
    Path(__file__).resolve().parents[4] / "connector" / "schema" / "connector-config.schema.json"
)


def test_the_server_pins_the_connectors_gta(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Without an image-installed GTA, as on this machine, whatever /opt holds.
    monkeypatch.setattr(installed_gta, "INSTALL_DIRECTORY", tmp_path / "no-gta")
    schema = json.loads(CONNECTOR_CONFIGURATION_SCHEMA.read_text(encoding="utf-8"))
    connector = at(schema, "$defs", "GtaConfiguration", "properties")
    server = settings_with_local_configuration(tmp_path, "").threads.server_keys
    assert server.gta_requirement == at(connector, "requirement", "default")
    assert server.gta_exclude_newer == at(connector, "exclude_newer", "default")
    assert gta_command(server)[-3:] == ("--from", server.gta_requirement, "gta")
