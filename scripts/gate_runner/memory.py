# ruff: noqa: T201
"""What a gate job uses of memory, measured while it runs and printed at its end: the host's
available memory, whose fall holds the job's containers and other work too, and, on Linux, the
job's own memory cgroup, which holds only the step's processes and is what the fleet's limit
kills by. A lane's ram_gb comes from these (plan.py)."""

from __future__ import annotations

import contextlib
import sys
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, ClassVar, Final

if TYPE_CHECKING:
    from collections.abc import Iterator

SAMPLE_SECONDS: Final = 2
CGROUPS: Final = Path("/sys/fs/cgroup")
SELF_CGROUP: Final = Path("/proc/self/cgroup")
GIB: Final = 2**30


def available_memory_gb() -> float:
    """The host's available memory: what the fleet's own probe reads (MemAvailable; on Windows,
    free and standby pages), so Docker's and WSL's VMs count as used."""
    if sys.platform == "win32":
        import ctypes  # noqa: PLC0415 - platform-specific

        class MemoryStatus(ctypes.Structure):
            _fields_: ClassVar = [
                ("length", ctypes.c_ulong),
                ("load", ctypes.c_ulong),
                ("total_physical", ctypes.c_ulonglong),
                ("available_physical", ctypes.c_ulonglong),
                ("rest", ctypes.c_ulonglong * 5),
            ]

        status = MemoryStatus(length=ctypes.sizeof(MemoryStatus))
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
        available_bytes = float(status.available_physical)
    else:
        with Path("/proc/meminfo").open(encoding="ascii") as meminfo:
            line = next(line for line in meminfo if line.startswith("MemAvailable:"))
        available_bytes = float(line.split()[1]) * 1024
    return available_bytes / GIB


def job_cgroup(cgroups: Path = CGROUPS, self_cgroup: Path = SELF_CGROUP) -> Path | None:
    """This process's cgroup (v2) folder, or None where there is none to read (Windows, v1)."""
    try:
        lines = self_cgroup.read_text(encoding="ascii").splitlines()
    except OSError:
        return None
    if (line := next((line for line in lines if line.startswith("0::")), None)) is None:
        return None
    folder = cgroups / line.removeprefix("0::").lstrip("/")
    return folder if (folder / "memory.current").is_file() else None


@dataclass(slots=True)
class CgroupMemory:
    """The job cgroup's memory: the kernel's peak, the limit nearest above it, and the largest
    anonymous and shared (tmpfs) memory sampled, which tell a process's growth from files."""

    folder: Path
    anon_gib: float = 0.0
    shmem_gib: float = 0.0

    def sample(self) -> None:
        with contextlib.suppress(OSError, ValueError):
            stat = dict(
                line.split() for line in (self.folder / "memory.stat").read_text().splitlines()
            )
            self.anon_gib = max(self.anon_gib, int(stat["anon"]) / GIB)
            self.shmem_gib = max(self.shmem_gib, int(stat["shmem"]) / GIB)

    def peak_gib(self) -> float | None:
        with contextlib.suppress(OSError, ValueError):
            return int((self.folder / "memory.peak").read_text()) / GIB
        return None

    def limit_gib(self) -> float | None:
        """The memory.max nearest the job's cgroup, itself or a parent, that is set."""
        folder = self.folder
        while folder.is_relative_to(CGROUPS) and folder != CGROUPS:
            with contextlib.suppress(OSError, ValueError):
                if (value := (folder / "memory.max").read_text().strip()) != "max":
                    return int(value) / GIB
            folder = folder.parent
        return None

    def summary(self) -> str:
        peak, limit = self.peak_gib(), self.limit_gib()
        of = f" of a {limit:.1f} GB limit" if limit is not None else ", no limit set"
        peaked = f"{peak:.1f} GB peak{of}" if peak is not None else f"no peak to read{of}"
        return (
            f"Job memory (its cgroup: the step's processes, not the containers): {peaked}; "
            f"at most {self.anon_gib:.1f} GB anonymous and {self.shmem_gib:.1f} GB shared "
            f"(tmpfs), sampled."
        )


@dataclass(slots=True)
class Samples:
    host: list[float] = field(default_factory=list)
    job: CgroupMemory | None = None

    def take(self) -> None:
        self.host.append(available_memory_gb())
        if self.job is not None:
            self.job.sample()


@contextlib.contextmanager
def memory_sampled(cgroup: Path | None = None) -> Iterator[None]:
    """Sample the host's available memory and the job's cgroup while the gate runs, then print
    the host's peak rise (other work on the host counts too) and the job's own peak."""
    folder = cgroup if cgroup is not None else job_cgroup()
    samples = Samples(job=None if folder is None else CgroupMemory(folder))
    samples.take()
    stop = threading.Event()

    def sample() -> None:
        while not stop.wait(SAMPLE_SECONDS):
            samples.take()

    sampler = threading.Thread(target=sample, daemon=True)
    sampler.start()
    try:
        yield
    finally:
        stop.set()
        sampler.join()
        host = samples.host
        print(
            f"\nHost memory during the gate: {host[0] - min(host):.1f} GB peak rise "
            f"(available {host[0]:.1f} GB at the start, {min(host):.1f} GB at the lowest; "
            f"{len(host)} samples, every {SAMPLE_SECONDS} s).",
            flush=True,
        )
        if samples.job is not None:
            print(samples.job.summary(), flush=True)
