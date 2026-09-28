"""Start, inspect and stop the isolated local application on this checkout.

Uses the real application and existing frontend. Its Mongo volume, settings,
secrets, caches and process records are separate from other development instances.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

import psutil
import yaml
from dotenv import dotenv_values

try:
    from .dev_server import FRONTEND, ROOT, _port_is_open
except ImportError:  # Direct script invocation.
    from dev_server import FRONTEND, ROOT, _port_is_open


RUNTIME = ROOT / ".local" / "wp2"
STATE = RUNTIME / "state.json"
API = "http://127.0.0.1:8012"
UI = "http://127.0.0.1:3012"
LOCAL_MONGO_URI = "mongodb://127.0.0.1:27027"
LOCAL_MONGO_DB = "dmw_refactor_wp2"
PORTS = {"backend": 8012, "frontend": 3012}
SERVICES = ("backend", "worker", "frontend")
PROJECT = "dmw-refactor-wp2"
SYSTEM_VARIABLES = {
    "PATH",
    "SYSTEMROOT",
    "WINDIR",
    "COMSPEC",
    "TEMP",
    "TMP",
    "TMPDIR",
    "PATHEXT",
    "SYSTEMDRIVE",
    "LANG",
    "LC_ALL",
}
PROVIDER_VARIABLES = frozenset({
    "OPENAI_API_KEY", "GOOGLE_API_KEY", "GEMINI_API_KEY", "ANTHROPIC_API_KEY",
    "KISSKI_API_KEY", "OPENAI_API_KEY_KISSKI", "KISSKI_BASE_URL",
    "OPENAI_BASE_URL_KISSKI", "DEFAULT_MODEL_NAME", "DEFAULT_MODEL_PROVIDER",
    "DEFAULT_ANNOTATION_MODEL_NAME", "DEFAULT_ANNOTATION_PROVIDER",
    "DEFAULT_ONTOLOGY_MODEL_NAME", "DEFAULT_ONTOLOGY_PROVIDER",
    "DMW_CONNECTION_KEYRING",
})
GITHUB_APP_VARIABLES = frozenset({
    "GITHUB_APP_ID", "GITHUB_APP_INSTALLATION_ID",
    "GITHUB_APP_PRIVATE_KEY", "GITHUB_APP_PRIVATE_KEY_PATH",
})
SOURCE_TARGET = re.compile(r"CORPUS_SOURCE_[A-Z0-9_]+\Z")
SOURCE_VARIABLE = re.compile(r"[A-Z][A-Z0-9_]*\Z")


@contextmanager
def command_lock(runtime: Path | None = None):
    """OS-owned lock releases automatically if the launcher exits unexpectedly."""
    runtime = RUNTIME if runtime is None else runtime
    descriptor = os.open(runtime / "launcher.lock", os.O_RDWR | os.O_CREAT, 0o600)
    with os.fdopen(descriptor, "r+b") as stream:
        if not stream.read(1):
            stream.write(b"\0")
            stream.flush()
        stream.seek(0)
        try:
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise RuntimeError(
                "Another command for this local instance is running; wait for it to finish."
            ) from None
        yield


def read_state() -> dict:
    return json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}


def save_state(state: dict) -> None:
    temporary = STATE.with_suffix(".tmp")
    temporary.write_text(json.dumps(state, indent=2), encoding="utf-8")
    temporary.replace(STATE)


def process_record(process: psutil.Process) -> dict:
    return {
        "pid": process.pid,
        "created": process.create_time(),
        "command": process.cmdline(),
    }


def owned_process(record: dict) -> psutil.Process | None:
    """Never treat a reused PID or another command as a managed process."""
    try:
        process = psutil.Process(record["pid"])
        if process_record(process) != record:
            raise RuntimeError(
                f"PID {record['pid']} no longer identifies this instance; refusing to manage it."
            )
        return process
    except psutil.NoSuchProcess:
        return None


def compose(*arguments: str) -> subprocess.CompletedProcess:
    docker = shutil.which("docker")
    if not docker:
        raise RuntimeError(
            "Docker is unavailable. Start Docker Desktop and put docker on PATH."
        )
    endpoint = (
        os.environ.get("DOCKER_HOST") if not os.environ.get("DOCKER_CONTEXT") else None
    )
    if not endpoint:
        endpoint = subprocess.run(
            [docker, "context", "inspect", "--format", "{{.Endpoints.docker.Host}}"],
            capture_output=True,
            text=True,
            check=True,
            timeout=15,
        ).stdout.strip()
    if not endpoint.startswith(("npipe://", "unix://")):
        raise RuntimeError(
            "WP2 requires a local Docker socket. Select Docker Desktop's local context; remote/TCP endpoints are refused."
        )
    return subprocess.run(
        [
            docker,
            "compose",
            "--project-name",
            PROJECT,
            "--env-file",
            str(RUNTIME / "empty.env"),
            "--file",
            str(ROOT / "docker-compose.local-mongo.yml"),
            *arguments,
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
        timeout=90,
    )


def prepare_runtime() -> str:
    for directory in ("logs", "cache", "config", "haiu", "opa", "rag", "tmp"):
        (RUNTIME / directory).mkdir(parents=True, exist_ok=True)
    (RUNTIME / "empty.env").write_text("", encoding="utf-8")
    secret_path = RUNTIME / "jwt-secret.txt"
    if not secret_path.exists():
        with secret_path.open("x", encoding="utf-8") as stream:
            stream.write(secrets.token_urlsafe(48))
    secret = secret_path.read_text(encoding="utf-8").strip()
    if len(secret) < 32:
        raise RuntimeError(
            f"Invalid local JWT secret: {secret_path}; expected at least 32 characters."
        )
    profile = RUNTIME / "project.yaml"
    if not profile.exists():
        # Reuse the verified snapshot catalog; the viewer has no source inventory.
        sys.path.insert(0, str(ROOT))
        from src.datamodel_workflow.application_settings import (
            load_application_settings,
        )

        profile.write_text(
            yaml.safe_dump(
                load_application_settings(
                    overrides={"snapshot_catalog": json.loads((
                        ROOT / "docs" / "workpackage4" / "core-catalog.json"
                    ).read_text(encoding="utf-8"))},
                    config_files=[],
                ).model_dump(mode="json")
            ),
            encoding="utf-8",
        )
    return secret


def runtime_environment(runtime: Path | None = None) -> dict[str, str]:
    """OS necessities and isolated filesystem locations, without credentials."""
    runtime = RUNTIME if runtime is None else runtime
    env = {
        key: value
        for key, value in os.environ.items()
        if key.upper() in SYSTEM_VARIABLES
    }
    env.update(
        {
            "WIN_PD_OVERRIDE_APPDATA": str(runtime / "config"),
            "WIN_PD_OVERRIDE_LOCAL_APPDATA": str(runtime / "cache"),
            "APPDATA": str(runtime / "config"),
            "LOCALAPPDATA": str(runtime / "cache"),
            "XDG_CONFIG_HOME": str(runtime / "config"),
            "XDG_CACHE_HOME": str(runtime / "cache"),
            "TEMP": str(runtime / "tmp"),
            "TMP": str(runtime / "tmp"),
            "TMPDIR": str(runtime / "tmp"),
        }
    )
    return env


def _env_file_profile(name: str, label: str) -> tuple[Path, dict[str, str | None]] | None:
    """Read an opt-in env file without expanding values or inheriting process secrets."""
    profile_path = RUNTIME / name
    if not profile_path.exists():
        return None
    profile = json.loads(profile_path.read_text(encoding="utf-8"))
    if not isinstance(profile, dict) or set(profile) != {"env_file"}:
        raise ValueError(f"{label} profile must contain only an env_file path.")
    source_value = profile["env_file"]
    if not isinstance(source_value, str) or not source_value.strip():
        raise ValueError(f"{label} env_file must be an existing absolute file path.")
    source = Path(source_value)
    if not source.is_absolute() or not source.is_file():
        raise ValueError(f"{label} env_file must be an existing absolute file path.")
    return source, dotenv_values(source, interpolate=False)


def provider_profile_environment() -> dict[str, str]:
    """Read only allowlisted provider settings from an opt-in external env file."""
    loaded = _env_file_profile("provider-source.json", "Provider")
    if loaded is None:
        return {}
    _, values = loaded
    return {
        key: value for key, value in values.items()
        if key in PROVIDER_VARIABLES and isinstance(value, str) and value.strip()
    }


def github_app_profile_environment() -> dict[str, str]:
    """Opt in to the existing GitHub App writer identity for backend and worker."""
    loaded = _env_file_profile("github-source.json", "GitHub App")
    if loaded is None:
        return {}
    source, values = loaded
    selected = {
        key: value for key, value in values.items()
        if key in GITHUB_APP_VARIABLES and isinstance(value, str) and value.strip()
    }
    key_path = selected.get("GITHUB_APP_PRIVATE_KEY_PATH")
    if key_path:
        resolved = Path(key_path)
        if not resolved.is_absolute():
            resolved = source.parent / resolved
        resolved = resolved.resolve()
        if not resolved.is_file():
            raise ValueError("GitHub App private key path must be an existing file.")
        selected["GITHUB_APP_PRIVATE_KEY_PATH"] = str(resolved)
    if (not selected.get("GITHUB_APP_ID")
            or not selected.get("GITHUB_APP_INSTALLATION_ID")
            or not (selected.get("GITHUB_APP_PRIVATE_KEY") or key_path)):
        raise ValueError("GitHub App env_file requires app ID, installation ID, and a private key or key path.")
    return selected


def local_connection_keyring(runtime: Path | None = None) -> str:
    """Keep one local encryption master across backend and worker restarts."""
    runtime = RUNTIME if runtime is None else runtime
    path = runtime / "connection-keyring.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        keyring = {"active": "local-v1", "keys": {
            "local-v1": base64.b64encode(secrets.token_bytes(32)).decode("ascii"),
        }}
        with path.open("x", encoding="utf-8") as stream:
            os.chmod(path, 0o600)
            stream.write(json.dumps(keyring))
    return path.read_text(encoding="utf-8")


def retrieval_profile_environment() -> dict[str, str]:
    """Expose one existing, read-only FAISS source to the backend on request."""
    profile_path = RUNTIME / "retrieval-source.json"
    if not profile_path.exists():
        return {}
    profile = json.loads(profile_path.read_text(encoding="utf-8"))
    if not isinstance(profile, dict) or set(profile) != {"faiss_index_path"}:
        raise ValueError("Retrieval profile must contain only faiss_index_path.")
    source_value = profile["faiss_index_path"]
    if not isinstance(source_value, str) or not source_value.strip():
        raise ValueError("FAISS index path must be an existing absolute file path.")
    source = Path(source_value)
    if not source.is_absolute() or not source.is_file():
        raise ValueError("FAISS index path must be an existing absolute file path.")
    return {"FAISS_INDEX_PATH": str(source)}


def corpus_source_profile_environment() -> dict[str, str]:
    """Forward only installed source URI references from an opt-in env file."""
    profile_path = RUNTIME / "corpus-source.json"
    if not profile_path.exists():
        return {}
    profile = json.loads(profile_path.read_text(encoding="utf-8"))
    if not isinstance(profile, dict) or set(profile) != {"env_file", "variables"}:
        raise ValueError("Corpus source profile requires env_file and variables only.")
    source_value = profile["env_file"]
    if not isinstance(source_value, str):
        raise TypeError("Corpus source env_file must be an existing absolute file path.")
    source = Path(source_value)
    variables = profile["variables"]
    if not source.is_absolute() or not source.is_file():
        raise ValueError("Corpus source env_file must be an existing absolute file path.")
    if (not isinstance(variables, dict) or not variables or len(variables) > 20
            or any(not isinstance(target, str) or not SOURCE_TARGET.fullmatch(target)
                   or not isinstance(name, str) or not SOURCE_VARIABLE.fullmatch(name)
                   for target, name in variables.items())):
        raise ValueError("Corpus source variables must map installed source names to env names.")
    project_path = RUNTIME / "project.yaml"
    if not project_path.is_file():
        raise ValueError("Corpus source profile requires a local project configuration.")
    project = yaml.safe_load(project_path.read_text(encoding="utf-8"))
    if not isinstance(project, dict) or not isinstance(project.get("project"), dict):
        raise TypeError("Corpus source project configuration is invalid.")
    imports = project["project"].get("corpus_imports", {})
    connections = imports.get("connections", []) if isinstance(imports, dict) else []
    if not isinstance(connections, list):
        raise TypeError("Corpus source connections are invalid.")
    installed = {
        connection.get("uri_env") for connection in connections
        if isinstance(connection, dict) and isinstance(connection.get("uri_env"), str)
    }
    if not set(variables).issubset(installed):
        raise ValueError("Corpus source profile target is not installed in project configuration.")
    source_values = dotenv_values(source, interpolate=False)
    result: dict[str, str] = {}
    for target, name in variables.items():
        value = source_values.get(name)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"Corpus source env variable {name} is missing or empty.")
        result[target] = value
    return result


def github_read_token() -> str:
    """Capture the user's existing CLI credential in memory, never in logs/state."""
    github_cli = shutil.which("gh")
    if not github_cli and Path("C:/Program Files/GitHub CLI/gh.exe").is_file():
        github_cli = "C:/Program Files/GitHub CLI/gh.exe"
    if github_cli:
        result = subprocess.run(
            [github_cli, "auth", "token", "--hostname", "github.com"],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            check=False,
            timeout=20,
        )
        token = result.stdout.strip()
        if (
            result.returncode == 0
            and token
            and not any(character.isspace() for character in token)
        ):
            return token
    raise RuntimeError(
        "Reading the private ontology repository requires GitHub CLI authentication. Run gh auth login --hostname github.com, then start again."
    )


