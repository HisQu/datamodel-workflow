"""Owner-authorized daytime, shared host, indicative comparison. Internal only."""

from __future__ import annotations

import argparse
import os
import platform
import sys
from pathlib import Path
from typing import TYPE_CHECKING

from dmw_check_ab.cases import build_case, case_ids
from dmw_check_ab.dmw_side import run_dmw
from dmw_check_ab.graphdb import run_graphdb, write_result
from dmw_check_ab.graphdb_rules import dmw_unsatisfiable_queries
from dmw_check_ab.graphdb_server import GraphdbServer
from dmw_check_ab.harness import failed_run
from dmw_check_ab.nrese_draft import run_draft
from dmw_check_ab.nrese_repository import run_repository
from dmw_check_ab.nrese_server import CONTAINER_PREFIX, NreseServer

if TYPE_CHECKING:
    from dmw_check_ab.cases import Case
    from dmw_check_ab.results import SideRun


def nrese_server(binary: Path, arm: str) -> NreseServer:
    """The same one-core, 3 GiB cached-binary server for timing and memory probes."""
    arguments: tuple[str, ...] = (
        "--cpus",
        "1",
        "--env",
        "RAYON_NUM_THREADS=1",
        "--env",
        "NRESE_BIND_ADDR=0.0.0.0:8080",
        "--mount",
        f"type=bind,source={binary.parent},target=/nrese-bin,readonly",
        "--entrypoint",
        "/bin/sh",
    )
    if "FLEET_SLICE" in os.environ:
        arguments += ("--cgroup-parent", os.environ["FLEET_SLICE"])
    return NreseServer(
        "ubuntu:24.04",
        f"{CONTAINER_PREFIX}-h33-day-{arm}",
        memory_limit="3g",
        docker_arguments=arguments,
        command=("-c", f"exec /nrese-bin/{binary.name}"),
    )


def nrese_arm(binary: Path, arm: str, case: Case) -> SideRun:
    with nrese_server(binary, arm) as server:
        return run_draft(server, case, 1) if arm == "draft" else run_repository(server, case)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--license-path", required=True)
    parser.add_argument("--nrese-binary", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    options = parser.parse_args()
    out: Path = options.out
    out.mkdir(parents=True, exist_ok=True)
    rows: dict[str, dict[str, object]] = {}
    result: dict[str, object] = {
        "visibility": "internal, not for publication",
        "conditions": "daytime, shared host, indicative",
        "host": platform.platform(),
        "limits": "1 CPU; serial arms; each container 3 GiB",
        "dmw_extra_queries": [
            {"rule": name, "focus": focus, "query": query}
            for name, focus, query in dmw_unsatisfiable_queries()
        ],
    }
    for case_id in case_ids():
        sys.stderr.write(f"DMW {case_id}\n")
        rows[case_id] = {"case_id": case_id, "dmw": run_dmw(case_id, "engine", 1).model_dump()}
    result["cases"] = list(rows.values())
    write_result(out, result, functional=False)
    with GraphdbServer("ontotext/graphdb:11.5.1", options.license_path) as server:
        result["graphdb_image_id"] = server.docker(
            "image", "inspect", "--format", "{{.Id}}", server.image
        ).stdout.strip()
        for case_id, row in rows.items():
            for side, extra in (("stock", False), ("with_dmw_rules", True)):
                sys.stderr.write(f"GraphDB {side} {case_id}\n")
                folder = out / side
                folder.mkdir(exist_ok=True)
                try:
                    measured = run_graphdb(server, case_id, folder, dmw_extra_rules=extra)
                except Exception as error:  # noqa: BLE001 - failures remain visible
                    measured = failed_run(case_id, f"graphdb-{side}", error)
                row[side] = measured.model_dump()
                write_result(out, result, functional=False)
    # No competitor remains running beside another competitor's measured work.
    for case_id, row in rows.items():
        case = build_case(case_id)
        for side in ("draft", "repository"):
            sys.stderr.write(f"NRESE {side} {case_id}\n")
            try:
                measured = nrese_arm(options.nrese_binary, side, case)
            except Exception as error:  # noqa: BLE001 - a failed arm is not a missing result
                measured = failed_run(case_id, f"nrese-{side}", error)
            row[f"nrese_{side}"] = measured.model_dump()
            write_result(out, result, functional=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
