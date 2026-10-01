"""Authenticated CLI for the existing DMW thread and batch contracts."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, cast
from urllib.parse import quote, urlencode

import requests

from . import api
from .routes.thread_batches import BatchRequest, StartBatch
from .routes.thread_contracts import StartIntent
from .routes.thread_modelling import RunModel


def _request_file(path: str, contract: type[Any]) -> dict[str, Any]:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    return cast(
        dict[str, Any],
        contract.model_validate(payload).model_dump(mode="json", exclude_none=True),
    )


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="dmw", description="DMW workflow commands")
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument("--login", help="Account login for the existing API")
    parser.add_argument("--timeout-seconds", type=float, default=30.0)
    commands = parser.add_subparsers(dest="command", required=True)
    thread = commands.add_parser("thread")
    thread_commands = thread.add_subparsers(dest="action", required=True)
    for action in ("create", "preview", "start", "status"):
        command = thread_commands.add_parser(action)
        if action != "create":
            command.add_argument("--thread-id", required=True)
        if action != "status":
            command.add_argument(
                "--request", required=True, help="Exact JSON API request body"
            )
    batch = commands.add_parser("batch")
    batch_commands = batch.add_subparsers(dest="action", required=True)
    for action in ("preview", "start", "status"):
        command = batch_commands.add_parser(action)
        if action == "status":
            command.add_argument("--batch-id", required=True)
        else:
            command.add_argument(
                "--request", required=True, help="Exact JSON API request body"
            )
    models = commands.add_parser("models")
    models.add_argument(
        "--use-case", default="general", choices=("general", "ontology", "ner")
    )
    models.add_argument("--connection-id", default="installation")
    models.add_argument("--connection-mode", choices=("api", "local"), default="api")
    return parser


def _execute_command(client: api.WorkflowHTTPClient, args: argparse.Namespace) -> Any:
    if args.command == "models":
        query = urlencode(
            {
                "use_case": args.use_case,
                "connection_id": args.connection_id,
                "connection_mode": args.connection_mode,
            }
        )
        return client.request("GET", f"/api/models/catalog?{query}")
    if args.command == "thread":
        if args.action == "create":
            return client.request(
                "POST",
                "/api/threads/intents",
                body=_request_file(args.request, StartIntent),
            )
        path = f"/api/threads/{quote(args.thread_id, safe='')}"
        if args.action == "status":
            return client.request("GET", path)
        endpoint = "model-preview" if args.action == "preview" else "model"
        return client.request(
            "POST", f"{path}/{endpoint}", body=_request_file(args.request, RunModel)
        )
    if args.action == "status":
        return client.request(
            "GET", f"/api/thread-batches/{quote(args.batch_id, safe='')}"
        )
    contract = BatchRequest if args.action == "preview" else StartBatch
    endpoint = "/preview" if args.action == "preview" else ""
    return client.request(
        "POST",
        f"/api/thread-batches{endpoint}",
        body=_request_file(args.request, contract),
    )


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if not args.login:
        raise SystemExit("--login is required")
    try:
        client = api.workflow_client_from_cli(
            base_url=args.base_url,
            login=args.login,
            timeout_seconds=args.timeout_seconds,
        )
        result = _execute_command(client, args)
    except api.WorkflowHTTPError as error:
        print(
            json.dumps(
                {"http_status": error.status_code, "error": error.body},
                indent=2,
                sort_keys=True,
            )
        )
        return 1
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        requests.RequestException,
    ) as error:
        print(json.dumps({"error": str(error)}, indent=2))
        return 1
    print(json.dumps(result, indent=2, sort_keys=True, default=str))
    outcome = api.workflow_outcome(result)
    if isinstance(result, dict) and result.get("success") is False:
        return 1
    if args.command != "models" and args.action == "status" and outcome == "unknown":
        return 1
    return (
        2
        if outcome == "review_needed"
        else 1
        if outcome
        in {
            "failed",
            "cancelled",
            "discarded",
            "mixed_terminal",
        }
        else 0
    )


if __name__ == "__main__":
    raise SystemExit(main())
