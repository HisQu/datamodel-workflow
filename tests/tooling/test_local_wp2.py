"""The local launcher must not reuse other instances' credentials or processes."""

import base64
import json
import os
import subprocess
from pathlib import Path
from unittest.mock import Mock

import psutil
import pytest

from scripts import local_wp2


@pytest.mark.parametrize("name", ["SYSTEMDRIVE", "SystemDrive", "systemdrive"])
def test_windows_children_retain_the_system_drive_without_inheriting_secrets(
    monkeypatch, tmp_path, name
):
    monkeypatch.setenv(name, "Z:")
    monkeypatch.setenv("PROCESSOR_ARCHITECTURE", "AMD64")
    monkeypatch.setenv("PRIVATE_TEST_TOKEN", "private")
    environment = local_wp2.runtime_environment(tmp_path)
    assert {key.upper(): value for key, value in environment.items()}[
        "SYSTEMDRIVE"
    ] == "Z:"
    assert environment["PROCESSOR_ARCHITECTURE"] == "AMD64"
    assert "PRIVATE_TEST_TOKEN" not in environment


def test_provider_profile_is_opt_in_allowlisted_and_backend_only(monkeypatch, tmp_path):
    runtime = tmp_path / "wp2"
    runtime.mkdir()
    monkeypatch.setattr(local_wp2, "RUNTIME", runtime)
    source = tmp_path / "provider.env"
    source.write_text(
        "OPENAI_API_KEY=local-test-key\n"
        "GOOGLE_API_KEY=local-google-key\n"
        "DEFAULT_ONTOLOGY_PROVIDER=google\n"
        "DEFAULT_ONTOLOGY_MODEL_NAME=shared-id\n"
        "MONGO_URI=mongodb://remote:27017\n"
        "GITHUB_APP_PRIVATE_KEY=forbidden\n"
        "JWT_SECRET=forbidden\n"
        "HAIU_STORAGE=forbidden\n"
        "OPENAI_BASE_URL_KISSKI=https://local.example/api\n",
        encoding="utf-8",
    )
    assert local_wp2.provider_profile_environment() == {}
    (runtime / "provider-source.json").write_text(
        json.dumps({"env_file": str(source.resolve())}),
        encoding="utf-8",
    )
    backend = local_wp2.child_environment("isolated-jwt")
    frontend = local_wp2.frontend_environment()
    assert backend["OPENAI_API_KEY"] == "local-test-key"
    assert backend["GOOGLE_API_KEY"] == "local-google-key"
    assert "DEFAULT_ONTOLOGY_PROVIDER" not in backend
    assert "DEFAULT_ONTOLOGY_MODEL_NAME" not in backend
    assert backend["MONGO_URI"] == local_wp2.LOCAL_MONGO_URI
    assert backend["JWT_SECRET"] == "isolated-jwt"
    assert "GITHUB_APP_PRIVATE_KEY" not in backend
    assert "HAIU_STORAGE" not in backend
    assert not local_wp2.PROVIDER_VARIABLES.intersection(frontend)


def test_local_connection_master_persists_without_reaching_frontend(
    monkeypatch, tmp_path
):
    runtime = tmp_path / "wp2"
    monkeypatch.setattr(local_wp2, "RUNTIME", runtime)
    first = local_wp2.child_environment("jwt-one")
    second = local_wp2.child_environment("jwt-two")
    assert first["DMW_CONNECTION_KEYRING"] == second["DMW_CONNECTION_KEYRING"]
    keyring = json.loads(first["DMW_CONNECTION_KEYRING"])
    assert keyring["active"] == "local-v1"
    assert len(base64.b64decode(keyring["keys"]["local-v1"])) == 32
    assert (runtime / "connection-keyring.json").is_file()
    assert "DMW_CONNECTION_KEYRING" not in local_wp2.frontend_environment()


def test_opt_in_provider_profile_can_supply_existing_connection_master(
    monkeypatch, tmp_path
):
    runtime = tmp_path / "wp2"
    runtime.mkdir()
    monkeypatch.setattr(local_wp2, "RUNTIME", runtime)
    keyring = json.dumps(
        {
            "active": "v1",
            "keys": {
                "v1": base64.b64encode(b"a" * 32).decode(),
            },
        }
    )
    source = tmp_path / "provider.env"
    source.write_text(f"DMW_CONNECTION_KEYRING='{keyring}'\n", encoding="utf-8")
    (runtime / "provider-source.json").write_text(
        json.dumps({"env_file": str(source.resolve())}),
        encoding="utf-8",
    )
    backend = local_wp2.child_environment("jwt")
    assert backend["DMW_CONNECTION_KEYRING"] == keyring
    assert not (runtime / "connection-keyring.json").exists()
    assert "DMW_CONNECTION_KEYRING" not in local_wp2.frontend_environment()


