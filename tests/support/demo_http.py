"""The actual isolated demo app and ordinary worker, without dependency overrides."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
import socket
import subprocess
import sys
import time

import httpx
import pytest

from datamodel_workflow.runtime.demo import (
    DEMO_LOGIN,
    DEMO_PASSWORD,
    REPOSITORY,
    bootstrap_demo_user,
    write_demo_settings,
)
from datamodel_workflow.runtime.demo_sources.git import initialized_demo_commit


@dataclass
class DemoHttp:
    client: httpx.AsyncClient
    environment: dict[str, str]
    directory: Path

    async def worker(self) -> None:
        result = await asyncio.to_thread(
            subprocess.run,
            [
                sys.executable,
                "-m",
                "datamodel_workflow.worker",
                "--until-idle",
                "--lock-file",
                str(self.directory / "worker.lock"),
            ],
            cwd=Path(__file__).resolve().parents[2],
            env=self.environment,
            capture_output=True,
            text=True,
            timeout=90,
        )
        assert result.returncode == 0, result.stdout + result.stderr


@asynccontextmanager
async def demo_http(database, directory: Path, monkeypatch) -> AsyncIterator[DemoHttp]:
    from scripts.local_wp2 import runtime_environment

    configuration = directory / "project.yaml"
    write_demo_settings(configuration)
    monkeypatch.setenv("DMW_DEMO_ROOT", str(directory / "source"))
    await bootstrap_demo_user(database)
    for name in ("config", "cache", "tmp"):
        (directory / name).mkdir(exist_ok=True)
    environment = runtime_environment(directory)
    environment.update(
        {
            "PYTHON_DOTENV_DISABLED": "1",
            "DMW_DEMO_ROOT": str(directory / "source"),
            "DMW_PROJECT_CONFIG": str(configuration),
            "MONGO_URI": "mongodb://127.0.0.1:27027/?directConnection=true",
            "MONGO_DB": database.name,
            "JWT_SECRET": "fictional-whole-app-test-secret-at-least-32",
            "SEND_EMAILS": "false",
            "GITHUB_CACHE_PATH": str(directory / "github.sqlite"),
        }
    )
    with socket.socket() as allocation:
        allocation.bind(("127.0.0.1", 0))
        port = allocation.getsockname()[1]
    with (directory / "app.log").open("w+", encoding="utf-8") as log:
        process = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "datamodel_workflow.app:app",
                "--host",
                "127.0.0.1",
                "--port",
                str(port),
            ],
            cwd=Path(__file__).resolve().parents[2],
            env=environment,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
        try:
            async with httpx.AsyncClient(
                base_url=f"http://127.0.0.1:{port}", timeout=30
            ) as client:
                deadline = time.monotonic() + 30
                while True:
                    try:
                        response = await client.get("/openapi.json")
                        if response.status_code == 200:
                            break
                    except httpx.TransportError:
                        pass
                    if process.poll() is not None or time.monotonic() >= deadline:
                        log.seek(0)
                        pytest.fail(log.read())
                    await asyncio.sleep(0.1)
                response = await client.post(
                    "/auth/login", json={"login": DEMO_LOGIN, "password": DEMO_PASSWORD}
                )
                assert response.status_code == 200, response.text
                client.headers["Authorization"] = (
                    "Bearer " + response.json()["access_token"]
                )
                response = await client.get("/auth/me")
                assert response.status_code == 200, response.text
                assert response.json()["username"] == DEMO_LOGIN
                assert response.json()["email_verified"] is True
                response = await client.post(
                    "/api/projects/fictional-demo/branches/import",
                    json={
                        "branch_id": "main",
                        "name": "Main",
                        "operation_id": "demo-main-registration-v1",
                        "expected_head_sha": initialized_demo_commit(
                            directory / "source", repository=REPOSITORY
                        ),
                    },
                )
                assert response.status_code == 200, response.text
                yield DemoHttp(client, environment, directory)
        finally:
            process.terminate()
            await asyncio.to_thread(process.wait, timeout=15)
