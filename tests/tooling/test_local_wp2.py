"""The local launcher must not reuse other instances' credentials or processes."""

import hashlib
import base64
import json
import os
import subprocess
from pathlib import Path
from unittest.mock import Mock

import psutil
import pytest

from scripts import local_wp2, verify_wp2_local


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
        json.dumps({"env_file": str(source.resolve())}), encoding="utf-8",
    )
    backend = local_wp2.child_environment("isolated-jwt")
    frontend = local_wp2.frontend_environment()
    assert backend["OPENAI_API_KEY"] == "local-test-key"
    assert backend["GOOGLE_API_KEY"] == "local-google-key"
    assert backend["DEFAULT_ONTOLOGY_PROVIDER"] == "google"
    assert backend["DEFAULT_ONTOLOGY_MODEL_NAME"] == "shared-id"
    assert backend["MONGO_URI"] == local_wp2.LOCAL_MONGO_URI
    assert backend["JWT_SECRET"] == "isolated-jwt"
    assert "GITHUB_APP_PRIVATE_KEY" not in backend
    assert backend["HAIU_STORAGE"] != "forbidden"
    assert not local_wp2.PROVIDER_VARIABLES.intersection(frontend)


def test_local_connection_master_persists_without_reaching_frontend(monkeypatch, tmp_path):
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


def test_opt_in_provider_profile_can_supply_existing_connection_master(monkeypatch, tmp_path):
    runtime = tmp_path / "wp2"
    runtime.mkdir()
    monkeypatch.setattr(local_wp2, "RUNTIME", runtime)
    keyring = json.dumps({"active": "v1", "keys": {
        "v1": base64.b64encode(b"a" * 32).decode(),
    }})
    source = tmp_path / "provider.env"
    source.write_text(f"DMW_CONNECTION_KEYRING='{keyring}'\n", encoding="utf-8")
    (runtime / "provider-source.json").write_text(
        json.dumps({"env_file": str(source.resolve())}), encoding="utf-8",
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
        json.dumps({"env_file": str(source.resolve())}), encoding="utf-8",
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


def test_github_app_profile_resolves_relative_private_key_from_env_file(monkeypatch, tmp_path):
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
        json.dumps({"env_file": str(source.resolve())}), encoding="utf-8",
    )

    backend = local_wp2.child_environment("local-jwt")
    assert backend["GITHUB_APP_PRIVATE_KEY_PATH"] == str(key.resolve())
    assert "GITHUB_APP_PRIVATE_KEY_PATH" not in local_wp2.frontend_environment()


@pytest.mark.parametrize("profile", [
    [], {"env_file": 123}, {"env_file": ""},
    {"env_file": "relative.env"},
    {"env_file": "C:/missing.env", "MONGO_URI": "mongodb://not-local"},
])
def test_github_app_profile_rejects_bad_schema(monkeypatch, tmp_path, profile):
    runtime = tmp_path / "wp2"
    runtime.mkdir()
    monkeypatch.setattr(local_wp2, "RUNTIME", runtime)
    (runtime / "github-source.json").write_text(json.dumps(profile), encoding="utf-8")
    with pytest.raises(ValueError, match="GitHub App"):
        local_wp2.child_environment("local-jwt")


@pytest.mark.parametrize("body, error", [
    ("GITHUB_APP_ID=app-123\nGITHUB_APP_PRIVATE_KEY=test-key\n", "requires app ID"),
    ("GITHUB_APP_INSTALLATION_ID=installation-456\nGITHUB_APP_PRIVATE_KEY=test-key\n", "requires app ID"),
    ("GITHUB_APP_ID=app-123\nGITHUB_APP_INSTALLATION_ID=installation-456\n", "requires app ID"),
    ("GITHUB_APP_ID=app-123\nGITHUB_APP_PRIVATE_KEY_PATH=missing.pem\n", "private key path"),
])
def test_github_app_profile_requires_complete_existing_credentials(
    monkeypatch, tmp_path, body, error,
):
    runtime = tmp_path / "wp2"
    runtime.mkdir()
    monkeypatch.setattr(local_wp2, "RUNTIME", runtime)
    source = tmp_path / ".env"
    source.write_text(body, encoding="utf-8")
    (runtime / "github-source.json").write_text(
        json.dumps({"env_file": str(source.resolve())}), encoding="utf-8",
    )
    with pytest.raises(ValueError, match=error):
        local_wp2.child_environment("local-jwt")