def test_github_app_profile_is_opt_in_and_backend_only(monkeypatch, tmp_path):
    runtime = tmp_path / "wp2"
    runtime.mkdir()
    monkeypatch.setattr(local_wp2, "RUNTIME", runtime)
    source = tmp_path / "existing" / ".env"
    source.parent.mkdir()
    source.write_text(
        "GITHUB_APP_ID=app-123\n"
        "GITHUB_APP_INSTALLATION_ID=installation-456\n"
        "GITHUB_APP_PRIVATE_KEY=literal$VALUE\\nsecond-line\n"
        "MONGO_URI=mongodb://not-local\n"
        "JWT_SECRET=not-local\n"
        "OPENAI_API_KEY=not-for-this-profile\n"
        "GITHUB_READ_TOKEN=not-a-writer\n",
        encoding="utf-8",
    )
    assert local_wp2.github_app_profile_environment() == {}
    (runtime / "github-source.json").write_text(
        json.dumps({"env_file": str(source.resolve())}),
        encoding="utf-8",
    )

    backend = local_wp2.child_environment("local-jwt")
    frontend = local_wp2.frontend_environment()
    assert backend["GITHUB_APP_ID"] == "app-123"
    assert backend["GITHUB_APP_INSTALLATION_ID"] == "installation-456"
    assert backend["GITHUB_APP_PRIVATE_KEY"] == "literal$VALUE\\nsecond-line"
    assert backend["MONGO_URI"] == local_wp2.LOCAL_MONGO_URI
    assert backend["JWT_SECRET"] == "local-jwt"
    assert "OPENAI_API_KEY" not in backend
    assert "GITHUB_READ_TOKEN" not in backend
    assert local_wp2.GITHUB_APP_VARIABLES.isdisjoint(frontend)
    assert "literal$VALUE\\nsecond-line" not in frontend.values()


def test_github_app_profile_resolves_relative_private_key_from_env_file(
    monkeypatch, tmp_path
):
    runtime = tmp_path / "wp2"
    runtime.mkdir()
    monkeypatch.setattr(local_wp2, "RUNTIME", runtime)
    source = tmp_path / "existing" / ".env"
    key = source.parent / "keys" / "app.pem"
    key.parent.mkdir(parents=True)
    key.write_text("test-key", encoding="utf-8")
    source.write_text(
        "GITHUB_APP_ID=app-123\n"
        "GITHUB_APP_INSTALLATION_ID=installation-456\n"
        "GITHUB_APP_PRIVATE_KEY_PATH=keys/app.pem\n",
        encoding="utf-8",
    )
    (runtime / "github-source.json").write_text(
        json.dumps({"env_file": str(source.resolve())}),
        encoding="utf-8",
    )

    backend = local_wp2.child_environment("local-jwt")
    assert backend["GITHUB_APP_PRIVATE_KEY_PATH"] == str(key.resolve())
    assert "GITHUB_APP_PRIVATE_KEY_PATH" not in local_wp2.frontend_environment()


@pytest.mark.parametrize(
    "profile",
    [
        [],
        {"env_file": 123},
        {"env_file": ""},
        {"env_file": "relative.env"},
        {"env_file": "C:/missing.env", "MONGO_URI": "mongodb://not-local"},
    ],
)
def test_github_app_profile_rejects_bad_schema(monkeypatch, tmp_path, profile):
    runtime = tmp_path / "wp2"
    runtime.mkdir()
    monkeypatch.setattr(local_wp2, "RUNTIME", runtime)
    (runtime / "github-source.json").write_text(json.dumps(profile), encoding="utf-8")
    before = {path: path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()}
    with pytest.raises(ValueError):
        local_wp2.child_environment("local-jwt")
    assert {
        path: path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()
    } == before


@pytest.mark.parametrize(
    "body",
    [
        pytest.param(
            "GITHUB_APP_ID=app-123\nGITHUB_APP_PRIVATE_KEY=test-key\n",
            id="missing-installation",
        ),
        pytest.param(
            "GITHUB_APP_INSTALLATION_ID=installation-456\nGITHUB_APP_PRIVATE_KEY=test-key\n",
            id="missing-app",
        ),
        pytest.param(
            "GITHUB_APP_ID=app-123\nGITHUB_APP_INSTALLATION_ID=installation-456\n",
            id="missing-key",
        ),
        pytest.param(
            "GITHUB_APP_ID=app-123\nGITHUB_APP_PRIVATE_KEY_PATH=missing.pem\n",
            id="missing-key-file",
        ),
    ],
)
def test_github_app_profile_requires_complete_existing_credentials(
    monkeypatch,
    tmp_path,
    body,
):
    runtime = tmp_path / "wp2"
    runtime.mkdir()
    monkeypatch.setattr(local_wp2, "RUNTIME", runtime)
    source = tmp_path / ".env"
    source.write_text(body, encoding="utf-8")
    (runtime / "github-source.json").write_text(
        json.dumps({"env_file": str(source.resolve())}),
        encoding="utf-8",
    )
    before = {path: path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()}
    with pytest.raises(ValueError):
        local_wp2.child_environment("local-jwt")
    assert {
        path: path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()
    } == before


@pytest.mark.parametrize(
    "profile",
    [
        {"env_file": "relative.env"},
        {"env_file": "C:/missing.env", "mongo_uri": "mongodb://remote"},
    ],
)
def test_provider_profile_rejects_non_absolute_or_extra_configuration(
    monkeypatch, tmp_path, profile
):
    runtime = tmp_path / "wp2"
    runtime.mkdir()
    monkeypatch.setattr(local_wp2, "RUNTIME", runtime)
    (runtime / "provider-source.json").write_text(json.dumps(profile), encoding="utf-8")
    with pytest.raises(ValueError):
        local_wp2.provider_profile_environment()


