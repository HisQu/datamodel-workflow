"""Configuration: defaults file < local file < environment; bad values stop startup."""

from __future__ import annotations

import tomllib
from importlib import resources
from typing import TYPE_CHECKING
from unittest.mock import ANY

import pytest

from dmw.kernel.config import (
    DEFAULTS_FILE_NAME,
    LOCAL_CONFIGURATION_FILE_ENVIRONMENT_VARIABLE,
    load_settings,
)
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from tests.support import settings_with_local_configuration

if TYPE_CHECKING:
    from pathlib import Path


def _default_server_section() -> dict[str, object]:
    defaults = tomllib.loads(
        resources.files("dmw.kernel").joinpath(DEFAULTS_FILE_NAME).read_text(encoding="utf-8")
    )
    server_section: dict[str, object] = defaults["server"]
    return server_section


def test_defaults_file_alone_gives_complete_settings() -> None:
    settings = load_settings(local_configuration_file=None)

    assert settings.server.port == _default_server_section()["port"]
    assert settings.server.host == _default_server_section()["host"]


@pytest.mark.parametrize("prefix", ["__Host-", "__Secure-"])
def test_prefixed_session_cookies_require_secure(tmp_path: Path, prefix: str) -> None:
    configuration = f'[accounts.session_cookie]\nname = "{prefix}dmw_hosted"\n'
    settings = settings_with_local_configuration(tmp_path, configuration)
    assert settings.accounts.session_cookie.name == f"{prefix}dmw_hosted"
    assert settings.accounts.session_cookie.secure is True
    with pytest.raises(DmwError) as raised:
        settings_with_local_configuration(tmp_path, configuration + "secure = false\n")
    assert raised.value.code is ErrorCode.CONFIGURATION_INVALID


def test_the_developer_researchspace_runtime_is_refused_off_loopback(tmp_path: Path) -> None:
    """ADR-0030: the server drives Docker for ResearchSpace only on a developer PC."""
    off_loopback = '[server]\nhost = "0.0.0.0"\n'
    researchspace = _RESEARCHSPACE_STORE + 'tool_command = ["python", "-m"]\n'
    developer = settings_with_local_configuration(tmp_path, researchspace)
    assert developer.data.researchspace.configured
    with pytest.raises(DmwError) as refused:
        settings_with_local_configuration(tmp_path, off_loopback + researchspace)
    assert refused.value.code is ErrorCode.CONFIGURATION_INVALID
    without = settings_with_local_configuration(tmp_path, off_loopback)
    assert not without.data.researchspace.configured


_RESEARCHSPACE_STORE = (
    '[[data.exports.targets]]\nid = "rs"\ntitle = "RS store"\nkind = "graph_store"\n'
    'endpoint = "http://127.0.0.1:10216"\nbearer_token = ""\n'
    '[data.researchspace]\nexport_target = "rs"\n'
)


def test_researchspace_is_off_until_the_installation_names_its_configuration_tool(
    tmp_path: Path,
) -> None:
    """The platform ships no configuration tool (knowledge-data.md K-13): a bare install
    has no ResearchSpace, and one with only a store says which setting is missing."""
    shipped = settings_with_local_configuration(tmp_path, "").data.researchspace
    assert shipped.tool_command == ()
    assert shipped.missing_setting == "data.researchspace.export_target"
    store_only = settings_with_local_configuration(tmp_path, _RESEARCHSPACE_STORE)
    assert not store_only.data.researchspace.configured
    assert store_only.data.researchspace.missing_setting == "data.researchspace.tool_command"


def test_local_file_overrides_defaults_setting_by_setting(tmp_path: Path) -> None:
    settings = settings_with_local_configuration(tmp_path, "[server]\nport = 8101\n")

    assert settings.server.port == 8101
    assert settings.server.host == _default_server_section()["host"], "untouched keys keep defaults"


def test_environment_overrides_local_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DMW_SERVER__PORT", "8102")
    monkeypatch.setenv(LOCAL_CONFIGURATION_FILE_ENVIRONMENT_VARIABLE, str(tmp_path / "local.toml"))

    settings = settings_with_local_configuration(
        tmp_path, '[server]\nport = 8101\nhost = "192.0.2.10"\n'
    )

    assert settings.server.port == 8102
    assert settings.server.host == "192.0.2.10"


def test_invalid_environment_value_names_the_setting_but_not_the_value(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DMW_SERVER__PORT", "not-a-port-7731")

    with pytest.raises(DmwError) as raised:
        load_settings(local_configuration_file=None)

    error = raised.value
    assert error.code is ErrorCode.CONFIGURATION_INVALID
    assert "server.port" in error.message
    assert error.details["problems"] == [
        {"setting": "server.port", "environment_variable": "DMW_SERVER__PORT", "problem": ANY}
    ]
    assert "not-a-port-7731" not in str(error)
    assert "not-a-port-7731" not in str(error.details)


def test_secret_setting_value_is_never_echoed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DMW_MONGO__CONNECTION_URL", "http://fictional-user:hunter2@db.invalid")

    with pytest.raises(DmwError) as raised:
        load_settings(local_configuration_file=None)

    assert "mongo.connection_url" in raised.value.message
    assert "hunter2" not in str(raised.value)
    assert "hunter2" not in str(raised.value.details)


@pytest.mark.parametrize(
    ("local_configuration", "named_setting"),
    [
        pytest.param("[server]\nprot = 8000\n", "server.prot", id="misspelled setting"),
        pytest.param("[sever]\nport = 8000\n", "sever", id="misspelled section"),
        pytest.param("[server]\nport = 0\n", "server.port", id="port out of range"),
        pytest.param('[logging]\nlevel = "verbose"\n', "logging.level", id="unknown log level"),
        pytest.param('[mongo]\ndatabase_name = "a/b"\n', "mongo.database_name", id="bad db name"),
        pytest.param(
            "[threads]\nanything = 1\n", "threads.anything", id="setting in empty section"
        ),
    ],
)
def test_invalid_local_file_names_the_setting(
    tmp_path: Path, local_configuration: str, named_setting: str
) -> None:
    with pytest.raises(DmwError) as raised:
        settings_with_local_configuration(tmp_path, local_configuration)

    assert raised.value.code is ErrorCode.CONFIGURATION_INVALID
    assert named_setting in raised.value.message


def test_missing_local_file_stops_startup(tmp_path: Path) -> None:
    with pytest.raises(DmwError) as raised:
        load_settings(local_configuration_file=tmp_path / "does-not-exist.toml")

    assert raised.value.code is ErrorCode.CONFIGURATION_INVALID
    assert raised.value.cause is not None


def test_local_file_that_is_not_toml_stops_startup(tmp_path: Path) -> None:
    with pytest.raises(DmwError) as raised:
        settings_with_local_configuration(tmp_path, "[server\nport = ")

    assert raised.value.code is ErrorCode.CONFIGURATION_INVALID
    assert raised.value.cause is not None