def child_environment(secret: str) -> dict[str, str]:
    """Backend configuration; the read token is added only by the launcher."""
    env = runtime_environment()
    env.update(
        {
            "PYTHON_DOTENV_DISABLED": "1",
            "PYTHONUTF8": "1",
            "PYTHONUNBUFFERED": "1",
            "PYTHONNOUSERSITE": "1",
            "DMW_PROJECT_CONFIG": str(RUNTIME / "project.yaml"),
            "MONGO_URI": LOCAL_MONGO_URI,
            "MONGO_DB": LOCAL_MONGO_DB,
            "JWT_SECRET": secret,
            "JWT_ISSUER": "dmw-refactor-wp2",
            "COOKIE_DOMAIN": "",
            "COOKIE_SECURE": "false",
            "COOKIE_SAMESITE": "lax",
            "SEND_EMAILS": "false",
            "FRONTEND_ORIGIN": UI,
            "ALLOWED_ORIGINS": UI,
            "GITHUB_PUBLIC_READS": "true",
            "HAIU_STORAGE": str(RUNTIME / "haiu"),
            "OPA_RAG_ONTO_STORAGE": str(RUNTIME / "opa"),
            "RAGATHA_D_STORAGE": str(RUNTIME / "rag"),
            "HF_HOME": str(RUNTIME / "cache" / "huggingface"),
            "TORCH_HOME": str(RUNTIME / "cache" / "torch"),
            "BACKGROUND_WORKER_PROCESSES": "1",
            "UVICORN_WORKERS": "1",
        }
    )
    env.update(provider_profile_environment())
    env.update(github_app_profile_environment())
    if "DMW_CONNECTION_KEYRING" not in env:
        env["DMW_CONNECTION_KEYRING"] = local_connection_keyring()
    env.update(retrieval_profile_environment())
    env.update(corpus_source_profile_environment())
    return env