def test_corpus_source_profile_forwards_only_installed_backend_reference(
    monkeypatch, tmp_path
):
    runtime = tmp_path / "wp2"
    runtime.mkdir()
    monkeypatch.setattr(local_wp2, "RUNTIME", runtime)
    source = tmp_path / "source.env"
    source.write_text(
        "MONGO_URI=mongodb://source.example/?token=literal$VALUE\n"
        "JWT_SECRET=unrelated\n",
        encoding="utf-8",
    )
    (runtime / "project.yaml").write_text(
        "project:\n  corpus_imports:\n    connections:\n"
        "    - uri_env: CORPUS_SOURCE_RG_URI\n",
        encoding="utf-8",
    )
    assert local_wp2.corpus_source_profile_environment() == {}
    (runtime / "corpus-source.json").write_text(
        json.dumps(
            {
                "env_file": str(source.resolve()),
                "variables": {"CORPUS_SOURCE_RG_URI": "MONGO_URI"},
            }
        ),
        encoding="utf-8",
    )
    backend = local_wp2.child_environment("local-secret")
    assert (
        backend["CORPUS_SOURCE_RG_URI"]
        == "mongodb://source.example/?token=literal$VALUE"
    )
    assert backend["MONGO_URI"] == local_wp2.LOCAL_MONGO_URI
    assert backend["MONGO_DB"] == local_wp2.LOCAL_MONGO_DB
    assert "CORPUS_SOURCE_RG_URI" not in local_wp2.frontend_environment()
    assert backend["JWT_SECRET"] == "local-secret"


@pytest.mark.parametrize(
    "variables",
    [
        pytest.param({"MONGO_URI": "MONGO_URI"}, id="application-variable-override"),
        pytest.param({"CORPUS_SOURCE_OTHER_URI": "MONGO_URI"}, id="uninstalled-source"),
        pytest.param({"CORPUS_SOURCE_RG_URI": "ABSENT"}, id="absent-source-value"),
    ],
)
def test_corpus_source_profile_rejects_override_uninstalled_and_missing(
    monkeypatch, tmp_path, variables
):
    runtime = tmp_path / "wp2"
    runtime.mkdir()
    monkeypatch.setattr(local_wp2, "RUNTIME", runtime)
    source = tmp_path / "source.env"
    source.write_text("MONGO_URI=mongodb://source\n", encoding="utf-8")
    (runtime / "project.yaml").write_text(
        "project:\n  corpus_imports:\n    connections:\n"
        "    - uri_env: CORPUS_SOURCE_RG_URI\n",
        encoding="utf-8",
    )
    (runtime / "corpus-source.json").write_text(
        json.dumps(
            {
                "env_file": str(source.resolve()),
                "variables": variables,
            }
        ),
        encoding="utf-8",
    )
    (runtime / "connection-keyring.json").write_text(
        json.dumps(
            {
                "active": "local-v1",
                "keys": {"local-v1": base64.b64encode(b"x" * 32).decode()},
            }
        ),
        encoding="utf-8",
    )
    before = {path: path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()}
    with pytest.raises(ValueError) as caught:
        local_wp2.child_environment("local-secret")
    assert {
        path: path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()
    } == before
    assert "mongodb://source" not in str(caught.value)


def test_backend_environment_discards_inherited_application_configuration(
    monkeypatch, tmp_path
):
    runtime = tmp_path / "wp2"
    monkeypatch.setattr(local_wp2, "RUNTIME", runtime)
    inherited = {
        "OPENAI_API_KEY": "inherited-provider-secret",
        "ANTHROPIC_API_KEY": "inherited-second-provider-secret",
        "GITHUB_APP_ID": "inherited-app-id",
        "GITHUB_APP_INSTALLATION_ID": "inherited-installation-id",
        "GITHUB_APP_PRIVATE_KEY": "inherited-private-key",
        "GITHUB_APP_PRIVATE_KEY_PATH": "inherited-private-key-path",
        "GITHUB_READ_TOKEN": "inherited-read-token",
        "GH_TOKEN": "inherited-cli-token",
        "MONGO_URI": "mongodb://another-instance:27017",
        "MONGO_DB": "another-database",
        "JWT_SECRET": "inherited-jwt-secret",
        "DMW_PROJECT_CONFIG": "inherited-project-config",
        "PYTHONPATH": "inherited-python-path",
        "NODE_OPTIONS": "inherited-node-options",
    }
    for key, value in inherited.items():
        monkeypatch.setenv(key, value)

    env = local_wp2.child_environment("explicit-local-secret")

    assert not set(inherited.values()).intersection(env.values())
    assert env["JWT_SECRET"] == "explicit-local-secret"
    assert env["MONGO_URI"] == "mongodb://127.0.0.1:27027"
    assert env["MONGO_DB"] == "dmw_refactor_wp2"
    assert env["PYTHON_DOTENV_DISABLED"] == "1"
    for credential in (
        "OPENAI_API_KEY",
        "ANTHROPIC_API_KEY",
        "GITHUB_APP_ID",
        "GITHUB_APP_INSTALLATION_ID",
        "GITHUB_APP_PRIVATE_KEY",
        "GITHUB_APP_PRIVATE_KEY_PATH",
        "GITHUB_READ_TOKEN",
        "GH_TOKEN",
    ):
        assert credential not in env


def test_backend_paths_stay_within_the_owned_runtime(monkeypatch, tmp_path):
    runtime = tmp_path / "wp2"
    monkeypatch.setattr(local_wp2, "RUNTIME", runtime)
    path_settings = (
        "DMW_PROJECT_CONFIG",
        "APPDATA",
        "LOCALAPPDATA",
        "WIN_PD_OVERRIDE_APPDATA",
        "WIN_PD_OVERRIDE_LOCAL_APPDATA",
        "XDG_CONFIG_HOME",
        "XDG_CACHE_HOME",
        "TEMP",
        "TMP",
        "TMPDIR",
    )
    for key in path_settings:
        monkeypatch.setenv(key, str(tmp_path / "another-instance" / key))

    env = local_wp2.child_environment("local-secret")

    for key in path_settings:
        assert Path(env[key]).is_relative_to(runtime), key


