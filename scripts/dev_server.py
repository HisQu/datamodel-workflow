from __future__ import annotations

import argparse
import os
import socket
import subprocess
import sys
from pathlib import Path
from shutil import which


ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend"


def _env_value(name: str, default: str) -> str:
    return os.environ.get(name, "").strip() or default


def _port_is_open(port: int) -> bool:
    with socket.socket() as probe:
        return probe.connect_ex(("127.0.0.1", port)) == 0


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
        "src.datamodel_workflow.app:app",
        "--host",
        "0.0.0.0",
        "--port",
        backend_port,
        "--workers",
        workers,
    ]


def run_backend() -> int:
    return subprocess.call(_backend_command(), cwd=ROOT)


def run_frontend() -> int:
    env = os.environ.copy()
    env["PORT"] = _env_value("PORT", "3000")
    return subprocess.call([_npm_command(), "run", "start"], cwd=FRONTEND, env=env)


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
            "src/utils/versionSort.test.ts",
            "src/utils/workflowEvents.test.ts",
        ],
        cwd=FRONTEND,
        env=env,
    )


def run_project() -> int:
    backend_port = int(_env_value("BACKEND_PORT", "8000"))
    frontend_port = _env_value("PORT", "3000")
    if _port_is_open(backend_port):
        print(f"Backend port {backend_port} is already in use.", file=sys.stderr)
        return 1

    print(f"Backend API:  http://localhost:{backend_port}")
    print(f"Frontend UI:  http://localhost:{frontend_port}")
    backend = subprocess.Popen(_backend_command(), cwd=ROOT)
    try:
        return run_frontend()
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
    args = parser.parse_args()
    if args.target == "backend":
        return run_backend()
    if args.target == "frontend":
        return run_frontend()
    if args.target == "frontend-test":
        return run_frontend_tests()
    return run_project()


if __name__ == "__main__":
    raise SystemExit(main())
