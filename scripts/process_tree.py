# ruff: noqa: S603
"""A command and every process it starts: one way to stop them all, and their CPU seconds
together. The scripts' one owner of stopping a tree (M7): the gate's phases, Docker commands
(docker_command.py) and the sandbox's services and seed commands all start theirs here.

On Windows the command starts suspended and joins a job object of its own before it runs, so
every process it starts joins too (`docker` and the `docker compose` plugin it starts); the
job's accounting sums their CPU time. On POSIX it leads a session of its own, and `wait4`
reports its CPU with that of the descendants it waited for. Containers run in Docker's VM,
outside any tree: gate_runner/watch.py samples them. Measuring never fails the gate: a tree
that could not be measured reports None. Standard library only."""

from __future__ import annotations

import contextlib
import os
import signal
import subprocess
import sys
import time
from typing import IO, TYPE_CHECKING, Final

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from pathlib import Path

CREATE_SUSPENDED: Final = 0x4
PROCESS_TERMINATE: Final = 0x0001
PROCESS_SET_QUOTA: Final = 0x0100
PROCESS_SUSPEND_RESUME: Final = 0x0800
JOB_BASIC_ACCOUNTING: Final = 1
"""JobObjectBasicAccountingInformation."""
TICKS_PER_SECOND: Final = 10_000_000
"""Windows counts CPU time in 100 ns ticks."""
STOP_GRACE_SECONDS: Final = 10
"""On POSIX, how long a stopped command has after SIGTERM to end before its session is killed:
`docker stop`'s default, and the sandbox services' wait before this primitive killed them."""
STOP_POLL_SECONDS: Final = 0.05
"""How often a stop looks whether the command has ended within its grace."""


type Stream = IO[str] | IO[bytes] | int | None
"""A stream as subprocess takes it: a file, PIPE, DEVNULL, STDOUT, or None for the caller's own."""


class ProcessTree:
    """`subprocess.Popen` with its descendants, in bytes: by default stdin closed, stdout piped
    and stderr into stdout."""

    def __init__(  # noqa: PLR0913 - Popen's own streams
        self,
        argv: Sequence[str],
        cwd: Path | None = None,
        env: Mapping[str, str] | None = None,
        *,
        stdin: Stream = subprocess.DEVNULL,
        stdout: Stream = subprocess.PIPE,
        stderr: Stream = subprocess.STDOUT,
    ) -> None:
        self.cpu_seconds: float | None = None
        self._job: int | None = None
        options: dict[str, object] = {"stdin": stdin, "stdout": stdout, "stderr": stderr}
        if sys.platform == "win32":
            options["creationflags"] = CREATE_SUSPENDED
        else:
            options["start_new_session"] = True
        self.process: subprocess.Popen[bytes] = subprocess.Popen(
            list(argv),
            cwd=cwd,
            env=None if env is None else dict(env),
            bufsize=0,
            **options,  # type: ignore[call-overload]
        )
        if sys.platform == "win32":
            self._job = _windows_join_new_job(self.process.pid)
            if self._job is None:
                self._end()
                message = (
                    f"`{argv[0]}` could not join a job of its own, so what it starts could not "
                    "be stopped with it; it was ended before it ran"
                )
                raise OSError(message)

    def wait(self) -> int:
        """The exit code, once the command has ended; its tree's CPU seconds are then known."""
        if sys.platform == "win32":
            code = self.process.wait()
            if self._job is not None:
                self.cpu_seconds = _windows_job_cpu_seconds(self._job)
            self._close_job()
        else:
            _pid, status, usage = os.wait4(self.process.pid, 0)
            code = self.process.returncode = os.waitstatus_to_exitcode(status)
            self.cpu_seconds = usage.ru_utime + usage.ru_stime
        return code

    def communicate(self, seconds: float, given: bytes | None = None) -> tuple[bytes, bytes]:
        """What it wrote to its pipes, `given` sent to its stdin, once it ends within `seconds`.
        Past them, or on any exception while it runs (a step's stop), the whole tree is killed
        at once (no grace: its deadline was the grace) and the command reaped first, its pipes
        closed unread; then subprocess.TimeoutExpired or that exception goes on. Unmeasured: its
        CPU seconds stay None."""
        try:
            output, errors = self.process.communicate(given, timeout=seconds)
        except BaseException:
            self._end()
            raise
        finally:
            self._close_job()
        return output or b"", errors or b""

    def stop(self) -> None:
        """End the command and everything it started, as Docker and systemd stop a service;
        quietly, if it has ended already. On POSIX its session is asked first (SIGTERM): once
        the command has ended, or STOP_GRACE_SECONDS have passed, the tree is killed. The
        command itself is never reaped here: its owner's wait does that, perhaps on another
        thread."""
        try:
            if sys.platform != "win32":
                with contextlib.suppress(OSError):
                    os.killpg(self.process.pid, signal.SIGTERM)
                    _await_end(self.process.pid, STOP_GRACE_SECONDS)
        finally:
            self.kill()

    def kill(self) -> None:
        """Kill the command and everything it started at once: its job on Windows, its session
        on POSIX (SIGKILL). Quietly, if it has ended already."""
        with contextlib.suppress(OSError):
            if sys.platform != "win32":
                os.killpg(self.process.pid, signal.SIGKILL)
            elif self._job is not None:
                _windows().TerminateJobObject(self._job, 1)
            else:
                self.process.kill()

    def _end(self) -> None:
        """Killed and reaped, its pipes closed unread (a survivor's too)."""
        self.kill()
        self.process.wait()
        for pipe in (self.process.stdin, self.process.stdout, self.process.stderr):
            if pipe is not None:
                pipe.close()

    def _close_job(self) -> None:
        if sys.platform == "win32" and self._job is not None:
            _windows().CloseHandle(self._job)
            self._job = None