@pytest.mark.parametrize("profile", [
    {"env_file": "relative.env"},
    {"env_file": "C:/missing.env", "mongo_uri": "mongodb://remote"},
])
def test_provider_profile_rejects_non_absolute_or_extra_configuration(monkeypatch, tmp_path, profile):
    runtime = tmp_path / "wp2"
    runtime.mkdir()
    monkeypatch.setattr(local_wp2, "RUNTIME", runtime)
    (runtime / "provider-source.json").write_text(json.dumps(profile), encoding="utf-8")
    with pytest.raises(ValueError):
        local_wp2.provider_profile_environment()


def test_retrieval_profile_is_opt_in_backend_only_and_does_not_copy_index(
    monkeypatch, tmp_path
):
    runtime = tmp_path / "wp2"
    runtime.mkdir()
    monkeypatch.setattr(local_wp2, "RUNTIME", runtime)
    source = tmp_path / "existing.index"
    source.write_bytes(b"fixture-index")
    monkeypatch.setenv("FAISS_INDEX_PATH", str(tmp_path / "inherited.index"))

    assert local_wp2.retrieval_profile_environment() == {}
    assert "FAISS_INDEX_PATH" not in local_wp2.child_environment("local-secret")
    (runtime / "retrieval-source.json").write_text(
        json.dumps({"faiss_index_path": str(source.resolve())}), encoding="utf-8"
    )

    backend = local_wp2.child_environment("local-secret")
    frontend = local_wp2.frontend_environment()
    assert backend["FAISS_INDEX_PATH"] == str(source.resolve())
    assert "FAISS_INDEX_PATH" not in frontend
    assert source.read_bytes() == b"fixture-index"
    assert not (runtime / "existing.index").exists()


@pytest.mark.parametrize("profile", [
    {"faiss_index_path": "relative.index"},
    {"faiss_index_path": ""},
    {"faiss_index_path": None},
    {"faiss_index_path": 42},
    {"faiss_index_path": "C:/missing.index"},
    {"faiss_index_path": "C:/missing.index", "mongo_uri": "mongodb://remote"},
])
def test_retrieval_profile_rejects_invalid_or_extra_configuration(
    monkeypatch, tmp_path, profile
):
    runtime = tmp_path / "wp2"
    runtime.mkdir()
    monkeypatch.setattr(local_wp2, "RUNTIME", runtime)
    (runtime / "retrieval-source.json").write_text(json.dumps(profile), encoding="utf-8")
    with pytest.raises(ValueError, match="Retrieval profile|FAISS index path"):
        local_wp2.child_environment("local-secret")


def test_corpus_source_profile_forwards_only_installed_backend_reference(
    monkeypatch, tmp_path
):
    runtime = tmp_path / "wp2"
    runtime.mkdir()
    monkeypatch.setattr(local_wp2, "RUNTIME", runtime)
    source = tmp_path / "source.env"
    source.write_text(
        "MONGO_URI=mongodb://source.example/?token=literal$VALUE\n"
        "JWT_SECRET=unrelated\n", encoding="utf-8",
    )
    (runtime / "project.yaml").write_text(
        "project:\n  corpus_imports:\n    connections:\n"
        "    - uri_env: CORPUS_SOURCE_RG_URI\n", encoding="utf-8",
    )
    assert local_wp2.corpus_source_profile_environment() == {}
    (runtime / "corpus-source.json").write_text(json.dumps({
        "env_file": str(source.resolve()),
        "variables": {"CORPUS_SOURCE_RG_URI": "MONGO_URI"},
    }), encoding="utf-8")
    backend = local_wp2.child_environment("local-secret")
    assert backend["CORPUS_SOURCE_RG_URI"] == "mongodb://source.example/?token=literal$VALUE"
    assert backend["MONGO_URI"] == local_wp2.LOCAL_MONGO_URI
    assert backend["MONGO_DB"] == local_wp2.LOCAL_MONGO_DB
    assert "CORPUS_SOURCE_RG_URI" not in local_wp2.frontend_environment()
    assert backend["JWT_SECRET"] == "local-secret"


