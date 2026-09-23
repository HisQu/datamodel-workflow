from __future__ import annotations

import argparse
import json
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from typing import Any

import requests

from .settings import DEFAULT_ANNOTATION_MODEL_NAME, DEFAULT_ONTOLOGY_MODEL_NAME, get_default_provider
from .model_selection import resolve_generation_selection


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _parse_ids_file(path: str) -> list[str]:
    ids: list[str] = []
    seen: set[str] = set()

    with open(path, "r", encoding="utf-8") as handle:
        for line_no, raw_line in enumerate(handle, start=1):
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue

            if "-" in line:
                start_raw, end_raw = [
                    part.strip() for part in line.split("-", maxsplit=1)
                ]
                if not (start_raw.isdigit() and end_raw.isdigit()):
                    raise ValueError(
                        f"Invalid range '{line}' at line {line_no}. "
                        "Expected format like 10300567-10301843."
                    )
                start_value = int(start_raw)
                end_value = int(end_raw)
                if end_value < start_value:
                    raise ValueError(
                        f"Range end before start at line {line_no}: '{line}'"
                    )
                width = max(len(start_raw), len(end_raw))
                for value in range(start_value, end_value + 1):
                    regest_id = str(value).zfill(width)
                    if regest_id not in seen:
                        seen.add(regest_id)
                        ids.append(regest_id)
                continue

            if not line.isdigit():
                raise ValueError(
                    f"Invalid regest id '{line}' at line {line_no}. "
                    "Expected a number or numeric range."
                )
            regest_id = line
            if regest_id not in seen:
                seen.add(regest_id)
                ids.append(regest_id)

    return ids


