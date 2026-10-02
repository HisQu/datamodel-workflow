"""Run one exact recipe over an ID cohort through ordinary DMW batches."""

from __future__ import annotations

import argparse
import json
import re
import time
from pathlib import Path

from .api import WorkflowHTTPError, workflow_client_from_cli, workflow_outcome
from .routes.thread_batches import BatchRequest, StartBatch
from .runtime.io_failures import SOURCE_FAILURES

_BATCH_FAILURES: tuple[type[BaseException], ...] = (
    OSError,
    ValueError,
    KeyError,
    TypeError,
    AttributeError,
    *SOURCE_FAILURES,
)


def _parse_ids_file(path: str, *, max_documents: int = 20) -> list[str]:
    if max_documents < 1:
        raise ValueError("server batch document limit must be positive")
    ids: list[str] = []
    seen: set[str] = set()
    for line_no, raw in enumerate(
        Path(path).read_text(encoding="utf-8").splitlines(), 1
    ):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("range:"):
            match = re.fullmatch(r"range:(\d+)-(\d+)", line)
            if match is None:
                raise ValueError(f"Invalid ID range at line {line_no}: {line}")
            start, end = match.groups()
            count = int(end) - int(start) + 1
            if count < 1 or count > max_documents - len(ids):
                raise ValueError(
                    f"ID range exceeds server batch limit at line {line_no}"
                )
            values = [
                str(value).zfill(max(len(start), len(end)))
                for value in range(int(start), int(end) + 1)
            ]
        elif line:
            values = [line]
        for value in values:
            if value not in seen:
                seen.add(value)
                ids.append(value)
                if len(ids) > max_documents:
                    raise ValueError("ID file exceeds server batch document limit")
    return ids


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Preview, start and inspect a DMW recipe cohort. Review stays in child threads."
    )
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument("--login", required=True)
    parser.add_argument("--ids-file", required=True)
    parser.add_argument(
        "--request", required=True, help="Exact BatchRequest JSON with pinned recipe"
    )
    parser.add_argument("--batch-id", required=True)
    parser.add_argument("--output-file", required=True)
    parser.add_argument("--timeout-seconds", type=float, default=30.0)
    parser.add_argument("--poll-seconds", type=float, default=2.0)
    parser.add_argument("--max-wait-seconds", type=float, default=1800.0)
    return parser


def run_batch(args: argparse.Namespace) -> int:
    if args.poll_seconds <= 0 or args.max_wait_seconds < 0:
        raise ValueError("poll interval must be positive and wait limit nonnegative")
    client = workflow_client_from_cli(
        base_url=args.base_url,
        login=args.login,
        timeout_seconds=args.timeout_seconds,
    )
    capabilities = client.request("GET", "/api/threads/capabilities")
    limit = capabilities.get("max_batch_documents")
    if type(limit) is not int or limit < 1:
        raise ValueError("server did not report a valid batch document limit")
    ids = _parse_ids_file(args.ids_file, max_documents=limit)
    if not ids:
        raise ValueError("ID file contains no documents")
    template = json.loads(Path(args.request).read_text(encoding="utf-8"))
    if not isinstance(template, dict):
        raise ValueError("request must be a BatchRequest JSON object")
    if "document_ids" in template and template["document_ids"] != ids:
        raise ValueError("request document_ids differ from the ID file")
    preview_body = BatchRequest.model_validate_json(
        json.dumps({**template, "document_ids": ids})
    )
    preview = client.request(
        "POST",
        "/api/thread-batches/preview",
        body=preview_body.model_dump(mode="json", exclude_none=True),
    )
    start_body = StartBatch.model_validate_json(
        json.dumps(
            {
                **preview_body.model_dump(mode="json", exclude_none=True),
                "batch_id": args.batch_id,
                "expected_prepared_sha256": preview["prepared_input_sha256"],
            }
        )
    )
    status = client.request(
        "POST",
        "/api/thread-batches",
        body=start_body.model_dump(mode="json", exclude_none=True),
    )
    deadline = time.monotonic() + args.max_wait_seconds
    outcome = workflow_outcome(status)
    while outcome == "running" and time.monotonic() < deadline:
        time.sleep(min(args.poll_seconds, max(0, deadline - time.monotonic())))
        status = client.request("GET", f"/api/thread-batches/{args.batch_id}")
        outcome = workflow_outcome(status)
    if outcome == "running":
        outcome = "timed_out"
    report = {
        "batch_id": args.batch_id,
        "prepared_input_sha256": preview["prepared_input_sha256"],
        "document_ids": ids,
        "outcome": outcome,
        "status": status,
        "child_outcomes": {
            item["thread_id"]: workflow_outcome(item) for item in status["items"]
        },
    }
    Path(args.output_file).write_text(
        json.dumps(report, indent=2, default=str), encoding="utf-8"
    )
    print(json.dumps(report, indent=2, default=str))
    return 0 if outcome == "accepted" else 2 if outcome == "review_needed" else 1


def main(argv: list[str] | None = None) -> int:
    args = build_arg_parser().parse_args(argv)
    try:
        return run_batch(args)
    except WorkflowHTTPError as error:
        print(
            json.dumps(
                {"http_status": error.status_code, "error": error.body}, indent=2
            )
        )
        return 1
    except _BATCH_FAILURES as error:
        print(json.dumps({"error": str(error)}, indent=2))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
