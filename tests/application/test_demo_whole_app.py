"""Real HTTP application lifespan and worker against disposable replica-set Mongo."""

from __future__ import annotations

import asyncio
from pathlib import Path
import socket
import subprocess
import sys
import time

import httpx
import pytest
from rdflib import Graph
from rdflib.namespace import PROV, RDF

from datamodel_workflow.runtime.demo import (
    DEMO_LOGIN,
    DEMO_PASSWORD,
    bootstrap_demo_user,
    write_demo_settings,
)
from tests.support.mongo import disposable_mongo as disposable_mongo

pytestmark = [pytest.mark.integration, pytest.mark.asyncio]


async def test_http_import_review_accept_recording_and_provenance(
    disposable_mongo, tmp_path, monkeypatch
):
    configuration = tmp_path / "project.yaml"
    write_demo_settings(configuration)
    monkeypatch.setenv("DMW_DEMO_ROOT", str(tmp_path / "source"))
    await bootstrap_demo_user(disposable_mongo)
    # Each child gets its own real composition; no router/auth/queue overrides.
    from scripts.local_wp2 import runtime_environment

    for name in ("config", "cache", "tmp"):
        (tmp_path / name).mkdir(exist_ok=True)
    environment = runtime_environment(tmp_path)
    environment.update(
        {
            "PYTHON_DOTENV_DISABLED": "1",
            "DMW_DEMO_ROOT": str(tmp_path / "source"),
            "DMW_PROJECT_CONFIG": str(configuration),
            "MONGO_URI": "mongodb://127.0.0.1:27027/?directConnection=true",
            "MONGO_DB": disposable_mongo.name,
            "JWT_SECRET": "fictional-whole-app-test-secret-at-least-32",
            "SEND_EMAILS": "false",
            "GITHUB_CACHE_PATH": str(tmp_path / "github.sqlite"),
        }
    )
    with socket.socket() as allocation:
        allocation.bind(("127.0.0.1", 0))
        port = allocation.getsockname()[1]
    root = Path(__file__).resolve().parents[2]
    log = (tmp_path / "app.log").open("w+", encoding="utf-8")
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
        cwd=root,
        env=environment,
        stdout=log,
        stderr=subprocess.STDOUT,
    )

    async def worker():
        result = await asyncio.to_thread(
            subprocess.run,
            [
                sys.executable,
                "-m",
                "datamodel_workflow.worker",
                "--until-idle",
                "--lock-file",
                str(tmp_path / "worker.lock"),
            ],
            cwd=root,
            env=environment,
            capture_output=True,
            text=True,
            timeout=90,
        )
        assert result.returncode == 0, result.stdout + result.stderr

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
                "/api/corpus/imports/upload",
                files={
                    "file": (
                        "regest.txt",
                        b"Petrus Lutke cler. Monast. dioc. 3. mai. 1452.",
                        "text/plain",
                    )
                },
                data={
                    "operation_id": "whole-app-import",
                    "recipe": '{"version":1,"format":"text","document_id":"whole-app-regest"}',
                },
            )
            assert response.status_code == 201, response.text
            preview = response.json()
            response = await client.post(
                f"/api/corpus/imports/{preview['import_id']}/activate",
                json={"expected_preview_sha256": preview["preview_sha256"]},
            )
            assert response.status_code == 200, response.text
            response = await client.post(
                "/api/threads",
                json={
                    "thread_id": "whole-app",
                    "recipe_id": "annotation",
                    "document_ids": ["whole-app-regest"],
                    "intent": "Review the fictional name",
                },
            )
            assert response.status_code == 200, response.text
            response = await client.post(
                "/api/runs",
                json={
                    "thread_id": "whole-app",
                    "expected_revision": response.json()["revision"],
                    "recipe_id": "annotation",
                    "selection": {"provider": "test", "model": "test"},
                    "context_choice": {"example_count": 0},
                },
            )
            assert response.status_code == 202, response.text
            await worker()
            current = (await client.get("/api/runs/whole-app")).json()
            assert (current["status"], current["pending_step_id"]) == (
                "paused",
                "review",
            )
            actor = current["owner_id"]
            response = await client.post(
                "/api/runs/whole-app/human-input",
                json={
                    "expected_revision": current["revision"],
                    "input": {
                        "step_id": "review",
                        "actor_id": actor,
                        "reason": "Fictional demo review",
                        "payload": {"decision": "accept"},
                    },
                },
            )
            assert response.status_code == 202, response.text
            await worker()
            current = (await client.get("/api/runs/whole-app")).json()
            assert current["pending_step_id"] == "accept"
            recording = (await client.get("/api/runs/whole-app/recording")).json()
            run_id = recording["prepared"]["run_id"]
            response = await client.post(
                "/api/threads/whole-app/accept",
                json={
                    "operation_id": "whole-app-accept",
                    "draft_item_id": run_id + ":annotate",
                    "draft_revision": 1,
                    "expected_accepted_revision": 0,
                },
            )
            assert response.status_code == 202, response.text
            await worker()
            assert (await client.get("/api/runs/whole-app")).json()[
                "status"
            ] == "complete"
            result = await client.get(
                "/api/threads/whole-app/saved-artifacts", params={"kind": "annotations"}
            )
            assert result.status_code == 200, result.text
            recording = (await client.get("/api/runs/whole-app/recording")).json()
            checkpoints = recording["checkpoints"]
            assert checkpoints[0]["result"]["payload"]["header"][0]["value"] == "Petrus"
            assert checkpoints[0]["transcript"][-1]["role"] == "assistant"
            assert checkpoints[-1]["result"]["reference"]["kind"] == "accepted"
            assert checkpoints[0]["calls_used"] == checkpoints[-1]["calls_used"] == 1
            provenance = await client.get(
                f"/api/threads/whole-app/drafts/{run_id}:annotate/provenance",
                params={"revision": 1},
            )
            assert provenance.status_code == 200, provenance.text
            graph = Graph().parse(data=provenance.json()["content"], format="nt")
            assert tuple(graph.subjects(RDF.type, PROV.Plan))
            assert tuple(graph.subjects(RDF.type, PROV.Activity))
            assert tuple(graph.triples((None, PROV.used, None)))
            assert tuple(graph.triples((None, PROV.wasGeneratedBy, None)))

            response = await client.post(
                "/api/threads",
                json={
                    "thread_id": "whole-app-model",
                    "recipe_id": "ner_opa",
                    "document_ids": ["whole-app-regest"],
                    "intent": "Model the fictional name under its declared namespace",
                },
            )
            assert response.status_code == 200, response.text
            response = await client.post(
                "/api/runs",
                json={
                    "thread_id": "whole-app-model",
                    "expected_revision": response.json()["revision"],
                    "recipe_id": "ner_opa",
                    "selection": {"provider": "test", "model": "test"},
                    "context_choice": {"example_count": 0},
                },
            )
            assert response.status_code == 202, response.text
            await worker()
            model_recording = await client.get("/api/runs/whole-app-model/recording")
            assert model_recording.status_code == 200, model_recording.text
            model_checkpoints = model_recording.json()["checkpoints"]
            assert len(model_checkpoints) == 3
            assert all(item["report"]["valid"] for item in model_checkpoints), (
                model_checkpoints[-1]["report"]
            )
            assert model_checkpoints[-1]["result"]["reference"]["kind"] == "model"
            assert model_checkpoints[-1]["calls_used"] == 3
            current = (await client.get("/api/runs/whole-app-model")).json()
            assert (current["status"], current["pending_step_id"]) == (
                "paused",
                "review",
            )
    finally:
        process.terminate()
        await asyncio.to_thread(process.wait, timeout=15)
        log.close()


