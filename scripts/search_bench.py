"""Time DMW's one search over HTTP, as the web app asks it (the search guide,
`docs/components/content-search.md`, "Measure").

v1's benchmark carried over (`legacy/dmw/datamodel-workflow` branch
`feature/onboarding-documentation` at `4e80eb6b1`, `scripts/benchmark_fulltext_search.py`):
unmeasured warm-up requests, then measured runs, and per probe the median, p95 and maximum.
It asks `GET /api/projects/{project}/search` of a running server; it holds no corpus and no
probes of any project. A probe file is a JSON list of `{"id": ..., "query": ...}` objects;
`--query` times one query instead.

    python scripts/search_bench.py --server http://localhost:8000 --project <project id> \
        --probes probes.json --runs 5

The bearer token comes from `DMW_API_TOKEN` and is never printed. Standard library only.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import statistics
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote, urlencode

TOKEN_VARIABLE = "DMW_API_TOKEN"


@dataclass(frozen=True, slots=True)
class Probe:
    probe_id: str
    query: str


@dataclass(frozen=True, slots=True)
class Timing:
    probe: Probe
    milliseconds: tuple[float, ...]
    hits: int
    engine: str

    def summary(self) -> str:
        ordered = sorted(self.milliseconds)
        p95 = ordered[math.ceil(0.95 * len(ordered)) - 1]
        return (
            f"{self.probe.probe_id}\t{self.hits} hits\tp50 {statistics.median(ordered):.1f} ms"
            f"\tp95 {p95:.1f} ms\tmax {ordered[-1]:.1f} ms\t{self.engine}\t{self.probe.query}"
        )


def search_url(arguments: argparse.Namespace, query: str) -> str:
    parameters: list[tuple[str, str]] = [("query", query), ("limit", str(arguments.limit))]
    parameters += [("corpus", corpus) for corpus in arguments.corpus]
    if arguments.segment_type:
        parameters.append(("segment_type", arguments.segment_type))
    project = quote(arguments.project, safe="")
    base = arguments.server.rstrip("/")
    return f"{base}/api/projects/{project}/search?{urlencode(parameters)}"


def timed_request(url: str, token: str | None, timeout: float) -> tuple[float, dict[str, object]]:
    request = urllib.request.Request(url, headers={"Accept": "application/json"})  # noqa: S310 - the given server
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    started = time.perf_counter()
    with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310 - the given server
        payload = json.loads(response.read())
    return (time.perf_counter() - started) * 1000, payload


def timing(arguments: argparse.Namespace, probe: Probe, token: str | None) -> Timing:
    url = search_url(arguments, probe.query)
    measured: list[float] = []
    payload: dict[str, object] = {}
    for number in range(arguments.warmup + arguments.runs):
        milliseconds, payload = timed_request(url, token, arguments.timeout)
        if number >= arguments.warmup:
            measured.append(milliseconds)
    hits = payload.get("hits")
    engine = payload.get("engine")
    return Timing(
        probe,
        tuple(measured),
        len(hits) if isinstance(hits, list) else 0,
        str(engine.get("engine")) if isinstance(engine, dict) else "?",
    )


def probes_of(arguments: argparse.Namespace) -> list[Probe]:
    if arguments.query is not None:
        return [Probe("query", arguments.query)]
    listed = json.loads(Path(arguments.probes).read_text(encoding="utf-8"))
    return [Probe(str(entry["id"]), str(entry["query"])) for entry in listed]


def parsed_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--server", required=True, help="the server's base URL")
    parser.add_argument("--project", required=True, help="the project ID searched")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--probes", help="a JSON list of {id, query}")
    source.add_argument("--query", help="one query instead of a probe file")
    parser.add_argument("--corpus", action="append", default=[], help="a corpus ID; repeatable")
    parser.add_argument("--segment-type", help="only segments of this type")
    parser.add_argument("--limit", type=int, default=20, help="hits per request (default 20)")
    parser.add_argument("--runs", type=int, default=5, help="measured requests (default 5)")
    parser.add_argument("--warmup", type=int, default=1, help="unmeasured requests (default 1)")
    parser.add_argument("--timeout", type=float, default=60.0, help="seconds per request")
    arguments = parser.parse_args()
    if arguments.runs < 1 or arguments.warmup < 0 or arguments.limit < 1:
        parser.error("--runs and --limit must be positive, --warmup not negative")
    return arguments


def main() -> int:
    arguments = parsed_arguments()
    token = os.environ.get(TOKEN_VARIABLE)
    for probe in probes_of(arguments):
        try:
            print(timing(arguments, probe, token).summary())
        except urllib.error.HTTPError as error:
            print(f"{probe.probe_id}\tHTTP {error.code}\t{probe.query}", file=sys.stderr)
            return 1
        except (urllib.error.URLError, TimeoutError) as error:
            print(f"{probe.probe_id}\tthe server did not answer: {error}", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