@pytest.mark.parametrize("variables, error", [
    ({"MONGO_URI": "MONGO_URI"}, "variables must map"),
    ({"CORPUS_SOURCE_OTHER_URI": "MONGO_URI"}, "not installed"),
    ({"CORPUS_SOURCE_RG_URI": "ABSENT"}, "ABSENT is missing"),
])
def test_corpus_source_profile_rejects_override_uninstalled_and_missing(
    monkeypatch, tmp_path, variables, error
):
    runtime = tmp_path / "wp2"
    runtime.mkdir()
    monkeypatch.setattr(local_wp2, "RUNTIME", runtime)
    source = tmp_path / "source.env"
    source.write_text("MONGO_URI=mongodb://source\n", encoding="utf-8")
    (runtime / "project.yaml").write_text(
        "project:\n  corpus_imports:\n    connections:\n"
        "    - uri_env: CORPUS_SOURCE_RG_URI\n", encoding="utf-8",
    )
    (runtime / "corpus-source.json").write_text(json.dumps({
        "env_file": str(source.resolve()), "variables": variables,
    }), encoding="utf-8")
    with pytest.raises(ValueError, match=error) as caught:
        local_wp2.child_environment("local-secret")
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
        "HAIU_STORAGE",
        "OPA_RAG_ONTO_STORAGE",
        "RAGATHA_D_STORAGE",
        "APPDATA",
        "LOCALAPPDATA",
        "WIN_PD_OVERRIDE_APPDATA",
        "WIN_PD_OVERRIDE_LOCAL_APPDATA",
        "XDG_CONFIG_HOME",
        "XDG_CACHE_HOME",
        "HF_HOME",
        "TORCH_HOME",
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
):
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

    with pytest.raises(
        RuntimeError, match="requires GitHub CLI authentication"
    ) as error:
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

    with pytest.raises(RuntimeError, match="refusing to manage"):
        local_wp2.owned_process(record)
    with pytest.raises(RuntimeError, match="refusing to manage"):
        local_wp2.stop_process(record)
    process.terminate.assert_not_called()
    process.kill.assert_not_called()
    process.children.assert_not_called()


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

    with pytest.raises(RuntimeError, match="Ports already in use"):
        local_wp2.start()
    side_effect.assert_not_called()


@pytest.fixture
def source_payload():
    files = {}
    for name, directory in (("ttl_raw", "raw"), ("ttl_processed", "processed")):
        content = f"# {directory}: M\u00fcnchen \U0001f4dc\r\n"
        files[name] = {
            "path": f"files/{directory}/rg_ontology.ttl",
            "content": content,
            "ttl_sha256": hashlib.sha256(content.encode("utf-8")).hexdigest(),
        }
    return {
        "success": True,
        "files": files,
        "ontology_ref": {"ttl_sha256": files["ttl_processed"]["ttl_sha256"]},
    }


@pytest.mark.parametrize("missing", ["ttl_raw", "ttl_processed"])
def test_verification_does_not_accept_success_flag_with_missing_files(
    source_payload, missing
):
    source_payload["files"][missing] = None

    with pytest.raises(
        RuntimeError, match="success:true does not establish file availability"
    ):
        verify_wp2_local.source_hashes(source_payload)


def test_verification_rejects_changed_utf8_content_with_stale_hash(source_payload):
    source_payload["files"]["ttl_processed"]["content"] += "\u0301"

    with pytest.raises(RuntimeError, match="Exact UTF-8 hash mismatch"):
        verify_wp2_local.source_hashes(source_payload)


def test_verification_rejects_ontology_identity_for_different_content(source_payload):
    source_payload["ontology_ref"]["ttl_sha256"] = "0" * 64

    with pytest.raises(RuntimeError, match="Ontology identity differs"):
        verify_wp2_local.source_hashes(source_payload)