class ApiClient:
    def __init__(
        self,
        *,
        base_url: str,
        login: str,
        password: str,
        timeout_seconds: float,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._login = login
        self._password = password
        self._timeout = timeout_seconds
        self._token_lock = threading.Lock()
        self._access_token: str | None = None

    def _authenticate(self) -> str:
        response = requests.post(
            f"{self._base_url}/auth/login",
            json={"login": self._login, "password": self._password},
            timeout=self._timeout,
        )
        if response.status_code != 200:
            raise RuntimeError(
                f"Authentication failed ({response.status_code}): {response.text}"
            )
        payload = response.json()
        token = payload.get("access_token")
        if not token:
            raise RuntimeError("Authentication response missing access_token")
        return str(token)

    def _get_token(self) -> str:
        with self._token_lock:
            if self._access_token:
                return self._access_token
            self._access_token = self._authenticate()
            return self._access_token

    def _refresh_token(self) -> str:
        with self._token_lock:
            self._access_token = self._authenticate()
            return self._access_token

    def run_e2e(self, payload: dict[str, Any]) -> tuple[int, Any]:
        token = self._get_token()
        status_code, response_payload = self._post_e2e(payload, token)
        if status_code != 401:
            return status_code, response_payload

        token = self._refresh_token()
        return self._post_e2e(payload, token)

    def _post_e2e(self, payload: dict[str, Any], token: str) -> tuple[int, Any]:
        response = requests.post(
            f"{self._base_url}/api/workflow/e2e/run",
            json=payload,
            headers={"Authorization": f"Bearer {token}"},
            timeout=self._timeout,
        )
        try:
            body = response.json()
        except Exception:
            body = {"raw": response.text}
        return response.status_code, body


def _build_request_payload(args: argparse.Namespace, regest_id: str) -> dict[str, Any]:
    annotation_selection = resolve_generation_selection(
        model=args.annotation_model, provider=getattr(args, "annotation_provider", None),
        default_model=DEFAULT_ANNOTATION_MODEL_NAME, default_provider=get_default_provider("ner"),
    )
    ontology_selection = resolve_generation_selection(
        model=args.ontology_model_name, provider=getattr(args, "ontology_provider", None),
        default_model=DEFAULT_ONTOLOGY_MODEL_NAME, default_provider=get_default_provider("ontology"),
    )
    return {
        "regest_id": regest_id,
        "annotation": {
            "model": args.annotation_model,
            "provider": annotation_selection.provider,
            "guideline_version": args.annotation_guideline_version,
            "min_version": args.annotation_min_version,
            "top_n": args.annotation_top_n,
            "example_limit": args.annotation_example_limit,
        },
        "ontology": {
            "version": args.ontology_version,
            "ontology_version": args.ontology_context_version,
            "user_input": args.ontology_user_input,
            "min_example_version": args.ontology_min_example_version,
            "model_name": args.ontology_model_name,
            "provider": ontology_selection.provider,
            "context_mode": args.ontology_context_mode,
            "use_only_existing_ontology_terms": bool(
                args.use_only_existing_ontology_terms
            ),
            "allow_text_interpretation": bool(args.allow_text_interpretation),
            "include_annotations": bool(args.include_annotations),
        },
        "persist_debug_output": bool(args.persist_debug_output),
        "existing_data_policy": args.existing_data_policy,
    }


def _resolve_ontology_user_input(args: argparse.Namespace) -> str:
    if args.ontology_user_input:
        return args.ontology_user_input
    with open(args.ontology_user_input_file, "r", encoding="utf-8") as handle:
        return handle.read().strip()


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Run backend E2E pipeline (annotation -> accept -> ontology -> accept) "
            "for a list/range of regest IDs and collect reproducible JSON outputs."
        )
    )
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument(
        "--login", required=True, help="Username or email for /auth/login"
    )
    parser.add_argument(
        "--password",
        default=os.getenv("DATAMODEL_PASSWORD", ""),
        help="Password for /auth/login (or set DATAMODEL_PASSWORD)",
    )
    parser.add_argument(
        "--ids-file", required=True, help="File with IDs or ranges, one per line"
    )
    parser.add_argument("--output-file", required=True, help="Output JSON file path")
    parser.add_argument("--workers", type=int, default=4, help="Concurrent requests")
    parser.add_argument(
        "--timeout-seconds",
        type=float,
        default=1800.0,
        help="Per-request timeout in seconds",
    )

    parser.add_argument("--annotation-model", default=DEFAULT_ANNOTATION_MODEL_NAME)
    parser.add_argument(
        "--annotation-provider", choices=("openai", "google", "kisski", "test"),
    )
    parser.add_argument("--annotation-guideline-version", default="1.5.8")
    parser.add_argument("--annotation-min-version", default=None)
    parser.add_argument("--annotation-top-n", type=int, default=5)
    parser.add_argument("--annotation-example-limit", type=int, default=10)

    parser.add_argument("--ontology-version", required=True)
    parser.add_argument("--ontology-context-version", required=True)
    parser.add_argument("--ontology-model-name", default=DEFAULT_ONTOLOGY_MODEL_NAME)
    parser.add_argument(
        "--ontology-provider", choices=("openai", "google", "kisski", "test"),
    )
    parser.add_argument(
        "--ontology-context-mode",
        choices=("rag", "full_ontology"),
        default="rag",
    )
    parser.add_argument("--ontology-min-example-version", default="1.0.0")
    parser.add_argument(
        "--ontology-user-input",
        default="",
        help="Direct ontology prompt text",
    )
    parser.add_argument(
        "--ontology-user-input-file",
        default="",
        help="Path to a text file containing ontology prompt text",
    )
    parser.add_argument(
        "--use-only-existing-ontology-terms",
        action="store_true",
        help="Enable strict term reuse in ontology generation",
    )
    parser.add_argument(
        "--allow-text-interpretation",
        action="store_true",
        help="Allow OPA to interpret strongly supported implicit text information",
    )
    parser.set_defaults(include_annotations=True)
    parser.add_argument(
        "--include-annotations",
        dest="include_annotations",
        action="store_true",
        help="Run annotation generation/acceptance before ontology generation (default).",
    )
    parser.add_argument(
        "--no-include-annotations",
        dest="include_annotations",
        action="store_false",
        help="Skip annotation stage and generate ontology without annotation context.",
    )
    parser.add_argument(
        "--persist-debug-output",
        action="store_true",
        default=False,
        help="Also persist debug_output/*.json server-side",
    )
    parser.add_argument(
        "--existing-data-policy",
        choices=("reuse", "recreate"),
        default="reuse",
        help="Reuse existing data for matching versions or recreate from scratch.",
    )
    return parser