def test_frontend_environment_has_no_backend_secrets_or_inherited_build_variables(
    monkeypatch,
    tmp_path,
):
    monkeypatch.setattr(local_wp2, "RUNTIME", tmp_path / "wp2")
    secrets = {
        "JWT_SECRET": "inherited-jwt-secret",
        "GITHUB_READ_TOKEN": "inherited-read-token",
        "MONGO_URI": "mongodb://another-instance",
        "GITHUB_APP_PRIVATE_KEY": "inherited-app-key",
        "OPENAI_API_KEY": "inherited-provider-key",
        "REACT_APP_ACCIDENTAL_SECRET": "inherited-build-secret",
    }
    for key, value in secrets.items():
        monkeypatch.setenv(key, value)

    env = local_wp2.frontend_environment()

    assert set(secrets).isdisjoint(env)
    assert set(secrets.values()).isdisjoint(env.values())
    assert env["REACT_APP_API_BASE"] == local_wp2.API
    assert env["HOST"] == "127.0.0.1"


def test_frontend_project_identity_comes_only_from_selected_nonsecret_configuration(
    monkeypatch, tmp_path
):
    monkeypatch.setattr(local_wp2, "ROOT", tmp_path)
    monkeypatch.setattr(local_wp2, "RUNTIME", tmp_path / ".local" / "wp2")
    monkeypatch.setenv("REACT_APP_PROJECT_ID", "inherited-wrong-project")
    monkeypatch.setenv("VITE_PROJECT_ID", "inherited-wrong-project")
    monkeypatch.setattr(
        local_wp2, "dotenv_values", Mock(side_effect=AssertionError("dotenv read"))
    )
    for profile, fallback in ((None, "rg"), (local_wp2.DEMO_PROFILE, "fictional-demo")):
        runtime, _, api, _, _, _, _, _ = local_wp2.profile_values(profile)
        environment = local_wp2.frontend_environment(profile)
        assert environment["REACT_APP_PROJECT_ID"] == fallback
        runtime.mkdir(parents=True)
        (runtime / "project.yaml").write_text(
            "project:\n  project_id: fictional-configured-project\n", encoding="utf-8"
        )
        environment = local_wp2.frontend_environment(profile)
        assert environment["REACT_APP_PROJECT_ID"] == "fictional-configured-project"
        assert environment["REACT_APP_API_BASE"] == api
        assert not any(key.startswith("VITE_") for key in environment)
    local_wp2.dotenv_values.assert_not_called()


def test_start_passes_credentials_only_to_services_and_never_persists_them(
    monkeypatch, tmp_path
):
    root = tmp_path / "checkout"
    frontend = root / "frontend"
    runtime = root / ".local" / "wp2"
    runtime.mkdir(parents=True)
    executable = (
        root / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    )
    frontend_script = (
        frontend / "node_modules" / "react-scripts" / "scripts" / "start.js"
    )
    for path in (executable, frontend_script):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()
    for key, value in {
        "ROOT": root,
        "FRONTEND": frontend,
        "RUNTIME": runtime,
        "STATE": runtime / "state.json",
    }.items():
        monkeypatch.setattr(local_wp2, key, value)
    monkeypatch.setattr(local_wp2, "_port_is_open", lambda _port: False)
    monkeypatch.setattr(local_wp2.shutil, "which", lambda _name: "fixture-node")
    monkeypatch.setattr(local_wp2, "prepare_runtime", lambda: "fixture-jwt-secret")
    monkeypatch.setattr(local_wp2, "github_read_token", lambda: "fixture-read-token")
    for name in ("compose", "await_ready", "status"):
        monkeypatch.setattr(local_wp2, name, Mock())
    environments = {}

    def launch(label, command, cwd, env):
        environments[label] = dict(env)
        return {
            "pid": 1 if label == "backend" else 2,
            "created": 123.0,
            "command": command,
        }

    monkeypatch.setattr(local_wp2, "launch", launch)
    monkeypatch.setattr(local_wp2, "owned_process", lambda record: Mock())
    local_wp2.start()

    assert environments["backend"]["GITHUB_READ_TOKEN"] == "fixture-read-token"
    assert environments["backend"]["JWT_SECRET"] == "fixture-jwt-secret"
    assert environments["worker"] == environments["backend"]
    assert {"GITHUB_READ_TOKEN", "JWT_SECRET", "MONGO_URI"}.isdisjoint(
        environments["frontend"]
    )
    persisted = local_wp2.STATE.read_text(encoding="utf-8")
    assert set(json.loads(persisted)) == {"backend", "worker", "frontend"}
    assert "fixture-read-token" not in persisted
    assert "fixture-jwt-secret" not in persisted


@pytest.mark.parametrize(
    "returncode,output", [(1, "fixture-token"), (0, "invalid token"), (0, "")]
)
def test_failed_cli_credential_lookup_does_not_expose_output(
    monkeypatch, capsys, returncode, output
):
    monkeypatch.setattr(local_wp2.shutil, "which", lambda _name: "fixture-gh")
    run = Mock(return_value=subprocess.CompletedProcess([], returncode, stdout=output))
    monkeypatch.setattr(local_wp2.subprocess, "run", run)

    with pytest.raises(RuntimeError) as error:
        local_wp2.github_read_token()
    if output:
        assert output not in str(error.value)
    assert not capsys.readouterr().out
    assert run.call_args.kwargs["stdout"] == subprocess.PIPE
    assert run.call_args.kwargs["stderr"] == subprocess.DEVNULL


