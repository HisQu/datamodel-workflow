"""dmw_tool_launcher: starts a reviewed Python tool inside the limits of its run (processes.md
P-6). The connector runs `python -I -B -X utf8 dmw_tool_launcher.py <tool file>` in the
tool's locked environment, with an empty environment except the variables below.

Before the tool's first line runs, this file:

1. ends the process when the connector's end of stdin closes (CN-12);
2. caps memory: on Windows a job object limits the process's committed memory and allows
   no child process; elsewhere `RLIMIT_AS` limits its address space;
3. installs an audit hook (PEP 578) that refuses, by declaration, what the run was not
   granted: reading outside the run folder, the tool's environment and an opted-in
   workspace; writing outside `out/` (and a workspace opted in for writing); starting
   processes; opening network sockets.

Honest limits: Python has no permission model like Node's. The audit hook is a guard for
reviewed code, not a sandbox: native code, `ctypes` and file descriptors obtained before
it can go around it, and links are not resolved. Review stays the boundary (ADR-0015).
The job object is enforced by Windows; `RLIMIT_AS` is not enforced on macOS.

    DMW_RUN_FOLDER               the run folder
    DMW_MEMORY_LIMIT_MEGABYTES   the run's memory limit
    DMW_READ_PATHS               JSON list of folders the tool may read besides Python's own
    DMW_WRITE_PATHS              JSON list of folders the tool may write
"""

from __future__ import annotations

import json
import os
import runpy
import sys
import threading
from typing import Final

ACCESS_DENIED_MARKER: Final = "DMW_ACCESS_DENIED"
"""In every refusal's message, so the connector reports `access_denied`."""
CONNECTOR_GONE_EXIT_CODE: Final = 70
_WRITE_FLAGS: Final = os.O_WRONLY | os.O_RDWR | os.O_APPEND | os.O_CREAT | os.O_TRUNC
_PROCESS_EVENTS: Final = frozenset(
    {
        "subprocess.Popen",
        "os.system",
        "os.exec",
        "os.spawn",
        "os.posix_spawn",
        "os.startfile",
        "os.fork",
        "os.forkpty",
        "_winapi.CreateProcess",
        "pty.spawn",
    }
)
_NETWORK_EVENTS: Final = frozenset(
    {"socket.connect", "socket.bind", "socket.sendto", "socket.sendmsg", "socket.getaddrinfo"}
)
_WRITE_EVENTS: Final = {
    "os.mkdir": 1,
    "os.remove": 1,
    "os.rmdir": 1,
    "os.truncate": 1,
    "os.chmod": 1,
    "os.utime": 1,
    "os.rename": 2,
    "os.link": 2,
    "os.symlink": 2,
    "shutil.copyfile": 2,
    "shutil.copytree": 2,
    "shutil.move": 2,
    "shutil.rmtree": 1,
}
"""Event → how many leading path arguments it writes (for two, source and target)."""
_READ_EVENTS: Final = frozenset({"os.listdir", "os.scandir"})


def main() -> None:
    tool_file = sys.argv[1]
    run_folder = os.environ["DMW_RUN_FOLDER"]
    _end_when_the_connector_goes()
    _limit_memory(int(os.environ["DMW_MEMORY_LIMIT_MEGABYTES"]) * 1024 * 1024)
    granted_reads = json.loads(os.environ["DMW_READ_PATHS"])
    granted_writes = json.loads(os.environ["DMW_WRITE_PATHS"])
    python_folders = {sys.prefix, sys.base_prefix, sys.exec_prefix, sys.base_exec_prefix}
    sys.path.insert(0, run_folder)
    sys.argv = [tool_file]
    sys.addaudithook(
        _Guard(
            reads=[*granted_reads, *granted_writes, run_folder, *python_folders],
            writes=granted_writes,
        )
    )
    runpy.run_path(tool_file, run_name="__main__")


def _end_when_the_connector_goes() -> None:
    # The raw descriptor, not sys.stdin: a daemon thread blocked in a buffered read holds
    # the buffer's lock, and the interpreter then cannot shut down cleanly.
    descriptor = sys.stdin.fileno()

    def watch() -> None:
        try:
            while os.read(descriptor, 65536):
                pass
        finally:
            os._exit(CONNECTOR_GONE_EXIT_CODE)

    threading.Thread(target=watch, name="dmw-connector-watch", daemon=True).start()


def _limit_memory(limit_bytes: int) -> None:
    if sys.platform == "win32":
        _limit_with_a_job_object(limit_bytes)
    else:
        import resource  # noqa: PLC0415 - POSIX only

        resource.setrlimit(resource.RLIMIT_AS, (limit_bytes, limit_bytes))


