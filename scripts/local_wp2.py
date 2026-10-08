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
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import Any
from urllib.error import URLError
from urllib.request import urlopen

import psutil
import yaml
from dotenv import dotenv_values

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.dev_server import FRONTEND, ROOT as ROOT, _port_is_open


RUNTIME = ROOT / ".local" / "wp2"
STATE = RUNTIME / "state.json"
API = "http://127.0.0.1:8012"
UI = "http://127.0.0.1:3012"
LOCAL_MONGO_URI = "mongodb://127.0.0.1:27027"
LOCAL_MONGO_DB = "dmw_refactor_wp2"
PORTS = {"backend": 8012, "frontend": 3012}
SERVICES = ("backend", "worker", "frontend")
PROJECT = "dmw-refactor-wp2"


@dataclass(frozen=True)
class LauncherProfile:
    name: str
    backend_port: int
    frontend_port: int
    mongo_port: int
    database: str


DEMO_PROFILE = LauncherProfile("demo", 8013, 3013, 27028, "dmw_demo_disposable")


def profile_values(
    profile: LauncherProfile | None,
) -> tuple[Path, Path, str, str, str, str, dict[str, int], str]:
    if profile is None:
        return RUNTIME, STATE, API, UI, LOCAL_MONGO_URI, LOCAL_MONGO_DB, PORTS, PROJECT
    runtime = ROOT / ".local" / profile.name
    return (
        runtime,
        runtime / "state.json",
        f"http://127.0.0.1:{profile.backend_port}",
        f"http://127.0.0.1:{profile.frontend_port}",
        f"mongodb://127.0.0.1:{profile.mongo_port}",
        profile.database,
        {"backend": profile.backend_port, "frontend": profile.frontend_port},
        f"dmw-refactor-{profile.name}",
    )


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
    "PROCESSOR_ARCHITECTURE",
    "LANG",
    "LC_ALL",
}
PROVIDER_VARIABLES = frozenset(
    {
        "OPENAI_API_KEY",
        "GOOGLE_API_KEY",
        "GEMINI_API_KEY",
        "ANTHROPIC_API_KEY",
        "KISSKI_API_KEY",
        "OPENAI_API_KEY_KISSKI",
        "KISSKI_BASE_URL",
        "OPENAI_BASE_URL_KISSKI",
        "DMW_CONNECTION_KEYRING",
    }
)
GITHUB_APP_VARIABLES = frozenset(
    {
        "GITHUB_APP_ID",
        "GITHUB_APP_INSTALLATION_ID",
        "GITHUB_APP_PRIVATE_KEY",
        "GITHUB_APP_PRIVATE_KEY_PATH",
    }
)
SOURCE_TARGET = re.compile(r"CORPUS_SOURCE_[A-Z0-9_]+\Z")
SOURCE_VARIABLE = re.compile(r"[A-Z][A-Z0-9_]*\Z")


@contextmanager
def command_lock(runtime: Path | None = None) -> Iterator[None]:
    """OS-owned lock releases automatically if the launcher exits unexpectedly."""
    runtime = RUNTIME if runtime is None else runtime
    descriptor = os.open(runtime / "launcher.lock", os.O_RDWR | os.O_CREAT, 0o600)
    with os.fdopen(descriptor, "r+b") as stream:
        if not stream.read(1):
            stream.write(b"\0")
            stream.flush()
        stream.seek(0)
        try:
            if sys.platform == "win32":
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


def read_state(profile: LauncherProfile | None = None) -> dict[str, Any]:
    _, STATE, _, _, _, _, _, _ = profile_values(profile)
    value: dict[str, Any] = (
        json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}
    )
    return value


def save_state(
    state: dict[str, Any], *, profile: LauncherProfile | None = None
) -> None:
    _, STATE, _, _, _, _, _, _ = profile_values(profile)
    temporary = STATE.with_suffix(".tmp")
    temporary.write_text(json.dumps(state, indent=2), encoding="utf-8")
    temporary.replace(STATE)


def process_record(process: psutil.Process) -> dict[str, Any]:
    return {
        "pid": process.pid,
        "created": process.create_time(),
        "command": process.cmdline(),
    }


def owned_process(record: dict[str, Any]) -> psutil.Process | None:
    """Never treat a reused PID or another command as a managed process."""
    try:
        process = psutil.Process(record["pid"])
        # Reject reused PIDs before inspecting any unrelated command line.
        if (
            process.create_time() != record["created"]
            or process.cmdline() != record["command"]
        ):
            raise RuntimeError(
                f"PID {record['pid']} no longer identifies this instance; refusing to manage it."
            )
        return process
    except psutil.NoSuchProcess:
        return None


