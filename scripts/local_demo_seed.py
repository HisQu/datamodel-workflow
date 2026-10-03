"""Create fictional designer states through HTTP and the production worker."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from functools import partial
from collections.abc import Callable
from typing import Any

import httpx

SELECTION = {
    "provider": "test",
    "model": "test",
    "connection_id": "installation",
    "connection_mode": "api",
}


def request(client: httpx.Client, method: str, path: str, **kwargs: Any) -> Any:
    response = client.request(method, path, **kwargs)
    if response.is_error:
        detail = public_error_detail(response, client)
        raise RuntimeError(
            f"Demo HTTP seed failed: {method} {path} ({response.status_code}): {detail}"
        )
    return response.json()


def public_error_detail(response: httpx.Response, client: httpx.Client) -> str:
    """Show the public error contract, omitting echoed inputs and auth details."""
    if response.request.url.path.startswith("/auth"):
        return "Authentication request rejected"
    try:
        detail = response.json().get("detail", "Request rejected")
    except (ValueError, AttributeError):
        return "Request rejected"
    if isinstance(detail, list):
        detail = [
            {key: item[key] for key in ("loc", "type", "msg") if key in item}
            for item in detail
            if isinstance(item, dict)
        ]
    elif isinstance(detail, dict):
        detail = {key: detail[key] for key in ("code", "message") if key in detail}
    elif not isinstance(detail, str):
        return "Request rejected"
    text = json.dumps(detail, ensure_ascii=False)
    authorization = client.headers.get("Authorization", "")
    if authorization:
        text = text.replace(authorization, "[redacted]").replace(
            authorization.removeprefix("Bearer "), "[redacted]"
        )
    return text[:1000]


def drain(python: Path, env: dict[str, str], runtime: Path) -> None:
    from scripts.dev_server import ROOT

    subprocess.run(
        [
            str(python),
            "-m",
            "datamodel_workflow.worker",
            "--until-idle",
            "--lock-file",
            str(runtime / "worker.lock"),
        ],
        cwd=ROOT,
        env=env,
        check=True,
        capture_output=True,
        text=True,
    )


def start(
    client: httpx.Client, identity: str, document: str, recipe: str = "annotation"
) -> None:
    request(
        client,
        "POST",
        "/api/threads",
        json={
            "thread_id": identity,
            "recipe_id": recipe,
            "document_ids": [document],
            "intent": "Fictional designer demo",
            "branch": "main",
        },
    )
    request(
        client,
        "POST",
        "/api/runs",
        json={
            "thread_id": identity,
            "expected_revision": 1,
            "recipe_id": recipe,
            "selection": SELECTION,
            "context_choice": {"example_count": 0},
        },
    )


def accept(
    client: httpx.Client, actor: str, process: Callable[[], None], identity: str
) -> None:
    while True:
        state = request(client, "GET", f"/api/runs/{identity}")
        if state["status"] == "complete":
            return
        step = state["pending_step_id"]
        if state["status"] != "paused" or step not in {"review", "accept"}:
            raise RuntimeError(
                f"Demo acceptance did not pause at a human step: {identity}"
            )
        payload = (
            {"decision": "accept"}
            if step == "review"
            else {"operation_id": identity + ":accept"}
        )
        request(
            client,
            "POST",
            f"/api/runs/{identity}/human-input",
            json={
                "expected_revision": state["revision"],
                "input": {
                    "step_id": step,
                    "actor_id": actor,
                    "reason": "Fictional demo review",
                    "payload": payload,
                },
            },
        )
        process()


def import_corpus(client: httpx.Client, directory: Path) -> list[dict[str, Any]]:
    corpus_path = directory / "demo-fictional.json"
    corpus: list[dict[str, Any]] = json.loads(corpus_path.read_text(encoding="utf-8"))
    corpus += json.loads(
        (corpus_path.parent / "import-example.json").read_text(encoding="utf-8")
    )
    corpus.sort(key=lambda row: row["id"])
    imported = request(
        client,
        "POST",
        "/api/corpus/imports/upload",
        files={
            "file": (
                "fictional.json",
                json.dumps(corpus, ensure_ascii=False).encode("utf-8"),
                "application/json",
            )
        },
        data={
            "recipe": json.dumps(
                {
                    "version": 1,
                    "format": "json",
                    "id_field": "id",
                    "text_fields": ["text"],
                }
            ),
            "operation_id": "demo-corpus-v1",
        },
    )
    request(
        client,
        "POST",
        f"/api/corpus/imports/{imported['import_id']}/activate",
        json={"expected_preview_sha256": imported["preview_sha256"]},
    )
    return corpus


def validate_initial_states(client: httpx.Client, expected: dict[str, str]) -> None:
    """Verify every initial scenario from the normal API, including its history."""
    for identity, status in expected.items():
        state = request(client, "GET", f"/api/runs/{identity}")
        if state["status"] != status:
            raise RuntimeError(f"Demo initial state did not reach {status}: {identity}")
        if identity == "demo-continued" and not any(
            item["body"]["type"] == "continued" for item in state["items"]
        ):
            raise RuntimeError("Demo continued thread has no continuation history")
    batch = request(client, "GET", "/api/thread-batches/demo-mixed-batch")
    if len(batch["items"]) != 3 or {item["status"] for item in batch["items"]} != {
        "accepted",
        "needs_review",
        "needs_input",
    }:
        raise RuntimeError("Demo initial batch did not reach mixed outcomes")


def register_demo_main(client: httpx.Client, root: Path) -> None:
    """Use the normal contract with the retained initial identity on every restart."""
    from datamodel_workflow.runtime.demo import REPOSITORY
    from datamodel_workflow.runtime.demo_sources.git import initialized_demo_commit

    request(
        client,
        "POST",
        "/api/projects/fictional-demo/branches/import",
        json={
            "branch_id": "main",
            "name": "Main",
            "operation_id": "demo-main-registration-v1",
            "expected_head_sha": initialized_demo_commit(root, repository=REPOSITORY),
        },
    )


def authenticate_demo(client: httpx.Client) -> str:
    from datamodel_workflow.runtime.demo import DEMO_LOGIN, DEMO_PASSWORD

    token = request(
        client,
        "POST",
        "/auth/login",
        json={"login": DEMO_LOGIN, "password": DEMO_PASSWORD},
    )
    client.headers["Authorization"] = "Bearer " + token["access_token"]
    return str(request(client, "GET", "/auth/me")["id"])


def seed_demo(
    base_url: str,
    *,
    python: Path,
    env: dict[str, str],
    runtime: Path,
    verify_only: bool = False,
) -> None:
    from scripts.dev_server import ROOT

    # Bootstrap authorization only; all corpus/workflow state follows HTTP commands.
    subprocess.run(
        [str(python), "-m", "scripts.local_demo_seed", "bootstrap"],
        cwd=ROOT,
        env=env,
        check=True,
        capture_output=True,
        text=True,
    )
    from datamodel_workflow.runtime.demo import DEMO_LOGIN, DEMO_PASSWORD

    with httpx.Client(base_url=base_url, timeout=60) as client:
        call = partial(request, client)
        process = partial(drain, python, env, runtime)
        actor = authenticate_demo(client)
        register_demo_main(client, Path(env["DMW_DEMO_ROOT"]))
        expected = {
            "demo-annotation-review": "paused",
            "demo-annotation-accepted": "complete",
            "demo-model-review": "paused",
            "demo-checks-rejected": "invalid",
            "demo-continued": "complete",
            "demo-sent-to-design": "draft",
        }
        rows = call("GET", "/api/threads")
        existing = {row["_id"] for row in rows}.intersection(expected)
        completion = runtime / "seed-state.json"
        if existing:
            if not completion.is_file():
                if existing != set(expected):
                    raise RuntimeError(
                        "Initial demo seeding did not finish; partial states require recovery"
                    )
                validate_initial_states(client, expected)
                completion.write_text(json.dumps({"seed_version": 1}), encoding="utf-8")
            for identity in expected:
                response = client.get(f"/api/runs/{identity}")
                if response.is_error:
                    raise RuntimeError(
                        f"Demo seed state is incomplete or changed: {identity}"
                    )
            batch = call("GET", "/api/thread-batches/demo-mixed-batch")
            # The harness status endpoint remains under thread-batches.
            if len(batch["items"]) != 3:
                raise RuntimeError("Demo mixed batch is incomplete")
        else:
            if verify_only:
                raise RuntimeError(
                    "Running demo has no seeded states; stop it before seeding"
                )
            corpus = import_corpus(client, ROOT / "tests" / "fixtures" / "corpus")
            valid = [
                row["id"]
                for row in corpus
                if row["id"].startswith("regest-") and "invalid" not in row["id"]
            ]
            invalid = next(row["id"] for row in corpus if "invalid" in row["id"])

            start(client, "demo-annotation-review", valid[0])
            start(client, "demo-annotation-accepted", valid[1])
            start(client, "demo-model-review", valid[0], "ner_opa")
            start(client, "demo-checks-rejected", invalid)
            start(client, "demo-continued", valid[0])
            batch = call(
                "POST",
                "/api/batches",
                json={
                    "batch_id": "demo-mixed-batch",
                    "recipe_id": "annotation",
                    "document_ids": [valid[0], invalid, valid[1]],
                    "intent": "Fictional mixed outcomes",
                    "selection": SELECTION,
                    "context_choice": {"example_count": 0},
                },
            )
            process()
            accept(client, actor, process, "demo-annotation-accepted")
            member = next(
                item for item in batch["items"] if item["document_id"] == valid[0]
            )
            accept(client, actor, process, member["thread_id"])
            accept(client, actor, process, "demo-continued")
            state = call("GET", "/api/runs/demo-continued")
            call(
                "POST",
                "/api/threads/demo-continued/continue",
                json={"expected_revision": state["revision"]},
            )
            state = call("GET", "/api/runs/demo-annotation-accepted")
            recording = call("GET", "/api/runs/demo-annotation-accepted/recording")
            saved = next(
                item
                for item in recording["checkpoints"]
                if item["result"]
                and item["result"]["reference"]["kind"] == "annotations"
            )
            call(
                "POST",
                "/api/threads/demo-annotation-accepted/send-to-design",
                json={
                    "expected_revision": state["revision"],
                    "draft_item_id": saved["result"]["reference"]["origin"]["item_id"],
                    "draft_revision": saved["ordinal"] + 1,
                    "reason": "Fictional saved annotation for design",
                    "new_thread_id": "demo-sent-to-design",
                    "recipe_id": "ner_opa",
                },
            )

            validate_initial_states(client, expected)
            completion.write_text(json.dumps({"seed_version": 1}), encoding="utf-8")
    print(f"Clearly fake demo login: {DEMO_LOGIN} / {DEMO_PASSWORD}")


async def bootstrap() -> None:
    from datamodel_workflow.runtime.settings.application import (
        capture_application_environment,
    )
    from datamodel_workflow.runtime.settings.bootstrap import load_application_runtime

    load_application_runtime(environ=capture_application_environment())
    from MongoDBAPI import database_connector
    from datamodel_workflow.runtime.settings.deployment import load_database_settings
    from datamodel_workflow.runtime.demo import bootstrap_demo_user

    try:
        database = await database_connector.get_db(load_database_settings().name)
        await bootstrap_demo_user(database)
    finally:
        await database_connector.close_mongo_client()


if __name__ == "__main__":
    import asyncio

    asyncio.run(bootstrap())