# POSIX only: mypy, run as win32 too, skips this block (just check-scripts-types).
if sys.platform != "win32":

    def _await_end(pid: int, seconds: float) -> None:
        """Until our child `pid` has ended, at most `seconds`, without reaping it (WNOWAIT): its
        owner's wait still gets its exit. Not a pidfd: a wait on one sat out the whole grace
        on the fleet, for a command that had ended at once (3 Dec)."""
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            try:
                if os.waitid(os.P_PID, pid, os.WEXITED | os.WNOHANG | os.WNOWAIT) is not None:
                    return
            except ChildProcessError:
                return  # reaped already, by its owner
            time.sleep(STOP_POLL_SECONDS)


# Windows only: mypy, run as linux too, skips this block (just check-scripts-types).
if sys.platform == "win32":
    import ctypes
    from ctypes import wintypes

    def _windows() -> ctypes.WinDLL:
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateJobObjectW.restype = wintypes.HANDLE
        kernel32.CreateJobObjectW.argtypes = (ctypes.c_void_p, wintypes.LPCWSTR)
        kernel32.OpenProcess.restype = wintypes.HANDLE
        kernel32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
        kernel32.AssignProcessToJobObject.argtypes = (wintypes.HANDLE, wintypes.HANDLE)
        kernel32.TerminateJobObject.argtypes = (wintypes.HANDLE, wintypes.UINT)
        kernel32.QueryInformationJobObject.argtypes = (
            wintypes.HANDLE,
            ctypes.c_int,
            ctypes.c_void_p,
            wintypes.DWORD,
            ctypes.c_void_p,
        )
        kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
        return kernel32


    def _windows_join_new_job(pid: int) -> int | None:
        """Put the suspended process in a new job and only then let it run; the job, or None if
        it could not join one: it then stays suspended for its caller to end."""
        kernel32 = _windows()
        access = PROCESS_TERMINATE | PROCESS_SET_QUOTA | PROCESS_SUSPEND_RESUME
        handle = kernel32.OpenProcess(access, False, pid)  # noqa: FBT003 - Win32 BOOL
        if not handle:
            return None
        try:
            job = kernel32.CreateJobObjectW(None, None)
            if not job:
                return None
            if not kernel32.AssignProcessToJobObject(job, handle):
                kernel32.CloseHandle(job)
                return None
            ctypes.WinDLL("ntdll").NtResumeProcess(ctypes.c_void_p(handle))
            return int(job)
        finally:
            kernel32.CloseHandle(handle)


    def _windows_job_cpu_seconds(job: int) -> float | None:
        class Accounting(ctypes.Structure):
            _fields_ = (
                ("total_user", ctypes.c_longlong),
                ("total_kernel", ctypes.c_longlong),
                ("period_user", ctypes.c_longlong),
                ("period_kernel", ctypes.c_longlong),
                ("rest", ctypes.c_ulong * 4),
            )

        accounting = Accounting()
        size = ctypes.sizeof(accounting)
        if not _windows().QueryInformationJobObject(
            job, JOB_BASIC_ACCOUNTING, ctypes.byref(accounting), size, None
        ):
            return None
        return float(accounting.total_user + accounting.total_kernel) / TICKS_PER_SECOND