def compose(
    *arguments: str, profile: LauncherProfile | None = None
) -> subprocess.CompletedProcess[str]:
    RUNTIME, _, _, _, _, _, _, PROJECT = profile_values(profile)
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
        env={
            **runtime_environment(RUNTIME),
            **{
                name: os.environ[name]
                for name in (
                    "USERPROFILE",
                    "PROGRAMFILES",
                    "PROGRAMFILES(X86)",
                    "PROGRAMDATA",
                    "DOCKER_CONFIG",
                )
                if name in os.environ
            },
            "DMW_LOCAL_MONGO_PORT": str(profile.mongo_port if profile else 27027),
            "DOCKER_HOST": endpoint,
        },
        capture_output=True,
        text=True,
        check=True,
        timeout=90,
    )


def prepare_runtime(profile: LauncherProfile | None = None) -> str:
    RUNTIME, _, _, _, _, _, _, _ = profile_values(profile)
    DEMO = profile == DEMO_PROFILE
    for directory in ("logs", "cache", "config", "tmp"):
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
    if DEMO:
        sys.path.insert(0, str(ROOT / "src"))
        from datamodel_workflow.runtime.demo import write_demo_settings

        write_demo_settings(RUNTIME / "project.yaml")
        return secret
    profile_path = RUNTIME / "project.yaml"
    if not profile_path.exists():
        # Reuse the verified snapshot catalog; the viewer has no source inventory.
        sys.path.insert(0, str(ROOT / "src"))
        from datamodel_workflow.runtime.settings.application import (
            load_application_settings,
        )

        profile_path.write_text(
            yaml.safe_dump(
                load_application_settings(
                    overrides={
                        "project": {
                            "corpus_presentation": {
                                "default_locale": "de",
                                "locales": {
                                    "en": {
                                        "corpus_name": "Repertorium Germanicum",
                                        "document_singular": "Regest",
                                        "document_plural": "Regests",
                                        "sections": {
                                            "first": "Header",
                                            "following": "Subentry",
                                        },
                                    },
                                    "de": {
                                        "corpus_name": "Repertorium Germanicum",
                                        "document_singular": "Petentenvita",
                                        "document_plural": "Petentenviten",
                                        "sections": {
                                            "first": "Kopfzeile",
                                            "following": "Untereintrag",
                                        },
                                    },
                                },
                            }
                        },
                        "snapshot_catalog": json.loads(
                            (
                                ROOT
                                / "tests"
                                / "fixtures"
                                / "knowledge"
                                / "core-catalog.json"
                            ).read_text(encoding="utf-8")
                        ),
                    },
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


def _env_file_profile(
    name: str, label: str
) -> tuple[Path, dict[str, str | None]] | None:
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
        key: value
        for key, value in values.items()
        if key in PROVIDER_VARIABLES and isinstance(value, str) and value.strip()
    }


def github_app_profile_environment() -> dict[str, str]:
    """Opt in to the existing GitHub App writer identity for backend and worker."""
    loaded = _env_file_profile("github-source.json", "GitHub App")
    if loaded is None:
        return {}
    source, values = loaded
    selected = {
        key: value
        for key, value in values.items()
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
    if (
        not selected.get("GITHUB_APP_ID")
        or not selected.get("GITHUB_APP_INSTALLATION_ID")
        or not (selected.get("GITHUB_APP_PRIVATE_KEY") or key_path)
    ):
        raise ValueError(
            "GitHub App env_file requires app ID, installation ID, and a private key or key path."
        )
    return selected


def local_connection_keyring(runtime: Path | None = None) -> str:
    """Keep one local encryption master across backend and worker restarts."""
    runtime = RUNTIME if runtime is None else runtime
    path = runtime / "connection-keyring.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        keyring = {
            "active": "local-v1",
            "keys": {
                "local-v1": base64.b64encode(secrets.token_bytes(32)).decode("ascii"),
            },
        }
        with path.open("x", encoding="utf-8") as stream:
            os.chmod(path, 0o600)
            stream.write(json.dumps(keyring))
    return path.read_text(encoding="utf-8")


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
        raise TypeError(
            "Corpus source env_file must be an existing absolute file path."
        )
    source = Path(source_value)
    variables = profile["variables"]
    if not source.is_absolute() or not source.is_file():
        raise ValueError(
            "Corpus source env_file must be an existing absolute file path."
        )
    if (
        not isinstance(variables, dict)
        or not variables
        or len(variables) > 20
        or any(
            not isinstance(target, str)
            or not SOURCE_TARGET.fullmatch(target)
            or not isinstance(name, str)
            or not SOURCE_VARIABLE.fullmatch(name)
            for target, name in variables.items()
        )
    ):
        raise ValueError(
            "Corpus source variables must map installed source names to env names."
        )
    project_path = RUNTIME / "project.yaml"
    if not project_path.is_file():
        raise ValueError(
            "Corpus source profile requires a local project configuration."
        )
    project = yaml.safe_load(project_path.read_text(encoding="utf-8"))
    if not isinstance(project, dict) or not isinstance(project.get("project"), dict):
        raise TypeError("Corpus source project configuration is invalid.")
    imports = project["project"].get("corpus_imports", {})
    connections = imports.get("connections", []) if isinstance(imports, dict) else []
    if not isinstance(connections, list):
        raise TypeError("Corpus source connections are invalid.")
    installed = {
        connection.get("uri_env")
        for connection in connections
        if isinstance(connection, dict) and isinstance(connection.get("uri_env"), str)
    }
    if not set(variables).issubset(installed):
        raise ValueError(
            "Corpus source profile target is not installed in project configuration."
        )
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


def child_environment(
    secret: str, *, profile: LauncherProfile | None = None
) -> dict[str, str]:
    """Backend configuration; the read token is added only by the launcher."""
    RUNTIME, _, _, UI, LOCAL_MONGO_URI, LOCAL_MONGO_DB, _, PROJECT = profile_values(
        profile
    )
    DEMO = profile == DEMO_PROFILE
    env = runtime_environment(RUNTIME)
    env.update(
        {
            "PYTHON_DOTENV_DISABLED": "1",
            "PYTHONPATH": str(ROOT / "src"),
            "PYTHONUTF8": "1",
            "PYTHONUNBUFFERED": "1",
            "PYTHONNOUSERSITE": "1",
            "DMW_PROJECT_CONFIG": str(RUNTIME / "project.yaml"),
            "MONGO_URI": LOCAL_MONGO_URI,
            "MONGO_DB": LOCAL_MONGO_DB,
            "JWT_SECRET": secret,
            "JWT_ISSUER": PROJECT,
            "COOKIE_DOMAIN": "",
            "COOKIE_SECURE": "false",
            "COOKIE_SAMESITE": "lax",
            "SEND_EMAILS": "false",
            "FRONTEND_ORIGIN": UI,
            "ALLOWED_ORIGINS": UI,
            "GITHUB_PUBLIC_READS": "true",
            "UVICORN_WORKERS": "1",
        }
    )
    if DEMO:
        env["DMW_DEMO"] = "1"
        env["DMW_DEMO_ROOT"] = str(RUNTIME / "source")
        env["GITHUB_PUBLIC_READS"] = "false"
        source = ROOT / ".local" / "kisski.env"
        if source.is_file():
            values = dotenv_values(source, interpolate=False)
            for key in ("KISSKI_API_KEY", "OPENAI_API_KEY_KISSKI"):
                value = values.get(key)
                if isinstance(value, str) and value.strip():
                    env[key] = value
        env["DMW_CONNECTION_KEYRING"] = local_connection_keyring(RUNTIME)
        return env
    env.update(provider_profile_environment())
    env.update(github_app_profile_environment())
    if "DMW_CONNECTION_KEYRING" not in env:
        env["DMW_CONNECTION_KEYRING"] = local_connection_keyring(RUNTIME)
    env.update(corpus_source_profile_environment())
    return env


def frontend_environment(profile: LauncherProfile | None = None) -> dict[str, str]:
    """The frontend receives no database, JWT, GitHub or provider configuration."""
    from datamodel_workflow.projects.config import ProjectConfig

    RUNTIME, _, API, _, _, _, PORTS, _ = profile_values(profile)
    project_id = (
        "fictional-demo" if profile == DEMO_PROFILE else ProjectConfig().project_id
    )
    config_path = RUNTIME / "project.yaml"
    if config_path.is_file():
        config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
        project_id = config.get("project", {}).get("project_id", project_id)
    env = runtime_environment(RUNTIME)
    env.update(
        {
            "HOST": "127.0.0.1",
            "PORT": str(PORTS["frontend"]),
            "BROWSER": "none",
            "REACT_APP_API_BASE": API,
            "REACT_APP_PROJECT_ID": project_id,
            "WDS_SOCKET_HOST": "127.0.0.1",
            "CI": "true",
        }
    )
    return env


def frontend_command(profile: LauncherProfile | None = None) -> tuple[Path, list[str]]:
    """Resolve one managed frontend process before starting any services."""
    frontend = FRONTEND
    executable = os.environ.get("DMW_NODE", "").strip() or "node"
    node = shutil.which(executable)
    script = frontend / "node_modules" / "react-scripts" / "scripts" / "start.js"
    if not node or not script.is_file():
        raise RuntimeError(
            f"Install Node and frontend dependencies first: npm ci in {frontend.name}."
        )
    # CRA discovers private dotenv files independently of python-dotenv.
    for name in (".env", ".env.local", ".env.development", ".env.development.local"):
        if (frontend / name).exists():
            raise RuntimeError(
                f"Frontend auto-loads {name}; remove it from this isolated checkout before starting."
            )
    return frontend, [node, str(ROOT / "scripts" / "local_wp2_frontend.cjs")]


def launch(
    label: str,
    command: list[str],
    cwd: Path,
    env: dict[str, str],
    *,
    runtime: Path | None = None,
) -> dict[str, Any]:
    runtime = RUNTIME if runtime is None else runtime
    creationflags = 0
    if sys.platform == "win32":
        creationflags = (
            subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP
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
            creationflags=creationflags,
            start_new_session=sys.platform != "win32",
        )
    return process_record(psutil.Process(child.pid))


def await_ready(
    label: str,
    record: dict[str, Any],
    url: str,
    seconds: int = 150,
    *,
    runtime: Path | None = None,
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


def stop_process(record: dict[str, Any]) -> None:
    parent = owned_process(record)
    if parent is None:
        return
    # Capture descendants only after verifying the parent; recheck identity before
    # every signal, including the timeout escalation, to guard against PID reuse.
    records = []
    for child in parent.children(recursive=True):
        with suppress(psutil.NoSuchProcess):
            records.append(process_record(child))
    records.append(record)
    waiting = []
    for item in reversed(records):
        process = owned_process(item)
        if process is not None:
            try:
                process.terminate()
            except psutil.NoSuchProcess:
                continue
            waiting.append(process)
    _, alive = psutil.wait_procs(waiting, timeout=8)
    alive_pids = {process.pid for process in alive}
    for item in records:
        if item["pid"] in alive_pids and (process := owned_process(item)) is not None:
            with suppress(psutil.NoSuchProcess):
                process.kill()


def status(profile: LauncherProfile | None = None) -> None:
    RUNTIME, _, API, UI, _, _, PORTS, _ = profile_values(profile)
    read_state_for_profile = (
        partial(read_state, profile=profile) if profile else read_state
    )
    compose_for_profile = partial(compose, profile=profile) if profile else compose
    state = read_state_for_profile()
    for label in SERVICES:
        record = state.get(label)
        running = record is not None and owned_process(record) is not None
        detail = ""
        if port := PORTS.get(label):
            detail = (
                f"; port {port}: {'listening' if _port_is_open(port) else 'closed'}"
            )
        print(f"{label}: {'running' if running else 'stopped'}{detail}")
    if (RUNTIME / "empty.env").exists():
        print(compose_for_profile("ps", "--all").stdout.strip())
    print(f"Frontend: {UI}\nAPI: {API}\nLogs: {RUNTIME / 'logs'}")


def start(profile: LauncherProfile | None = None) -> None:
    RUNTIME, _, API, UI, _, _, PORTS, _ = profile_values(profile)
    DEMO = profile == DEMO_PROFILE
    read_state_for_profile = (
        partial(read_state, profile=profile) if profile else read_state
    )
    save_state_for_profile = (
        partial(save_state, profile=profile) if profile else save_state
    )
    compose_for_profile = partial(compose, profile=profile) if profile else compose
    prepare_runtime_for_profile = (
        partial(prepare_runtime, profile=profile) if profile else prepare_runtime
    )
    child_environment_for_profile = (
        partial(child_environment, profile=profile) if profile else child_environment
    )
    frontend_environment_for_profile = (
        partial(frontend_environment, profile=profile)
        if profile
        else frontend_environment
    )
    status_for_profile = partial(status, profile=profile) if profile else status
    state = read_state_for_profile()
    running = [
        label
        for label in SERVICES
        if state.get(label) and owned_process(state[label]) is not None
    ]
    if len(running) == len(SERVICES):
        if DEMO:
            from scripts.local_demo_seed import seed_demo

            python = (
                ROOT
                / ".venv_test"
                / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
            )
            seed_demo(
                API,
                python=python,
                env=child_environment_for_profile(prepare_runtime_for_profile()),
                runtime=RUNTIME,
                verify_only=True,
            )
        status_for_profile()
        return
    if running:
        raise RuntimeError(
            "Only part of this instance is running. Run stop, then start."
        )
    launch_for_profile = partial(launch, runtime=RUNTIME) if profile else launch
    ready_for_profile = (
        partial(await_ready, runtime=RUNTIME) if profile else await_ready
    )
    # Refuse conflicts before starting Mongo or either application process.
    occupied = [str(port) for port in PORTS.values() if _port_is_open(port)]
    if occupied:
        raise RuntimeError(
            f"Ports already in use: {', '.join(occupied)}. No existing process was stopped."
        )
    python = (
        ROOT
        / (".venv_test" if DEMO else ".venv")
        / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    )
    if not python.is_file():
        raise RuntimeError(
            "Install Python dependencies first: uv sync --frozen --group local."
        )
    frontend, frontend_arguments = frontend_command(profile)
    read_token = None if DEMO else github_read_token()
    env = child_environment_for_profile(prepare_runtime_for_profile())
    if read_token is not None:
        env["GITHUB_READ_TOKEN"] = read_token
    state = {}
    save_state_for_profile(state)
    try:
        compose_for_profile(
            "up",
            "--detach",
            "--wait",
            "--wait-timeout",
            "45",
            "--pull",
            "never",
            "mongo",
        )
        state["backend"] = launch_for_profile(
            "backend",
            [
                str(python),
                "-m",
                "uvicorn",
                "datamodel_workflow.app:app",
                "--app-dir",
                str(ROOT / "src"),
                "--host",
                "127.0.0.1",
                "--port",
                str(PORTS["backend"]),
            ],
            ROOT,
            env,
        )
        save_state_for_profile(state)
        ready_for_profile("backend", state["backend"], API + "/openapi.json")
        if DEMO:
            from scripts.local_demo_seed import seed_demo

            seed_demo(API, python=python, env=env, runtime=RUNTIME)
        state["worker"] = launch_for_profile(
            "worker",
            [
                str(python),
                "-m",
                "datamodel_workflow.worker",
                "--lock-file",
                str(RUNTIME / "worker.lock"),
            ],
            ROOT,
            env,
        )
        save_state_for_profile(state)
        state["frontend"] = launch_for_profile(
            "frontend",
            frontend_arguments,
            frontend,
            frontend_environment_for_profile(),
        )
        save_state_for_profile(state)
        ready_for_profile("frontend", state["frontend"], UI)
        if owned_process(state["worker"]) is None:
            raise RuntimeError(
                f"Worker exited. See {RUNTIME / 'logs' / 'worker.err.log'}."
            )
    except BaseException:
        for label in reversed(SERVICES):
            if record := state.get(label):
                stop_process(record)
        save_state_for_profile({})
        compose_for_profile("stop", "mongo")
        raise
    status_for_profile()


def stop(profile: LauncherProfile | None = None) -> None:
    RUNTIME, _, _, _, _, _, _, _ = profile_values(profile)
    read_state_for_profile = (
        partial(read_state, profile=profile) if profile else read_state
    )
    save_state_for_profile = (
        partial(save_state, profile=profile) if profile else save_state
    )
    compose_for_profile = partial(compose, profile=profile) if profile else compose
    state = read_state_for_profile()
    # Validate all saved identities before stopping anything.
    unverified = {}
    for label, record in state.items():
        try:
            owned_process(record)
        except psutil.AccessDenied:
            unverified[label] = record
    for label in reversed(SERVICES):
        if label not in unverified and (record := state.get(label)):
            try:
                stop_process(record)
            except psutil.NoSuchProcess:
                pass  # The process exited between verification and stopping.
            except psutil.AccessDenied:
                unverified[label] = record
    if (RUNTIME / "empty.env").exists():
        compose_for_profile("stop", "mongo")
        save_state_for_profile(unverified)
    if unverified:
        print(
            f"Unverified process records retained: {', '.join(sorted(unverified))}. "
            "Inaccessible processes were not signalled."
        )
    print(
        "Verified local services stopped. Local accounts, database volume and settings are preserved."
    )


def main(profile: LauncherProfile | None = None) -> int:
    RUNTIME = profile_values(profile)[0]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("start", "stop", "status"))
    arguments = parser.parse_args()
    RUNTIME.mkdir(parents=True, exist_ok=True)
    try:
        with command_lock(RUNTIME):
            {"start": start, "stop": stop, "status": status}[arguments.command](
                profile=profile
            )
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