def run_batch(args: argparse.Namespace) -> int:
    if not args.password:
        raise SystemExit("Missing password. Pass --password or set DATAMODEL_PASSWORD.")

    if bool(args.ontology_user_input) == bool(args.ontology_user_input_file):
        raise SystemExit(
            "Provide exactly one of --ontology-user-input or --ontology-user-input-file."
        )
    if args.include_annotations:
        if not args.annotation_model.strip():
            raise SystemExit(
                "--annotation-model is required when --include-annotations is enabled."
            )
        if not args.annotation_guideline_version.strip():
            raise SystemExit(
                "--annotation-guideline-version is required when --include-annotations is enabled."
            )
    args.ontology_user_input = _resolve_ontology_user_input(args)

    regest_ids = _parse_ids_file(args.ids_file)
    if not regest_ids:
        raise SystemExit("No regest IDs found in ids file.")

    client = ApiClient(
        base_url=args.base_url,
        login=args.login,
        password=args.password,
        timeout_seconds=args.timeout_seconds,
    )

    results: list[dict[str, Any]] = []

    def _run_single(regest_id: str) -> dict[str, Any]:
        started_at = _utc_now_iso()
        started_perf = time.perf_counter()
        payload = _build_request_payload(args, regest_id)
        status_code, response_body = client.run_e2e(payload)
        duration = time.perf_counter() - started_perf

        success = status_code == 200 and bool(response_body.get("success"))
        return {
            "regest_id": regest_id,
            "success": success,
            "http_status": status_code,
            "started_at": started_at,
            "finished_at": _utc_now_iso(),
            "duration_seconds": round(duration, 3),
            "request_payload": payload,
            "response_payload": response_body,
        }

    max_workers = max(1, args.workers)
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {
            executor.submit(_run_single, regest_id): regest_id
            for regest_id in regest_ids
        }
        for future in as_completed(futures):
            regest_id = futures[future]
            try:
                result = future.result()
            except Exception as exc:  # pragma: no cover
                result = {
                    "regest_id": regest_id,
                    "success": False,
                    "http_status": None,
                    "started_at": None,
                    "finished_at": _utc_now_iso(),
                    "duration_seconds": None,
                    "request_payload": _build_request_payload(args, regest_id),
                    "response_payload": {"error": str(exc)},
                }
            results.append(result)
            status = "OK" if result["success"] else "FAIL"
            print(
                f"[{status}] regest_id={regest_id} status={result['http_status']} "
                f"duration={result['duration_seconds']}s"
            )

    results.sort(key=lambda item: item["regest_id"])
    successful = sum(1 for item in results if item["success"])
    failed = len(results) - successful

    output_payload = {
        "created_at": _utc_now_iso(),
        "base_url": args.base_url,
        "workers": max_workers,
        "ids_file": args.ids_file,
        "input_count": len(regest_ids),
        "success_count": successful,
        "failed_count": failed,
        "results": results,
    }

    with open(args.output_file, "w", encoding="utf-8") as output_file:
        json.dump(output_payload, output_file, indent=2, ensure_ascii=False)

    print(
        f"Completed batch run: total={len(regest_ids)} success={successful} "
        f"failed={failed} output='{args.output_file}'"
    )
    return 0 if failed == 0 else 1


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)
    return run_batch(args)
