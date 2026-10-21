"""Cgroup v2 totals and optional JVM heap diagnostics, never Docker's cache-adjusted stat."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    import subprocess


class Docker(Protocol):
    def __call__(self, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]: ...


CGROUP_SNAPSHOT = """set -eu
printf 'current '; cat /sys/fs/cgroup/memory.current
printf 'peak '; cat /sys/fs/cgroup/memory.peak
printf 'limit '; cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.stat
printf 'pid1 '; cat /proc/1/comm
cat /proc/1/status
"""


def cgroup_memory(docker: Docker, name: str) -> dict[str, int | str]:
    output = docker("exec", name, "sh", "-c", CGROUP_SNAPSHOT).stdout
    return parse_snapshot(output)


def parse_snapshot(output: str) -> dict[str, int | str]:
    fields = dict(line.split(maxsplit=1) for line in output.splitlines() if " " in line)
    result: dict[str, int | str] = {
        f"{field}_bytes": int(fields[field]) for field in ("current", "peak", "limit")
    }
    result.update({f"{field}_bytes": int(fields[field]) for field in ("anon", "file", "kernel")})
    result["pid1"] = fields["pid1"].strip()
    for field in ("VmRSS:", "VmHWM:"):
        if field in fields:
            result[field.rstrip(":") + "_bytes"] = int(fields[field].split()[0]) * 1024
    return result


def heap_used_bytes(output: str) -> int | None:
    """Sum Serial/Parallel generation lines or the single G1 heap line, not metaspace."""
    matches = re.findall(
        r"(?mi)^\s*(?!Metaspace\b|class space\b)[^\n]*?\btotal\s+\d+[KMG],"
        r"\s+used\s+(\d+)([KMG])\b",
        output,
    )
    return (
        sum(int(value) * 1024 ** ("KMG".index(unit) + 1) for value, unit in matches)
        if matches
        else None
    )


def jvm_heap(docker: Docker, name: str) -> dict[str, object]:
    probe = docker(
        "exec",
        name,
        "sh",
        "-c",
        "command -v jcmd >/dev/null 2>&1 || exit 127; exec timeout 5 jcmd 1 GC.heap_info",
        check=False,
    )
    return {
        "used_bytes": heap_used_bytes(probe.stdout) if probe.returncode == 0 else None,
        "exit_code": probe.returncode,
        "stdout": probe.stdout,
        "stderr": probe.stderr,
        "note": "GC.heap_info is optional; no forced GC or installed diagnostic packages",
    }
