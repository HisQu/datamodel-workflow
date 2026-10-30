# ruff: noqa: S603
"""A command and every process it starts: their CPU seconds together, and a way to stop all.

On Windows the command starts suspended and joins a job object of its own before it runs, so
every process it starts joins too; the job's accounting sums their CPU time. On POSIX it leads
a session of its own, and `wait4` reports its CPU with that of the descendants it waited for.
Containers run in Docker's VM, outside any tree: watch.py samples them. Measuring never fails
the gate: a tree that could not be measured reports None."""

from __future__ import annotations

import os
import signal
import subprocess
import sys
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from pathlib import Path

CREATE_SUSPENDED: Final = 0x4
PROCESS_TERMINATE: Final = 0x0001
PROCESS_SET_QUOTA: Final = 0x0100
PROCESS_SUSPEND_RESUME: Final = 0x0800
JOB_BASIC_ACCOUNTING: Final = 1
"""JobObjectBasicAccountingInformation."""
TICKS_PER_SECOND: Final = 10_000_000
"""Windows counts CPU time in 100 ns ticks."""


class ProcessTree:
    """`subprocess.Popen` with its descendants: stdin closed, stdout piped, stderr to stdout."""

    def __init__(self, argv: list[str], cwd: Path, env: dict[str, str] | None) -> None:
        self.cpu_seconds: float | None = None
        self._job: int | None = None
        options: dict[str, object] = {}
        if sys.platform == "win32":
            options["creationflags"] = CREATE_SUSPENDED
        else:
            options["start_new_session"] = True
        self.process: subprocess.Popen[bytes] = subprocess.Popen(
            argv,
            cwd=cwd,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            bufsize=0,
            **options,  # type: ignore[call-overload]
        )
        if sys.platform == "win32":
            self._job = _windows_join_new_job(self.process.pid)

    def wait(self) -> int:
        """The exit code, once the command has ended; its tree's CPU seconds are then known."""
        if sys.platform == "win32":
            code = self.process.wait()
            if self._job is not None:
                self.cpu_seconds = _windows_job_cpu_seconds(self._job)
                _windows().CloseHandle(self._job)
                self._job = None
        else:
            _pid, status, usage = os.wait4(self.process.pid, 0)
            code = self.process.returncode = os.waitstatus_to_exitcode(status)
            self.cpu_seconds = usage.ru_utime + usage.ru_stime
        return code

    def stop(self) -> None:
        """End the command and everything it started; quietly, if it has ended already."""
        try:
            if sys.platform != "win32":
                os.killpg(self.process.pid, signal.SIGTERM)
            elif self._job is not None:
                _windows().TerminateJobObject(self._job, 1)
            else:
                self.process.kill()
        except OSError:
            pass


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
        """Put the suspended process in a new job and let it run; the job, or None if it could
        not join one (the process runs unmeasured)."""
        kernel32 = _windows()
        ntdll = ctypes.WinDLL("ntdll")
        access = PROCESS_TERMINATE | PROCESS_SET_QUOTA | PROCESS_SUSPEND_RESUME
        handle = kernel32.OpenProcess(access, False, pid)  # noqa: FBT003 - Win32 BOOL
        if not handle:
            return None
        try:
            job = kernel32.CreateJobObjectW(None, None)
            if job and not kernel32.AssignProcessToJobObject(job, handle):
                kernel32.CloseHandle(job)
                job = None
            return int(job) if job else None
        finally:
            ntdll.NtResumeProcess(ctypes.c_void_p(handle))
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
