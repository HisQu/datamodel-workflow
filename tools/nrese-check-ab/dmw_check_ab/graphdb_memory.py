"""Internal resident-server memory profile; five cases, fresh containers, one shared core."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import override

from dmw_check_ab.cases import build_case, measured_case_ids
from dmw_check_ab.container_memory import cgroup_memory, jvm_heap
from dmw_check_ab.dmw_side import run_dmw
from dmw_check_ab.graphdb import run_graphdb
from dmw_check_ab.graphdb_daytime import nrese_server
from dmw_check_ab.graphdb_server import GraphdbServer
from dmw_check_ab.nrese_draft import run_draft
from dmw_check_ab.nrese_repository import run_repository
from dmw_check_ab.results import Cost

MIB = 1024 * 1024


class MemoryGraphdbServer(GraphdbServer):
    def __init__(self, license_path: str) -> None:
        super().__init__("ontotext/graphdb:11.5.1", license_path)
        self.observations: dict[str, object] = {}
        self.idle: dict[str, int | str] = {}
        self.after: dict[str, int | str] = {}

    @override
    def create(self, repo: str, *, shacl: bool = False) -> None:
        super().create(repo, shacl=shacl)
        self.idle = cgroup_memory(self.docker, self.name)
        self.observations["idle_after_repository_creation"] = self.idle
        self.observations["idle_heap"] = jvm_heap(self.docker, self.name)
        reset = self.docker(
            "exec",
            self.name,
            "sh",
            "-c",
            "printf 0 > /sys/fs/cgroup/memory.peak",
            check=False,
        )
        self.observations["reset_probe"] = {
            "exit_code": reset.returncode,
            "stderr": reset.stderr,
            "used": False,
            "note": "fresh container per case/variant; lifetime peak is reported",
        }

    @override
    def delete(self, repo: str) -> None:
        # Before repository deletion: cleanup must not inflate the case's reported peak.
        self.after = cgroup_memory(self.docker, self.name)
        self.observations["after_checks_before_cleanup"] = self.after
        super().delete(repo)


def graphdb_memory(case_id: str, license_path: str, out: Path, *, extra: bool) -> dict[str, object]:
    with MemoryGraphdbServer(license_path) as server:
        server.observations["after_startup"] = cgroup_memory(server.docker, server.name)
        measured = run_graphdb(server, case_id, out, dmw_extra_rules=extra)
        # Preserve the meaning of Cost.peak_mib: process RSS, not container total.
        if str(server.after["pid1"]).startswith("java"):
            peak = server.after.get("VmHWM_bytes")
            idle = server.idle.get("VmRSS_bytes")
            measured = measured.model_copy(
                update={
                    "cost": Cost(
                        wall_seconds=measured.cost.wall_seconds,
                        peak_mib=int(peak) / MIB if peak is not None else None,
                        baseline_mib=int(idle) / MIB if idle is not None else None,
                    )
                }
            )
        return {"run": measured.model_dump(), "memory": server.observations}


def nrese_memory(binary: Path, case_id: str, arm: str) -> dict[str, object]:
    case = build_case(case_id)
    with nrese_server(binary, arm) as server:
        idle = cgroup_memory(server._docker, server.name)  # noqa: SLF001 - same harness probe
        measured = run_draft(server, case, 1) if arm == "draft" else run_repository(server, case)
        after = cgroup_memory(server._docker, server.name)  # noqa: SLF001
        return {
            "run": measured.model_dump(),
            "memory": {
                "idle_after_startup": idle,
                "after_checks_before_cleanup": after,
            },
        }


def save(out: Path, result: dict[str, object]) -> None:
    (out / "memory.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--license-path", required=True)
    parser.add_argument("--nrese-binary", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    options = parser.parse_args()
    out: Path = options.out
    out.mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, object]] = []
    result: dict[str, object] = {
        "visibility": "internal, not for publication",
        "cases": rows,
        "conditions": "daytime, shared host, indicative; 1 CPU; serial arms; container cap 3 GiB",
        "graphdb_heap_cap_mib": 1536,
        "peak_scope": "fresh container per case/variant, includes startup, repository and probes",
        "idle_scope": "resident server immediately after startup and repository creation; no GC",
    }
    for case_id in measured_case_ids():
        sys.stderr.write(f"DMW {case_id}\n")
        row: dict[str, object] = {
            "case_id": case_id,
            "dmw": run_dmw(case_id, "engine", 1).model_dump(),
        }
        rows.append(row)
        for side, extra in (("stock", False), ("with_dmw_rules", True)):
            sys.stderr.write(f"GraphDB {side} {case_id}\n")
            folder = out / side
            folder.mkdir(exist_ok=True)
            row[side] = graphdb_memory(case_id, options.license_path, folder, extra=extra)
            save(out, result)
        for arm in ("draft", "repository"):
            sys.stderr.write(f"NRESE {arm} {case_id}\n")
            row[f"nrese_{arm}"] = nrese_memory(options.nrese_binary, case_id, arm)
            save(out, result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