def _limit_with_a_job_object(limit_bytes: int) -> None:
    import ctypes  # noqa: PLC0415 - Windows only
    from ctypes import wintypes  # noqa: PLC0415

    class IoCounters(ctypes.Structure):
        _fields_ = [
            (name, ctypes.c_ulonglong)
            for name in (
                "ReadOperationCount",
                "WriteOperationCount",
                "OtherOperationCount",
                "ReadTransferCount",
                "WriteTransferCount",
                "OtherTransferCount",
            )
        ]

    class BasicLimits(ctypes.Structure):
        _fields_ = [
            ("PerProcessUserTimeLimit", ctypes.c_int64),
            ("PerJobUserTimeLimit", ctypes.c_int64),
            ("LimitFlags", wintypes.DWORD),
            ("MinimumWorkingSetSize", ctypes.c_size_t),
            ("MaximumWorkingSetSize", ctypes.c_size_t),
            ("ActiveProcessLimit", wintypes.DWORD),
            ("Affinity", ctypes.c_size_t),
            ("PriorityClass", wintypes.DWORD),
            ("SchedulingClass", wintypes.DWORD),
        ]

    class ExtendedLimits(ctypes.Structure):
        _fields_ = [
            ("BasicLimitInformation", BasicLimits),
            ("IoInfo", IoCounters),
            ("ProcessMemoryLimit", ctypes.c_size_t),
            ("JobMemoryLimit", ctypes.c_size_t),
            ("PeakProcessMemoryUsed", ctypes.c_size_t),
            ("PeakJobMemoryUsed", ctypes.c_size_t),
        ]

    job_memory_limit = 0x200
    active_process_limit = 0x8
    extended_limit_information = 9
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateJobObjectW.restype = wintypes.HANDLE
    kernel32.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
    kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    kernel32.SetInformationJobObject.argtypes = [
        wintypes.HANDLE,
        ctypes.c_int,
        ctypes.c_void_p,
        wintypes.DWORD,
    ]
    kernel32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    job = kernel32.CreateJobObjectW(None, None)
    limits = ExtendedLimits()
    limits.BasicLimitInformation.LimitFlags = job_memory_limit | active_process_limit
    limits.BasicLimitInformation.ActiveProcessLimit = 1
    limits.JobMemoryLimit = limit_bytes
    if not job or not kernel32.SetInformationJobObject(
        job, extended_limit_information, ctypes.byref(limits), ctypes.sizeof(limits)
    ):
        message = f"The memory limit could not be set (error {ctypes.get_last_error()})."
        raise OSError(message)
    if not kernel32.AssignProcessToJobObject(job, kernel32.GetCurrentProcess()):
        message = f"The memory limit could not be applied (error {ctypes.get_last_error()})."
        raise OSError(message)


class _Guard:
    """The audit hook: refuses what the run was not granted, by declaration."""

    def __init__(self, *, reads: list[str], writes: list[str]) -> None:
        self._reads = [_normalised(path) for path in reads]
        self._writes = [_normalised(path) for path in writes]
        self._checking = threading.local()

    def __call__(self, event: str, arguments: tuple[object, ...]) -> None:
        if getattr(self._checking, "active", False):
            return
        self._checking.active = True
        try:
            self._check(event, arguments)
        finally:
            self._checking.active = False

    def _check(self, event: str, arguments: tuple[object, ...]) -> None:
        if event in _PROCESS_EVENTS:
            _deny(f"starting a process ({event})")
        if event in _NETWORK_EVENTS:
            _deny(f"network access ({event})")
        if event == "open":
            path, mode, flags = (*arguments, None, None, None)[:3]
            writes = (isinstance(mode, str) and any(c in mode for c in "wax+")) or (
                isinstance(flags, int) and flags & _WRITE_FLAGS != 0
            )
            self._check_path(path, write=writes, event=event)
        elif event in _READ_EVENTS and arguments:
            self._check_path(arguments[0], write=False, event=event)
        elif event in _WRITE_EVENTS:
            for path in arguments[: _WRITE_EVENTS[event]]:
                self._check_path(path, write=True, event=event)

    def _check_path(self, path: object, *, write: bool, event: str) -> None:
        if not isinstance(path, str | bytes | os.PathLike):
            return  # a file descriptor: opened before, under these rules
        location = _normalised(os.fsdecode(path))
        allowed = self._writes if write else self._reads
        if not any(location == root or location.startswith(root + os.sep) for root in allowed):
            _deny(f"{'writing' if write else 'reading'} {location} ({event})")


def _normalised(path: str) -> str:
    return os.path.normcase(os.path.abspath(path))


def _deny(what: str) -> None:
    message = f"{ACCESS_DENIED_MARKER}: the run was not granted {what}."
    raise PermissionError(message)


if __name__ == "__main__":
    main()