async def test_scripted_resume_starts_after_the_completed_annotation(
    tmp_path, monkeypatch
):
    """A restored normal checkpoint consumes no earlier canned model response."""
    from datamodel_workflow.pipeline.runner import RunPorts, run
    from datamodel_workflow.runtime.bounded_execution import run_bounded
    from datamodel_workflow.runtime.demo import demo_completion_factory
    from datamodel_workflow.runtime.provider import build_provider_execution
    from datamodel_workflow.steps.kinds.installed import REGISTRY
    from datamodel_workflow.steps.models import StepServices
    from tests.pipeline.fixtures import prepared

    write_demo_settings(tmp_path / "project.yaml")
    monkeypatch.setenv("DMW_DEMO_ROOT", str(tmp_path / "source"))
    value = await prepared(REGISTRY, name="ner_opa")
    factory = demo_completion_factory()
    assert factory is not None
    checkpoints = []

    async def interrupt_after_checkpoint(checkpoint):
        checkpoints.append(checkpoint)
        raise RuntimeError("simulated process interruption after checkpoint")

    async def execute(completed_calls, resume):
        service = factory(value, completed_calls)
        assert service is not None
        async with service:
            await run(
                value,
                RunPorts(
                    REGISTRY,
                    build_provider_execution(service),
                    StepServices(run_bounded),
                    interrupt_after_checkpoint,
                ),
                resume=resume,
            )

    with pytest.raises(RuntimeError, match="simulated process interruption"):
        await execute(0, ())
    assert checkpoints[0].step_id == "annotate"
    assert checkpoints[0].report.valid
    assert checkpoints[0].calls_used == 1
    restored = tuple(checkpoints)
    with pytest.raises(RuntimeError, match="simulated process interruption"):
        await execute(restored[-1].calls_used, restored)
    assert len(checkpoints) == 2
    assert checkpoints[1].step_id == "plan"
    assert checkpoints[1].report.valid
    assert checkpoints[1].result.reference.kind == "plan"
    assert checkpoints[1].calls_used == 2
