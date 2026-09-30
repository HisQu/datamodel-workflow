"""Local development process runner used by the just recipes.

Keeps Windows/Linux process, port, and npm/python command differences out of
the justfile; it does not contain Datamodel Workflow business logic.
"""

from __future__ import annotations

import argparse
import os
import signal
import socket
import subprocess
import sys
import time
from contextlib import ExitStack
from pathlib import Path
from shutil import which
from typing import TextIO


ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend"


def _log_dir() -> Path:
    configured = os.environ.get("DMW_DEV_LOG_DIR", "").strip()
    if configured:
        return Path(configured).expanduser().resolve()
    return ROOT


def _log_paths(label: str, port: int) -> tuple[Path, Path]:
    return (
        _log_dir() / f"{label}_dev_{port}.out.log",
        _log_dir() / f"{label}_dev_{port}.err.log",
    )


def _env_value(name: str, default: str) -> str:
    return os.environ.get(name, "").strip() or default


def _port_is_open(port: int) -> bool:
    with socket.socket() as probe:
        return probe.connect_ex(("127.0.0.1", port)) == 0


def _pids_listening_on_port(port: int) -> set[int]:
    if os.name == "nt":
        result = subprocess.run(
            ["netstat", "-ano", "-p", "tcp"],
            capture_output=True,
            text=True,
            check=False,
        )
        pids: set[int] = set()
        for line in result.stdout.splitlines():
            parts = line.split()
            if len(parts) < 5 or parts[0].upper() != "TCP":
                continue
            local_address, state, pid = parts[1], parts[3], parts[4]
            if state.upper() != "LISTENING":
                continue
            if local_address.rsplit(":", 1)[-1] == str(port):
                try:
                    pids.add(int(pid))
                except ValueError:
                    pass
        return pids

    result = subprocess.run(
        [
            "sh",
            "-c",
            f"command -v lsof >/dev/null && lsof -ti tcp:{port} -sTCP:LISTEN",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    pids = set()
    for raw_pid in result.stdout.split():
        try:
            pids.add(int(raw_pid))
        except ValueError:
            pass
    return pids


def _stop_listeners_on_port(port: int) -> None:
    for pid in _pids_listening_on_port(port):
        if pid == os.getpid():
            continue
        print(f"Stopping process {pid} listening on port {port}.")
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            continue
    deadline = time.time() + 8
    while time.time() < deadline and _port_is_open(port):
        time.sleep(0.2)
    for pid in _pids_listening_on_port(port):
        if pid == os.getpid():
            continue
        try:
            if sys.platform == "win32":
                os.kill(pid, signal.SIGTERM)
            else:
                os.kill(pid, signal.SIGKILL)
        except OSError:
            pass


def _npm_command() -> str:
    npm = which("npm.cmd" if os.name == "nt" else "npm") or which("npm")
    if npm is None:
        raise FileNotFoundError("npm not found in PATH")
    return npm


def _backend_command() -> list[str]:
    backend_port = _env_value("BACKEND_PORT", "8000")
    workers = _env_value("UVICORN_WORKERS", "1")
    return [
        _env_value("UV_EXEC", "uv"),
        "run",
        "--python",
        "3.12",
        "uvicorn",
        "datamodel_workflow.app:app",
        "--app-dir",
        str(ROOT / "src"),
        "--host",
        "0.0.0.0",
        "--port",
        backend_port,
        "--workers",
        workers,
    ]


def run_backend(*, log_files: bool = False) -> int:
    if not log_files:
        return subprocess.call(_backend_command(), cwd=ROOT)

    backend_port = int(_env_value("BACKEND_PORT", "8000"))
    stdout_path, stderr_path = _log_paths("backend", backend_port)
    stdout_path.parent.mkdir(parents=True, exist_ok=True)
    print(f"Backend logs:  {stdout_path} | {stderr_path}")
    with (
        stdout_path.open("w", encoding="utf-8") as stdout_file,
        stderr_path.open("w", encoding="utf-8") as stderr_file,
    ):
        return subprocess.call(
            _backend_command(),
            cwd=ROOT,
            stdout=stdout_file,
            stderr=stderr_file,
        )


def run_frontend(*, log_files: bool = False) -> int:
    env = os.environ.copy()
    env["PORT"] = _env_value("PORT", "3000")
    command = [_npm_command(), "run", "start"]
    if not log_files:
        return subprocess.call(command, cwd=FRONTEND, env=env)

    frontend_port = int(_env_value("PORT", "3000"))
    stdout_path, stderr_path = _log_paths("frontend", frontend_port)
    stdout_path.parent.mkdir(parents=True, exist_ok=True)
    print(f"Frontend logs: {stdout_path} | {stderr_path}")
    with (
        stdout_path.open("w", encoding="utf-8") as stdout_file,
        stderr_path.open("w", encoding="utf-8") as stderr_file,
    ):
        return subprocess.call(
            command,
            cwd=FRONTEND,
            env=env,
            stdout=stdout_file,
            stderr=stderr_file,
        )


def run_frontend_tests() -> int:
    env = os.environ.copy()
    env["CI"] = "true"
    return subprocess.call(
        [
            _npm_command(),
            "test",
            "--",
            "--watchAll=false",
            "--runInBand",
        ],
        cwd=FRONTEND,
        env=env,
    )


def run_project(*, replace: bool = False, log_files: bool = True) -> int:
    backend_port = int(_env_value("BACKEND_PORT", "8000"))
    frontend_port = int(_env_value("PORT", "3000"))
    if replace:
        _stop_listeners_on_port(frontend_port)
        _stop_listeners_on_port(backend_port)
    if _port_is_open(backend_port):
        print(f"Backend port {backend_port} is already in use.", file=sys.stderr)
        return 1

    print(f"Backend API:  http://localhost:{backend_port}")
    print(f"Frontend UI:  http://localhost:{frontend_port}")
    with ExitStack() as stack:
        backend_stdout: TextIO | None = None
        backend_stderr: TextIO | None = None
        if log_files:
            backend_stdout_path, backend_stderr_path = _log_paths(
                "backend",
                backend_port,
            )
            backend_stdout_path.parent.mkdir(parents=True, exist_ok=True)
            print(f"Backend logs:  {backend_stdout_path} | {backend_stderr_path}")
            backend_stdout = stack.enter_context(
                backend_stdout_path.open("w", encoding="utf-8"),
            )
            backend_stderr = stack.enter_context(
                backend_stderr_path.open("w", encoding="utf-8"),
            )

        backend = subprocess.Popen(
            _backend_command(), cwd=ROOT,
            stdout=backend_stdout, stderr=backend_stderr,
        )
        try:
            return run_frontend(log_files=log_files)
        finally:
            backend.terminate()
            try:
                backend.wait(timeout=10)
            except subprocess.TimeoutExpired:
                backend.kill()
                backend.wait()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "target",
        choices=("backend", "frontend", "frontend-test", "project"),
    )
    parser.add_argument(
        "--replace",
        action="store_true",
        help="Stop existing listeners on selected dev ports before starting.",
    )
    parser.add_argument(
        "--log-files",
        dest="log_files",
        action="store_true",
        default=None,
        help="Write stdout/stderr to *_dev_<port>.*.log files.",
    )
    parser.add_argument(
        "--no-log-files",
        dest="log_files",
        action="store_false",
        help="Keep child process output attached to this terminal.",
    )
    args = parser.parse_args()
    log_files = args.log_files if args.log_files is not None else False
    if args.target == "backend":
        return run_backend(log_files=log_files)
    if args.target == "frontend":
        return run_frontend(log_files=log_files)
    if args.target == "frontend-test":
        return run_frontend_tests()
    project_log_files = args.log_files if args.log_files is not None else True
    return run_project(replace=args.replace, log_files=project_log_files)


if __name__ == "__main__":
    raise SystemExit(main())