@pytest.mark.parametrize(
    "created,command",
    [
        (200.0, ["python", "owned-app"]),
        (100.0, ["python", "unrelated-app"]),
    ],
    ids=["reused-pid", "different-command"],
)
def test_process_ownership_rejects_pid_reuse_and_command_changes(
    monkeypatch, created, command
):
    record = {"pid": 12345, "created": 100.0, "command": ["python", "owned-app"]}
    process = Mock(pid=12345)
    process.create_time.return_value = created
    process.cmdline.return_value = command
    monkeypatch.setattr(local_wp2.psutil, "Process", lambda _pid: process)

    with pytest.raises(RuntimeError):
        local_wp2.owned_process(record)
    with pytest.raises(RuntimeError):
        local_wp2.stop_process(record)
    if created != record["created"]:
        process.cmdline.assert_not_called()
    process.terminate.assert_not_called()
    process.kill.assert_not_called()
    process.children.assert_not_called()


def test_stop_continues_when_a_verified_parents_child_disappears(monkeypatch):
    record = {"pid": 12345, "created": 100.0, "command": ["python", "owned-app"]}
    parent = Mock(pid=12345)
    parent.create_time.return_value = record["created"]
    parent.cmdline.return_value = record["command"]
    child = Mock(pid=12346)
    child.create_time.side_effect = psutil.NoSuchProcess(12346)
    parent.children.return_value = [child]
    monkeypatch.setattr(local_wp2.psutil, "Process", lambda _pid: parent)
    monkeypatch.setattr(
        local_wp2.psutil, "wait_procs", lambda *_args, **_kwargs: ([], [])
    )
    local_wp2.stop_process(record)
    parent.terminate.assert_called_once()
    child.terminate.assert_not_called()
    child.cmdline.assert_not_called()


def test_vanished_process_is_not_treated_as_owned(monkeypatch):
    constructor = Mock(side_effect=psutil.NoSuchProcess(12345))
    monkeypatch.setattr(local_wp2.psutil, "Process", constructor)

    assert (
        local_wp2.owned_process(
            {"pid": 12345, "created": 100.0, "command": ["python", "owned-app"]}
        )
        is None
    )


@pytest.mark.parametrize("occupied_port", [8012, 3012])
def test_occupied_ports_abort_before_starting_or_stopping_any_service(
    monkeypatch, occupied_port
):
    monkeypatch.setattr(local_wp2, "read_state", dict)
    monkeypatch.setattr(local_wp2, "_port_is_open", lambda port: port == occupied_port)
    side_effect = Mock(
        side_effect=AssertionError("Port conflict reached service setup")
    )
    for name in ("compose", "launch", "stop_process", "prepare_runtime", "save_state"):
        monkeypatch.setattr(local_wp2, name, side_effect)

    with pytest.raises(RuntimeError):
        local_wp2.start()
    side_effect.assert_not_called()


@pytest.mark.parametrize("failure_at", ["constructor", "identity", "signal"])
@pytest.mark.parametrize("error_type", [psutil.AccessDenied, psutil.NoSuchProcess])
def test_demo_stop_skips_unverifiable_pid_and_stops_other_owned_services(
    monkeypatch, tmp_path, capsys, failure_at, error_type
):
    monkeypatch.setattr(local_wp2, "ROOT", tmp_path)
    runtime = tmp_path / ".local" / "demo"
    runtime.mkdir(parents=True)
    (runtime / "empty.env").touch()
    state = {
        label: {"pid": index, "created": 100.0, "command": [label, "fixture"]}
        for index, label in enumerate(local_wp2.SERVICES, start=1)
    }
    processes = {}
    for label, record in state.items():
        process = Mock()
        process.pid = record["pid"]
        process.create_time.return_value = record["created"]
        process.cmdline.return_value = record["command"]
        process.children.return_value = []
        processes[label] = process
    inaccessible = processes["frontend"]
    if failure_at == "identity":
        inaccessible.cmdline.side_effect = error_type(inaccessible.pid)
    elif failure_at == "signal":
        inaccessible.terminate.side_effect = error_type(inaccessible.pid)

    def process_for_pid(pid):
        if pid == inaccessible.pid and failure_at == "constructor":
            raise error_type(pid)
        return next(process for process in processes.values() if process.pid == pid)

    monkeypatch.setattr(local_wp2.psutil, "Process", process_for_pid)
    monkeypatch.setattr(
        local_wp2.psutil, "wait_procs", lambda *_args, **_kwargs: ([], [])
    )
    monkeypatch.setattr(local_wp2, "read_state", Mock(return_value=state))
    monkeypatch.setattr(local_wp2, "save_state", Mock())
    monkeypatch.setattr(local_wp2, "compose", Mock())
    local_wp2.stop(local_wp2.DEMO_PROFILE)
    for label in ("backend", "worker"):
        processes[label].terminate.assert_called_once()
    if failure_at != "signal":
        inaccessible.terminate.assert_not_called()
    inaccessible.kill.assert_not_called()
    retained = (
        {"frontend": state["frontend"]} if error_type is psutil.AccessDenied else {}
    )
    local_wp2.save_state.assert_called_once_with(
        retained, profile=local_wp2.DEMO_PROFILE
    )
    local_wp2.compose.assert_called_once_with(
        "stop", "mongo", profile=local_wp2.DEMO_PROFILE
    )
    if retained:
        assert (
            "Unverified process records retained: frontend" in capsys.readouterr().out
        )