def frontend_environment() -> dict[str, str]:
    """CRA receives no database, JWT, GitHub or model-provider configuration."""
    env = runtime_environment()
    env.update(
        {
            "HOST": "127.0.0.1",
            "PORT": "3012",
            "BROWSER": "none",
            "REACT_APP_API_BASE": API,
            "WDS_SOCKET_HOST": "127.0.0.1",
            "CI": "true",
        }
    )
    return env


def launch(
    label: str, command: list[str], cwd: Path, env: dict[str, str],
    *, runtime: Path | None = None,
) -> dict:
    runtime = RUNTIME if runtime is None else runtime
    options = (
        {
            "creationflags": subprocess.CREATE_NO_WINDOW
            | subprocess.CREATE_NEW_PROCESS_GROUP
        }
        if os.name == "nt"
        else {"start_new_session": True}
    )
    with (
        (runtime / "logs" / f"{label}.out.log").open("a", encoding="utf-8") as stdout,
        (runtime / "logs" / f"{label}.err.log").open("a", encoding="utf-8") as stderr,
    ):
        child = subprocess.Popen(
            command,
            cwd=cwd,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=stdout,
            stderr=stderr,
            **options,
        )
    return process_record(psutil.Process(child.pid))


def await_ready(
    label: str, record: dict, url: str, seconds: int = 150,
    *, runtime: Path | None = None,
) -> None:
    runtime = RUNTIME if runtime is None else runtime
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if owned_process(record) is None:
            break
        try:
            with urlopen(url, timeout=2) as response:
                if response.status == 200:
                    return
        except (URLError, TimeoutError, OSError):
            pass
        time.sleep(1)
    raise RuntimeError(
        f"{label} did not become ready. See {runtime / 'logs' / (label + '.err.log')} and its .out.log."
    )


