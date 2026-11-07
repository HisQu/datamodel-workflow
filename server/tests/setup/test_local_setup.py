"""`just configure-local` writes connector settings with every agent and API route in
scope (ADR-0019, "Acceptance and provider scope"), none commented out, and no secret in
them (connector.md CN-3, CN-9). The script is standard library only; it is loaded from the
repository's `scripts/` folder."""

from __future__ import annotations

import importlib.util
import re
import sys
import tomllib
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

if TYPE_CHECKING:
    from types import ModuleType

SCRIPT: Final = Path(__file__).resolve().parents[3] / "scripts" / "local_setup.py"
ORIGIN: Final = "http://127.0.0.1:5173"


def _local_setup() -> ModuleType:
    # Its sibling modules (local_mongo) import from scripts/, which conftest.py puts on the path.
    spec = importlib.util.spec_from_file_location("local_setup", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("local_setup", module)
    spec.loader.exec_module(module)
    return module


def test_the_connector_settings_name_every_provider_in_scope() -> None:
    text: str = _local_setup().connector_configuration(ORIGIN)
    settings = tomllib.loads(text)

    assert settings["servers"] == [{"origin": ORIGIN}]
    assert set(settings["agents"]) == {"claude-code", "codex", "gemini-cli"}
    # AP-1 (Johannes, 21 Oct: "Your setup + DMW" is the default): Claude Code runs the person's
    # own setup plus DMW; Codex keeps DMW's own profile (RGC-1).
    assert settings["agents"]["claude-code"]["profile"] == "user"
    assert settings["agents"]["codex"]["profile"] == "dedicated"
    assert set(settings["api_routes"]) == {"openai", "anthropic", "gemini", "kisski"}
    assert {route["api"] for route in settings["api_routes"].values()} == {
        "openai",
        "anthropic",
        "gemini",
        "openai_compatible",
    }
    assert settings["gta"]["requirement"].startswith(
        "gta[anthropic,kisski] @ git+ssh://git@github.com/HisQu/GTA.git@"
    )
    assert {route["key"] for route in settings["api_routes"].values()} == {
        "openai",
        "anthropic",
        "gemini",
        "kisski",
    }
    for agent in settings["agents"].values():
        assert agent["install_hint"]
        assert agent["login_hint"]
    for route in settings["api_routes"].values():
        assert route["key_hint"] == f"just connector-key {route['key']}"


def test_the_mvp2_workspace_and_converter_wheels_need_no_manual_edit() -> None:
    """MVP 2's converter tool reads the reports from a workspace through a profile that
    opts in (Q-81), and installs the converter from a wheel folder: both are this
    checkout's folders, which `just mvp2-prepare` fills."""
    local_setup = _local_setup()
    settings = tomllib.loads(local_setup.connector_configuration(ORIGIN))

    profile = settings["permission_profiles"]["annual-reports"]
    workspace = settings["workspaces"][profile["workspace"]]
    assert Path(workspace["path"]) == local_setup.WORKSPACE_DIRECTORY
    assert profile["item_tools_workspace"] == "read"
    assert {profile[access] for access in ("read", "write", "execute", "fetch")} == {"deny"}
    assert [Path(folder) for folder in settings["tool_runtimes"]["python"]["find_links"]] == [
        local_setup.WHEELS_DIRECTORY
    ]


def test_no_provider_is_commented_out_and_no_key_is_written() -> None:
    text: str = _local_setup().connector_configuration(ORIGIN)

    commented_tables = [line for line in text.splitlines() if re.match(r"^\s*#\s*\[", line)]
    assert commented_tables == []
    assert "{origin}" not in text
    assert re.search(r"\{[a-z_]+\}", text) is None, "every placeholder is filled"
    assert re.search(r"\b(sk-|AIza|ghp_)", text) is None
    assert "key = " in text, "keys are named, by the names `keys set` stores them under"


@pytest.fixture
def setup(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    """The script, writing into `tmp_path` instead of this checkout's `.local/dmw/`."""
    local_setup = _local_setup()
    for setting in (
        "LOCAL_DIRECTORY",
        "WORKSPACE_DIRECTORY",
        "WHEELS_DIRECTORY",
        "DATA_DIRECTORY",
        "SERVER_CONFIGURATION_FILE",
        "CONNECTOR_CONFIGURATION_FILE",
        "COMPOSE_ENVIRONMENT_FILE",
        "MONGO_ENVIRONMENT_FILE",
        "MONGOT_ENVIRONMENT_FILE",
        "JUST_SETTINGS_FILE",
    ):
        monkeypatch.setattr(local_setup, setting, tmp_path / getattr(local_setup, setting).name)
    return local_setup


def test_local_session_cookie_names_are_stable_and_distinct_per_origin(
    setup: ModuleType,
) -> None:
    names = []
    for port in (5173, 5191, 5173):
        ports = setup.LocalPorts(web=port, server=8000, mongo=27017)
        assert setup.configure_local("native", ports) == 0
        configuration = tomllib.loads(setup.SERVER_CONFIGURATION_FILE.read_text(encoding="utf-8"))
        cookie = configuration["accounts"]["session_cookie"]
        assert cookie["secure"] is False
        assert re.fullmatch(r"dmw_session_[a-f0-9]{12}", cookie["name"])
        names.append(cookie["name"])
    assert names[0] == names[2]
    assert names[0] != names[1]

    assert setup.configure_local("docker", ports) == 0
    environment = setup.COMPOSE_ENVIRONMENT_FILE.read_text(encoding="utf-8")
    docker_name = re.search(r"DMW_ACCOUNTS__SESSION_COOKIE__NAME=(\w+)", environment)
    assert docker_name is not None
    assert docker_name[1] not in names


def _environment(path: Path) -> dict[str, str]:
    lines = path.read_text(encoding="utf-8").splitlines()
    return dict(line.split("=", 1) for line in lines if "=" in line and not line.startswith("#"))


def test_compose_mongodb_gets_generated_credentials_that_are_never_printed(
    setup: ModuleType, capsys: pytest.CaptureFixture[str]
) -> None:
    """Security review H-3: the compose MongoDB runs with a login. The server connects as
    DMW's own user; the passwords, and the setup token (28 Oct: an integrator had to delete a
    log), stay in the git-ignored files and out of the output."""
    ports = setup.LocalPorts(web=5173, server=8000, mongo=27017)

    assert setup.configure_local("docker", ports) == 0

    mongo = _environment(setup.MONGO_ENVIRONMENT_FILE)
    server = _environment(setup.COMPOSE_ENVIRONMENT_FILE)
    password = mongo["MONGO_DMW_PASSWORD"]
    assert re.fullmatch(r"[0-9a-f]{48}", password)
    assert re.fullmatch(r"[0-9a-f]{48}", mongo["MONGO_INITDB_ROOT_PASSWORD"])
    assert password != mongo["MONGO_INITDB_ROOT_PASSWORD"]
    assert mongo["MONGO_DMW_DATABASE"] == "dmw"
    assert server["DMW_SERVER__API_DOCUMENTATION"] == "true"
    assert server["DMW_MONGO__CONNECTION_URL"] == (
        f"mongodb://dmw:{password}@mongo:27017/dmw?authSource=dmw"
    )
    assert _environment(setup.MONGOT_ENVIRONMENT_FILE) == {
        "MONGOT_PASSWORD": mongo["MONGOT_PASSWORD"]
    }, "mongot gets its own password and nothing else of MongoDB's"
    assert re.fullmatch(r"[0-9a-f]{48}", mongo["MONGOT_PASSWORD"])
    assert re.fullmatch(r"[A-Za-z0-9+/=]{6,1024}", mongo["MONGO_REPLICA_SET_KEY"]), "a keyFile"
    output = capsys.readouterr().out
    for secret in ("MONGO_DMW_PASSWORD", "MONGO_INITDB_ROOT_PASSWORD", "MONGOT_PASSWORD"):
        assert mongo[secret] not in output
    assert mongo["MONGO_REPLICA_SET_KEY"][:32] not in output
    configuration = tomllib.loads(setup.SERVER_CONFIGURATION_FILE.read_text(encoding="utf-8"))
    assert configuration["accounts"]["first_administrator_setup_token"] not in output

    assert setup.configure_local("docker", ports) == 0
    assert _environment(setup.MONGO_ENVIRONMENT_FILE) == mongo, "the volume keeps its users"


def test_an_installation_from_before_mongodb_search_keeps_its_passwords(
    setup: ModuleType,
) -> None:
    """A mongo.env without mongot's password and the replica set's key gets both; the root and
    DMW passwords the volume was made with stay."""
    setup.MONGO_ENVIRONMENT_FILE.write_text(
        "MONGO_INITDB_ROOT_PASSWORD=fictional-root\nMONGO_DMW_PASSWORD=fictional-dmw\n",
        encoding="utf-8",
    )
    ports = setup.LocalPorts(web=5173, server=8000, mongo=27017)

    assert setup.configure_local("docker", ports) == 0

    mongo = _environment(setup.MONGO_ENVIRONMENT_FILE)
    kept = (mongo["MONGO_INITDB_ROOT_PASSWORD"], mongo["MONGO_DMW_PASSWORD"])
    assert kept == ("fictional-root", "fictional-dmw")
    assert mongo["MONGOT_PASSWORD"]
    assert mongo["MONGO_REPLICA_SET_KEY"]


def test_path_a_keeps_a_connection_url_with_a_login(setup: ModuleType) -> None:
    """Path A with MongoDB authentication: the URL someone set by hand survives."""
    ports = setup.LocalPorts(web=5173, server=8000, mongo=27017)
    assert setup.configure_local("native", ports) == 0
    configuration = setup.SERVER_CONFIGURATION_FILE.read_text(encoding="utf-8")
    assert tomllib.loads(configuration)["mongo"]["connection_url"] == (
        "mongodb://127.0.0.1:27017/?directConnection=true"
    ), "the replica-set member names itself `mongo`, which only its Docker network resolves"
    assert tomllib.loads(configuration)["server"]["trusted_proxy_addresses"] == ["127.0.0.1"]
    assert tomllib.loads(configuration)["server"]["api_documentation"] is True, "local only"
    with_login = "mongodb://dmw:fictional-password@127.0.0.1:27017/dmw?authSource=dmw"
    setup.SERVER_CONFIGURATION_FILE.write_text(
        configuration.replace("mongodb://127.0.0.1:27017/?directConnection=true", with_login),
        encoding="utf-8",
    )

    assert setup.configure_local("native", ports) == 0

    configuration = setup.SERVER_CONFIGURATION_FILE.read_text(encoding="utf-8")
    assert tomllib.loads(configuration)["mongo"]["connection_url"] == with_login


def test_this_checkouts_researchspace_tool_is_an_installation_setting(
    setup: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The platform ships no ResearchSpace configuration tool (knowledge-data.md K-13): the
    checkout's tool is written into its configuration, and a checkout without it gets none."""
    ports = setup.LocalPorts(web=5173, server=8000, mongo=27017)
    assert setup.configure_local("native", ports) == 0
    written = tomllib.loads(setup.SERVER_CONFIGURATION_FILE.read_text(encoding="utf-8"))
    command = written["data"]["researchspace"]["tool_command"]
    assert (
        command[command.index("--directory") + 1] == setup.RESEARCHSPACE_TOOL_DIRECTORY.as_posix()
    )
    assert command[-2:] == ["python", "-m"]

    monkeypatch.setattr(setup, "RESEARCHSPACE_TOOL_DIRECTORY", tmp_path / "no-tool")
    assert setup.configure_local("native", ports) == 0
    written = tomllib.loads(setup.SERVER_CONFIGURATION_FILE.read_text(encoding="utf-8"))
    assert "researchspace" not in written["data"]


def test_configure_local_keeps_the_recorded_mongodb_container(setup: ModuleType) -> None:
    """`db-start` records its container in settings.env once; writing the configuration
    again must not drop it, or the next start would infer, and possibly pick, another."""
    record = importlib.import_module("local_settings").SettingsContainerRecord
    container = importlib.import_module("local_mongo").MongoContainer(
        "dmw-mongo-27017", "dmw-mongo-27017-data"
    )

    ports = setup.LocalPorts(web=5173, server=8000, mongo=27017)
    assert setup.configure_local("native", ports) == 0
    record(setup.JUST_SETTINGS_FILE).record(container, 27017)

    assert setup.configure_local("native", ports) == 0

    settings = _environment(setup.JUST_SETTINGS_FILE)
    assert record(setup.JUST_SETTINGS_FILE).recorded(27017) == container
    assert settings["LOCAL_MONGO_PORT"] == "27017", "the rest is written as before"


def test_an_interrupted_configure_local_leaves_every_file_whole(
    setup: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Review of 91b5ea6a: configure-local rewrote settings.env in place, so a stop
    mid-write left part of a MongoDB record. Each file is now replaced in one step."""
    ports = setup.LocalPorts(web=5173, server=8000, mongo=27017)
    assert setup.configure_local("native", ports) == 0
    folder = setup.JUST_SETTINGS_FILE.parent
    before = {path.name: path.read_bytes() for path in folder.iterdir() if path.is_file()}

    def interrupted(_self: Path, _target: Path) -> None:
        message = "interrupted"
        raise OSError(message)

    monkeypatch.setattr(Path, "replace", interrupted)
    with pytest.raises(OSError, match="interrupted"):
        setup.configure_local("native", setup.LocalPorts(web=5191, server=8091, mongo=27091))

    assert {
        path.name: path.read_bytes() for path in folder.iterdir() if path.is_file()
    } == before, "no temp file"


def test_path_b_port_is_chosen_once_and_reaches_compose(setup: ModuleType) -> None:
    """A second installation on the same PC needs another published port; compose.yaml
    reads it from the variable `just up` loads from settings.env."""
    ports = setup.LocalPorts(web=5173, server=8000, mongo=27017, docker_web=8091)

    assert setup.configure_local("docker", ports) == 0

    settings = _environment(setup.JUST_SETTINGS_FILE)
    assert settings["LOCAL_DOCKER_WEB_PORT"] == "8091"
    assert settings["LOCAL_ORIGIN"] == "http://127.0.0.1:8091"
    assert settings["LOCAL_WEB_PORT"] == "5173", "Path A's port is kept for switching back"
    compose = (SCRIPT.parents[1] / "compose.yaml").read_text(encoding="utf-8")
    assert '"127.0.0.1:${LOCAL_DOCKER_WEB_PORT:-8080}:8080"' in compose
    assert "http://127.0.0.1:8080" not in compose.split("services:", 1)[1]


def test_the_compose_file_publishes_no_mongodb_port_and_turns_on_authentication() -> None:
    compose = (SCRIPT.parents[1] / "compose.yaml").read_text(encoding="utf-8")
    databases = compose.split("\n  mongo:\n", 1)[1].split("\nnetworks:\n", 1)[0]

    assert "ports:" not in databases, "neither mongod nor mongot is published on the host"
    assert '"--auth", "--keyFile"' in databases
    assert "mongo.env" in databases
    assert "replica-set.js" in databases, "the users are brought up to date on every volume"
    mongo, rest = databases.split("\n  mongo-setup:\n", 1)
    setup = rest.split("\n  mongot:\n", 1)[0]
    for service in (mongo, setup):
        assert "env_file" not in service, "no secret in a container's configuration"
        assert "./.local/dmw/mongo.env:/run/secrets/mongo.env:ro" in service
    assert "MONGO_INITDB_ROOT_PASSWORD_FILE=/run/mongo/root-password" in mongo
    assert "--password" not in setup, "no secret on mongosh's command line"
    assert "mongodb://mongo:27017" not in compose.split("\n  mongo:\n", 1)[0], (
        "the server's URL carries DMW's user"
    )


def test_claude_login_folder_is_optional_escaped_and_preserved(setup: ModuleType) -> None:
    assert (
        "env" not in tomllib.loads(setup.connector_configuration(ORIGIN))["agents"]["claude-code"]
    )
    folder = 'C:\\Users\\Fictional User\\.claude-"balanced"'
    assert setup.main(["configure-local", "--claude-config-dir", folder]) == 0
    configuration = tomllib.loads(setup.CONNECTOR_CONFIGURATION_FILE.read_text(encoding="utf-8"))
    assert configuration["agents"]["claude-code"]["env"] == {"CLAUDE_CONFIG_DIR": folder}
    assert configuration["agents"]["claude-code"]["profile"] == "user"
    assert configuration["agents"]["codex"]["profile"] == "dedicated"
    assert "env" not in configuration["agents"]["codex"]
    assert setup.main(["configure-local"]) == 0
    configuration = tomllib.loads(setup.CONNECTOR_CONFIGURATION_FILE.read_text(encoding="utf-8"))
    assert configuration["agents"]["claude-code"]["env"]["CLAUDE_CONFIG_DIR"] == folder


# Spec: C1-P9's design note A18 under AP-1: `configure-local` writes the file from the template
# again, and the setup the file already chose for Claude Code stays, as its login folder does, so
# no developer is signed out by it. The file chooses the other setup than the template writes.
def test_configure_local_keeps_the_claude_code_setup_the_file_chose(setup: ModuleType) -> None:
    assert setup.main(["configure-local"]) == 0
    path = setup.CONNECTOR_CONFIGURATION_FILE
    written = tomllib.loads(path.read_text(encoding="utf-8"))["agents"]["claude-code"]["profile"]
    chosen = "dedicated" if written == "user" else "user"
    head = '[agents.claude-code]\nadapter = "@agentclientprotocol/claude-agent-acp"\n'
    text = path.read_text(encoding="utf-8")
    path.write_text(
        text.replace(f'{head}profile = "{written}"', f'{head}profile = "{chosen}"'),
        encoding="utf-8",
    )

    assert setup.main(["configure-local"]) == 0
    configuration = tomllib.loads(path.read_text(encoding="utf-8"))
    assert configuration["agents"]["claude-code"]["profile"] == chosen