def test_demo_environment_never_loads_wp2_profiles_or_inherited_sources(
    monkeypatch, tmp_path
):
    runtime = tmp_path / ".local" / "demo"
    monkeypatch.setattr(local_wp2, "RUNTIME", runtime)
    monkeypatch.setattr(local_wp2, "ROOT", tmp_path)
    monkeypatch.setenv("RG_SOURCE_URI", "mongodb://forbidden")
    monkeypatch.setenv("KISSKI_API_KEY", "inherited-forbidden")
    forbidden = Mock(side_effect=AssertionError("Demo loaded a WP2 profile"))
    for name in (
        "provider_profile_environment",
        "github_app_profile_environment",
        "corpus_source_profile_environment",
        "github_read_token",
    ):
        monkeypatch.setattr(local_wp2, name, forbidden)
    (tmp_path / ".local").mkdir()
    (tmp_path / ".local" / "kisski.env").write_text(
        "KISSKI_API_KEY=explicit-fake-key\nRG_SOURCE_URI=mongodb://forbidden\nMONGO_URI=mongodb://forbidden\nGITHUB_READ_TOKEN=forbidden\n",
        encoding="utf-8",
    )
    env = local_wp2.child_environment("local-jwt", profile=local_wp2.DEMO_PROFILE)
    assert env["KISSKI_API_KEY"] == "explicit-fake-key"
    assert env["DMW_DEMO_ROOT"] == str(runtime / "source")
    assert "RG_SOURCE_URI" not in env
    assert "GITHUB_READ_TOKEN" not in env
    assert env["MONGO_URI"] == "mongodb://127.0.0.1:27028"
    forbidden.assert_not_called()


def test_demo_profile_has_separate_loopback_resources(monkeypatch, tmp_path):
    monkeypatch.setattr(local_wp2, "ROOT", tmp_path)
    runtime, _, api, ui, mongo, database, _, _ = local_wp2.profile_values(
        local_wp2.DEMO_PROFILE
    )
    assert runtime == tmp_path / ".local" / "demo"
    assert api == "http://127.0.0.1:8013"
    assert ui == "http://127.0.0.1:3013"
    assert mongo == "mongodb://127.0.0.1:27028"
    assert database == "dmw_demo_disposable"
    frontend = local_wp2.frontend_environment(local_wp2.DEMO_PROFILE)
    assert frontend["HOST"] == "127.0.0.1"
    assert frontend["PORT"] == "3013"
    assert frontend["REACT_APP_API_BASE"] == api
    assert not any(key.startswith("VITE_") for key in frontend)


@pytest.fixture
def demo_launcher(monkeypatch, tmp_path):
    """Exercise the existing start/cleanup path without opening any services."""
    monkeypatch.setattr(local_wp2, "ROOT", tmp_path)
    monkeypatch.setattr(local_wp2, "RUNTIME", tmp_path / ".local" / "wp2")
    monkeypatch.setattr(local_wp2, "FRONTEND", tmp_path / "frontend")
    runtime = tmp_path / ".local" / "demo"
    for directory in ("logs", "tmp"):
        (runtime / directory).mkdir(parents=True)
    for path in (
        tmp_path
        / ".venv_test"
        / ("Scripts/python.exe" if os.name == "nt" else "bin/python"),
        tmp_path
        / "frontend"
        / "node_modules"
        / "react-scripts"
        / "scripts"
        / "start.js",
    ):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()
    monkeypatch.setattr(local_wp2, "_port_is_open", lambda _port: False)
    monkeypatch.setattr(local_wp2.shutil, "which", lambda name: name)
    monkeypatch.setattr(local_wp2, "prepare_runtime", Mock(return_value="demo-jwt"))
    for name in ("compose", "await_ready", "status", "stop_process"):
        monkeypatch.setattr(local_wp2, name, Mock())
    monkeypatch.setattr(local_wp2, "owned_process", lambda _record: Mock())
    from scripts import local_demo_seed

    monkeypatch.setattr(local_demo_seed, "seed_demo", Mock())
    launches = {}

    def launch(label, command, cwd, env, *, runtime):
        record = {"pid": len(launches) + 1, "created": 123.0, "command": command}
        launches[label] = (command, cwd, env, record, runtime)
        return record

    monkeypatch.setattr(local_wp2, "launch", launch)
    return tmp_path, runtime, launches


def test_demo_starts_owned_cra_with_explicit_node_and_isolated_proxy(
    demo_launcher, monkeypatch
):
    root, runtime, launches = demo_launcher
    monkeypatch.setenv("DMW_NODE", "portable-node24.exe")
    for name in (
        "REACT_APP_API_BASE",
        "REACT_APP_PRIVATE_SECRET",
        "VITE_API_BASE",
        "JWT_SECRET",
        "NODE_OPTIONS",
    ):
        monkeypatch.setenv(name, "inherited-secret")
    monkeypatch.setenv("SystemDrive", "Z:")
    local_wp2.start(local_wp2.DEMO_PROFILE)
    command, cwd, env, record, owned_runtime = launches["frontend"]
    assert command == [
        "portable-node24.exe",
        str(root / "scripts" / "local_wp2_frontend.cjs"),
    ]
    assert cwd == root / "frontend"
    assert owned_runtime == runtime
    assert env["HOST"] == "127.0.0.1"
    assert env["PORT"] == "3013"
    assert env["REACT_APP_API_BASE"] == "http://127.0.0.1:8013"
    assert env["BROWSER"] == "none"
    assert env["CI"] == "true"
    assert not any(key.startswith("VITE_") for key in env)
    assert {key.upper(): value for key, value in env.items()}["SYSTEMDRIVE"] == "Z:"
    assert "inherited-secret" not in env.values()
    assert not local_wp2.PROVIDER_VARIABLES.intersection(env)
    assert local_wp2.read_state(local_wp2.DEMO_PROFILE)["frontend"] == record
    local_wp2.await_ready.assert_any_call(
        "frontend", record, "http://127.0.0.1:3013", runtime=runtime
    )