def stop_process(record: dict) -> None:
    parent = owned_process(record)
    if parent is None:
        return
    # Capture descendants only after verifying the parent; recheck identity before
    # every signal, including the timeout escalation, to guard against PID reuse.
    records = [process_record(child) for child in parent.children(recursive=True)] + [
        record
    ]
    waiting = []
    for item in reversed(records):
        process = owned_process(item)
        if process is not None:
            process.terminate()
            waiting.append(process)
    _, alive = psutil.wait_procs(waiting, timeout=8)
    alive_pids = {process.pid for process in alive}
    for item in records:
        if item["pid"] in alive_pids and (process := owned_process(item)) is not None:
            process.kill()


def status() -> None:
    state = read_state()
    for label in SERVICES:
        record = state.get(label)
        running = record is not None and owned_process(record) is not None
        detail = ""
        if port := PORTS.get(label):
            detail = f"; port {port}: {'listening' if _port_is_open(port) else 'closed'}"
        print(f"{label}: {'running' if running else 'stopped'}{detail}")
    if (RUNTIME / "empty.env").exists():
        print(compose("ps", "--all").stdout.strip())
    print(f"Frontend: {UI}\nAPI: {API}\nLogs: {RUNTIME / 'logs'}")


def start() -> None:
    state = read_state()
    running = [
        label
        for label in SERVICES
        if state.get(label) and owned_process(state[label]) is not None
    ]
    if len(running) == len(SERVICES):
        status()
        return
    if running:
        raise RuntimeError(
            "Only part of this instance is running. Run stop, then start."
        )
    # Refuse conflicts before starting Mongo or either application process.
    occupied = [str(port) for port in PORTS.values() if _port_is_open(port)]
    if occupied:
        raise RuntimeError(
            f"Ports already in use: {', '.join(occupied)}. No existing process was stopped."
        )
    python = (
        ROOT / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    )
    node = shutil.which("node")
    frontend_script = (
        FRONTEND / "node_modules" / "react-scripts" / "scripts" / "start.js"
    )
    if not python.is_file() or not node or not frontend_script.is_file():
        raise RuntimeError(
            "Install dependencies first: uv sync --frozen --group local; then npm ci in frontend."
        )
    # CRA discovers private dotenv files independently of python-dotenv.
    for name in (".env", ".env.local", ".env.development", ".env.development.local"):
        if (FRONTEND / name).exists():
            raise RuntimeError(
                f"Frontend auto-loads {name}; remove it from this isolated checkout before starting."
            )
    read_token = github_read_token()
    env = child_environment(prepare_runtime())
    env["GITHUB_READ_TOKEN"] = read_token
    state = {}
    save_state(state)
    try:
        compose(
            "up",
            "--detach",
            "--wait",
            "--wait-timeout",
            "45",
            "--pull",
            "never",
            "mongo",
        )
        state["backend"] = launch(
            "backend",
            [
                str(python),
                "-m",
                "uvicorn",
                "src.datamodel_workflow.app:app",
                "--host",
                "127.0.0.1",
                "--port",
                "8012",
            ],
            ROOT,
            env,
        )
        save_state(state)
        await_ready("backend", state["backend"], API + "/openapi.json")
        state["worker"] = launch(
            "worker",
            [str(python), "-m", "src.datamodel_workflow.worker",
             "--lock-file", str(RUNTIME / "worker.lock")],
            ROOT,
            env,
        )
        save_state(state)
        state["frontend"] = launch(
            "frontend",
            [node, str(ROOT / "scripts" / "local_wp2_frontend.cjs")],
            FRONTEND,
            frontend_environment(),
        )
        save_state(state)
        await_ready("frontend", state["frontend"], UI)
        if owned_process(state["worker"]) is None:
            raise RuntimeError(f"Worker exited. See {RUNTIME / 'logs' / 'worker.err.log'}.")
    except BaseException:
        for label in reversed(SERVICES):
            if record := state.get(label):
                stop_process(record)
        save_state({})
        compose("stop", "mongo")
        raise
    status()


def stop() -> None:
    state = read_state()
    # Validate all saved identities before stopping anything.
    for record in state.values():
        owned_process(record)
    for label in reversed(SERVICES):
        if record := state.get(label):
            stop_process(record)
    if (RUNTIME / "empty.env").exists():
        compose("stop", "mongo")
        save_state({})
    print(
        "WP2 services stopped. Local accounts, database volume and settings are preserved."
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("start", "stop", "status"))
    arguments = parser.parse_args()
    RUNTIME.mkdir(parents=True, exist_ok=True)
    try:
        with command_lock():
            {"start": start, "stop": stop, "status": status}[arguments.command]()
        return 0
    except (
        RuntimeError,
        OSError,
        ValueError,
        psutil.Error,
        subprocess.SubprocessError,
    ) as error:
        print(f"Local WP2 setup: {error}", file=sys.stderr)
        if isinstance(error, subprocess.CalledProcessError):
            print(error.stderr.strip(), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
