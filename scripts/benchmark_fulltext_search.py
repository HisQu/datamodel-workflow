#!/usr/bin/env python3
"""Measure the full-text search HTTP endpoint used by the frontend."""

from __future__ import annotations

import argparse
import math
import os
import statistics
import time
from urllib.parse import quote, urlencode

import requests


def _build_url(
    base_url: str,
    query: str,
    *,
    page: int,
    page_size: int,
    branch: str,
    regest_type: str,
    known_total: int | None,
) -> str:
    encoded_query = quote(query, safe="~!*'()-._")
    params: dict[str, str | int] = {
        "page": page,
        "page_size": page_size,
        "branch": branch,
    }
    if regest_type != "all":
        params["regest_type"] = regest_type
    if page > 1 and known_total is not None and known_total > 0:
        params["known_total"] = known_total
    return (
        f"{base_url.rstrip('/')}/api/regests/fulltext/{encoded_query}"
        f"?{urlencode(params)}"
    )


def _percentile_95(samples: list[float]) -> float:
    ordered = sorted(samples)
    return ordered[math.ceil(0.95 * len(ordered)) - 1]


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Measure response times for the frontend full-text search request."
    )
    parser.add_argument("query", help="Search query, e.g. 'Henricus AND Bocholdia'")
    parser.add_argument(
        "--base-url",
        default=os.getenv("DMW_API_BASE_URL", "http://localhost:8000"),
        help="Backend base URL (default: DMW_API_BASE_URL or http://localhost:8000)",
    )
    parser.add_argument("--branch", default="main", help="Ontology branch (default: main)")
    parser.add_argument(
        "--regest-type",
        choices=("all", "raw", "annotated", "ontology"),
        default="all",
        help="Optional result type filter (default: all)",
    )
    parser.add_argument("--page", type=int, default=1, help="Result page (default: 1)")
    parser.add_argument(
        "--page-size", type=int, default=20, help="Results per page (default: 20)"
    )
    parser.add_argument(
        "--known-total",
        type=int,
        help="Known match count for later pages, as sent by the frontend",
    )
    parser.add_argument("--runs", type=int, default=5, help="Measured requests (default: 5)")
    parser.add_argument(
        "--warmup", type=int, default=1, help="Unmeasured warm-up requests (default: 1)"
    )
    parser.add_argument(
        "--timeout", type=float, default=60.0, help="Request timeout in seconds (default: 60)"
    )
    args = parser.parse_args()

    if args.page < 1 or args.page_size < 1:
        parser.error("--page and --page-size must be positive")
    if args.runs < 1 or args.warmup < 0:
        parser.error("--runs must be positive and --warmup cannot be negative")
    if args.timeout <= 0:
        parser.error("--timeout must be positive")

    url = _build_url(
        args.base_url,
        args.query,
        page=args.page,
        page_size=args.page_size,
        branch=args.branch,
        regest_type=args.regest_type,
        known_total=args.known_total,
    )
    timings: list[float] = []

    try:
        with requests.Session() as session:
            total_requests = args.warmup + args.runs
            for request_number in range(1, total_requests + 1):
                started = time.perf_counter()
                response = session.get(url, timeout=args.timeout)
                response.raise_for_status()
                payload = response.json()
                elapsed_ms = (time.perf_counter() - started) * 1000

                is_warmup = request_number <= args.warmup
                if is_warmup:
                    label = "warm-up"
                else:
                    timings.append(elapsed_ms)
                    label = f"run {len(timings)}"

                print(
                    f"{label}: {elapsed_ms:.1f} ms "
                    f"(HTTP {response.status_code}, "
                    f"{len(payload['results'])} results, total {payload['total']})"
                )
    except (requests.RequestException, ValueError, KeyError) as exc:
        parser.exit(1, f"Search request failed: {exc}\n")

    print(
        "Summary: "
        f"min {min(timings):.1f} ms, "
        f"median {statistics.median(timings):.1f} ms, "
        f"p95 {_percentile_95(timings):.1f} ms, "
        f"max {max(timings):.1f} ms "
        f"({len(timings)} measured requests)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