@pytest.mark.parametrize(
    "profile",
    [
        None,
        local_wp2.DEMO_PROFILE,
        local_wp2.LauncherProfile("fixture", 8014, 3014, 27029, "dmw_fixture"),
    ],
)
def test_all_profiles_use_cra_and_their_own_ports(demo_launcher, monkeypatch, profile):
    root, _, _ = demo_launcher
    monkeypatch.delenv("DMW_NODE", raising=False)
    frontend, command = local_wp2.frontend_command(profile)
    assert frontend == root / "frontend"
    assert command == ["node", str(root / "scripts" / "local_wp2_frontend.cjs")]
    _, _, api, _, _, _, ports, _ = local_wp2.profile_values(profile)
    env = local_wp2.frontend_environment(profile)
    assert env["PORT"] == str(ports["frontend"])
    assert env["REACT_APP_API_BASE"] == api


@pytest.mark.parametrize("missing", ["node", "dependencies"])
def test_demo_rejects_missing_cra_prerequisites_before_starting_services(
    demo_launcher, monkeypatch, missing
):
    root, runtime, launches = demo_launcher
    if missing == "node":
        monkeypatch.setattr(local_wp2.shutil, "which", lambda _name: None)
    else:
        (root / "frontend/node_modules/react-scripts/scripts/start.js").unlink()
    with pytest.raises(RuntimeError, match="npm ci in frontend"):
        local_wp2.start(local_wp2.DEMO_PROFILE)
    assert not launches
    local_wp2.compose.assert_not_called()
    local_wp2.stop_process.assert_not_called()
    assert not (runtime / "state.json").exists()


@pytest.mark.parametrize(
    "name", [".env", ".env.local", ".env.development", ".env.development.local"]
)
def test_demo_refuses_frontend_dotenv_before_starting_services(demo_launcher, name):
    root, runtime, launches = demo_launcher
    (root / "frontend" / name).touch()
    with pytest.raises(RuntimeError, match="Frontend auto-loads"):
        local_wp2.start(local_wp2.DEMO_PROFILE)
    assert not launches
    local_wp2.compose.assert_not_called()
    local_wp2.prepare_runtime.assert_not_called()
    assert not (runtime / "state.json").exists()


@pytest.mark.parametrize("occupied_port", [8013, 3013])
def test_demo_port_conflict_never_stops_or_starts_services(
    demo_launcher, monkeypatch, occupied_port
):
    _, runtime, launches = demo_launcher
    monkeypatch.setattr(local_wp2, "_port_is_open", lambda port: port == occupied_port)
    with pytest.raises(RuntimeError, match="Ports already in use"):
        local_wp2.start(local_wp2.DEMO_PROFILE)
    assert not launches
    local_wp2.compose.assert_not_called()
    local_wp2.stop_process.assert_not_called()
    assert not (runtime / "state.json").exists()


def test_failed_demo_frontend_reaps_only_its_recorded_services(demo_launcher):
    _, _, launches = demo_launcher

    def ready(label, *_args, **_kwargs):
        if label == "frontend":
            raise RuntimeError("Frontend failed")

    local_wp2.await_ready.side_effect = ready
    with pytest.raises(RuntimeError, match="Frontend failed"):
        local_wp2.start(local_wp2.DEMO_PROFILE)
    assert [call.args[0] for call in local_wp2.stop_process.call_args_list] == [
        launches[label][3] for label in ("frontend", "worker", "backend")
    ]
    assert local_wp2.read_state(local_wp2.DEMO_PROFILE) == {}
    local_wp2.compose.assert_called_with(
        "stop", "mongo", profile=local_wp2.DEMO_PROFILE
    )


def test_demo_upload_sends_json_file_matching_existing_import_contract():
    import asyncio
    import httpx
    from starlette.requests import Request
    from scripts.local_demo_seed import import_corpus
    from datamodel_workflow.corpus.imports.inputs import (
        ImportLimits,
        ImportRecipe,
        parse_import_bytes,
    )

    async def decode_upload(request):
        async def receive():
            return {"type": "http.request", "body": request.content, "more_body": False}

        incoming = Request(
            {
                "type": "http",
                "method": "POST",
                "path": request.url.path,
                "headers": [(key.lower(), value) for key, value in request.headers.raw],
            },
            receive,
        )
        async with incoming.form() as fields:
            assert fields["file"].content_type == "application/json"
            recipe = ImportRecipe.model_validate_json(fields["recipe"])
            parsed = parse_import_bytes(
                await fields["file"].read(), recipe, ImportLimits()
            )
            assert len(parsed.records) == 6
            identities = [row.document_id for row in parsed.records]
            assert identities == sorted(identities)
            assert next(
                row for row in parsed.records if row.document_id == "demo/petition-1"
            ).sections == (
                "[Fictional example] In 1452 Petcr petitioned.",
                "He asked permission to study in another town.",
            )

    def respond(request):
        if request.url.path.endswith("/upload"):
            asyncio.run(decode_upload(request))
            return httpx.Response(
                201, json={"import_id": "uploaded", "preview_sha256": "a" * 64}
            )
        assert request.url.path == "/api/corpus/imports/uploaded/activate"
        return httpx.Response(200, json={"state": "activated"})

    with httpx.Client(
        base_url="http://127.0.0.1", transport=httpx.MockTransport(respond)
    ) as client:
        corpus = import_corpus(
            client, Path(__file__).resolve().parents[1] / "fixtures" / "corpus"
        )
    assert len(corpus) == 6


