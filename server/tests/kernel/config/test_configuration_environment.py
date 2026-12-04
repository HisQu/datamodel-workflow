"""Configuration: a `DMW_` variable that names no setting stops startup; known ones do not."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.kernel.config import (
    CONNECTOR_ENVIRONMENT_VARIABLE_PREFIX,
    LOCAL_CONFIGURATION_FILE_ENVIRONMENT_VARIABLE,
    TEST_MONGO_URL_ENVIRONMENT_VARIABLE,
    known_environment_variable_names,
    load_settings,
)
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from tests.support import settings_with_local_configuration

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize(
    "variable",
    [
        pytest.param("DMW_SEVER__PORT", id="misspelt section"),
        pytest.param("DMW_SERVER__PROT", id="misspelt setting"),
        pytest.param("DMW_ACCOUNTS__SESSION_COOKIE__SECURED", id="misspelt nested setting"),
        pytest.param("DMW_DEBUG", id="no such setting"),
        pytest.param("dmw_server__prot", id="lowercase"),
    ],
)
def test_unknown_dmw_variable_stops_startup_naming_it_but_not_its_value(
    monkeypatch: pytest.MonkeyPatch, variable: str
) -> None:
    monkeypatch.setenv(variable, "fictional-value-4417")

    with pytest.raises(DmwError) as raised:
        load_settings(local_configuration_file=None)

    error = raised.value
    assert error.code is ErrorCode.CONFIGURATION_INVALID
    assert variable.upper() in error.message.upper()
    assert "fictional-value-4417" not in str(error)
    assert "fictional-value-4417" not in str(error.details)


def test_the_connectors_variables_are_its_own_and_a_misspelt_server_key_still_stops_startup(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The DMW_ namespace has two owners: a shell that runs the connector and the server
    # passes the connector's variables to the server too, which ignores them.
    monkeypatch.setenv("DMW_CONNECTOR_DATA_DIRECTORY", "C:/fictional/connector-data")
    load_settings(local_configuration_file=None)

    monkeypatch.setenv("DMW_SERVER__PROT", "8103")
    with pytest.raises(DmwError) as raised:
        load_settings(local_configuration_file=None)
    assert "DMW_SERVER__PROT" in raised.value.message
    assert "DMW_CONNECTOR_DATA_DIRECTORY" not in raised.value.message
    # Nothing the server reads lies in the connector's part of the namespace.
    assert not {
        name
        for name in known_environment_variable_names()
        if name.startswith(CONNECTOR_ENVIRONMENT_VARIABLE_PREFIX)
    }


# Spec: BV-3(b): every DMW_TEST_ input belongs to tests, never to server settings.
@pytest.mark.parametrize("variable", ["DMW_TEST_QLEVER_URL", "dmw_test_future_input"])
def test_test_inputs_are_ignored_by_settings(
    monkeypatch: pytest.MonkeyPatch, variable: str
) -> None:
    expected = load_settings(local_configuration_file=None)
    monkeypatch.setenv(variable, "fictional-test-input")
    assert load_settings(local_configuration_file=None) == expected


def test_known_variables_are_accepted(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    local_file = tmp_path / "local.toml"
    monkeypatch.setenv(LOCAL_CONFIGURATION_FILE_ENVIRONMENT_VARIABLE, str(local_file))
    monkeypatch.setenv(TEST_MONGO_URL_ENVIRONMENT_VARIABLE, "mongodb://127.0.0.1:27018")
    monkeypatch.setenv("DMW_ACCOUNTS__SESSION_COOKIE__SECURE", "false")
    monkeypatch.setenv("DMW_SERVER", '{"host": "127.0.0.1", "port": 8103}')
    monkeypatch.setenv("OTHER_TOOL_SETTING", "not DMW's business")

    settings = settings_with_local_configuration(tmp_path, "")

    assert settings.accounts.session_cookie.secure is False
    assert settings.server.port == 8103


@pytest.mark.parametrize(
    ("local_configuration", "named_setting"),
    [
        pytest.param(
            '[accounts]\nfirst_administrator_setup_token = "too-short"\n',
            "accounts.first_administrator_setup_token",
            id="short setup token",
        ),
        pytest.param(
            "[accounts]\npassword_minimum_length = 40\npassword_maximum_length = 30\n",
            "accounts",
            id="password bounds out of order",
        ),
        pytest.param(
            "[accounts.password_hashing]\nmemory_cost_kibibytes = 1024\n",
            "accounts.password_hashing.memory_cost_kibibytes",
            id="too little hashing memory",
        ),
    ],
)
def test_invalid_accounts_settings_stop_startup(
    tmp_path: Path, local_configuration: str, named_setting: str
) -> None:
    with pytest.raises(DmwError) as raised:
        settings_with_local_configuration(tmp_path, local_configuration)

    assert raised.value.code is ErrorCode.CONFIGURATION_INVALID
    assert named_setting in raised.value.message
    assert "too-short" not in str(raised.value)