def test_demo_http_error_keeps_public_code_and_omits_private_inputs():
    import httpx
    from scripts.local_demo_seed import request

    def respond(_request):
        return httpx.Response(
            422,
            json={
                "detail": {
                    "code": "corpus.import.json_records",
                    "message": "Expected a JSON list",
                    "input": "private corpus",
                    "token": "private-key",
                }
            },
        )

    with (
        httpx.Client(
            base_url="http://127.0.0.1", transport=httpx.MockTransport(respond)
        ) as client,
        pytest.raises(RuntimeError) as failure,
    ):
        request(client, "POST", "/api/corpus/imports/upload")
    assert "corpus.import.json_records" in str(failure.value)
    assert "Expected a JSON list" in str(failure.value)
    assert "private" not in str(failure.value)


@pytest.mark.parametrize(
    "scenario",
    [
        "designer-edited",
        "initial-valid",
        "initial-invalid",
        "missing-history",
        "partial",
    ],
)
def test_demo_restart_verifies_unfinished_seed_and_preserves_designer_edits(
    monkeypatch, tmp_path, scenario
):
    import httpx
    from scripts import local_demo_seed
    from datamodel_workflow.runtime import (
        demo,
    )  # Load provider imports before replacing the test client.

    assert demo.DEMO_LOGIN == "demo"
    from datamodel_workflow.runtime.demo_sources.git import initialized_demo_commit

    demo.prepare_demo_sources(tmp_path / "source")
    fixture_head = initialized_demo_commit(
        tmp_path / "source", repository=demo.REPOSITORY
    )
    completion = tmp_path / "seed-state.json"
    if scenario == "designer-edited":
        completion.write_text('{"seed_version": 1}', encoding="utf-8")
    expected = {
        "demo-annotation-review": "paused",
        "demo-annotation-accepted": "complete",
        "demo-model-review": "paused",
        "demo-checks-rejected": "invalid",
        "demo-continued": "complete",
        "demo-sent-to-design": "draft",
    }
    calls = []

    def respond(request):
        path = request.url.path
        calls.append(path)
        if path == "/auth/login":
            return httpx.Response(200, json={"access_token": "fake-token"})
        if path == "/auth/me":
            return httpx.Response(200, json={"id": "fake-user"})
        if path == "/api/projects/fictional-demo/branches/import":
            assert json.loads(request.content) == {
                "branch_id": "main",
                "name": "Main",
                "operation_id": "demo-main-registration-v1",
                "expected_head_sha": fixture_head,
            }
            return httpx.Response(200, json={"registered_head_sha": fixture_head})
        if path == "/api/threads":
            identities = list(expected)[:1] if scenario == "partial" else expected
            return httpx.Response(
                200, json=[{"_id": identity} for identity in identities]
            )
        if path == "/api/thread-batches/demo-mixed-batch":
            statuses = (
                ["accepted"] * 3
                if scenario == "designer-edited"
                else ["accepted", "needs_review", "needs_input"]
            )
            return httpx.Response(
                200, json={"items": [{"status": status} for status in statuses]}
            )
        identity = path.rsplit("/", 1)[-1]
        status = "complete" if scenario == "designer-edited" else expected[identity]
        if scenario == "initial-invalid" and identity == "demo-model-review":
            status = "invalid"
        history = (
            [] if scenario == "missing-history" else [{"body": {"type": "continued"}}]
        )
        return httpx.Response(200, json={"status": status, "items": history})

    client = httpx.Client(
        base_url="http://127.0.0.1", transport=httpx.MockTransport(respond)
    )
    monkeypatch.setattr(local_demo_seed.httpx, "Client", lambda **_kwargs: client)
    process = Mock()
    monkeypatch.setattr(local_demo_seed.subprocess, "run", process)
    monkeypatch.setattr(
        "datamodel_workflow.runtime.demo_sources.git.initialized_demo_commit",
        lambda _root, *, repository: fixture_head,
    )
    arguments = {
        "python": Path("python.exe"),
        "env": {"DMW_DEMO_ROOT": str(tmp_path / "source")},
        "runtime": tmp_path,
        "verify_only": True,
    }
    if scenario in {"designer-edited", "initial-valid"}:
        local_demo_seed.seed_demo("http://127.0.0.1", **arguments)
        assert completion.is_file()
        assert len([path for path in calls if path.startswith("/api/runs/")]) >= 6
        assert calls.index(
            "/api/projects/fictional-demo/branches/import"
        ) < calls.index("/api/threads")
    else:
        with pytest.raises(RuntimeError):
            local_demo_seed.seed_demo("http://127.0.0.1", **arguments)
        assert not completion.exists()
    assert (
        process.call_count == 1
    )  # Auth bootstrap only; never run a worker on restart.
