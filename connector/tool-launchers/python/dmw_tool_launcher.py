"""dmw_tool_launcher: starts a reviewed Python tool inside the limits of its run (processes.md
P-6). The connector runs `python -I -B -X utf8 dmw_tool_launcher.py <tool file>` in the
tool's locked environment, with an empty environment except the variables below.

Before the tool's first line runs, this file:

1. ends the process when the connector's end of stdin closes (CN-12);
2. caps memory and child processes: on Windows a job object limits the process's committed
   memory and allows no child process; elsewhere this file first runs as the tool's
   supervising parent, which ends the tool past its limit on resident memory (`_supervise`),
   never on address space (#208); on macOS `RLIMIT_NPROC` allows no new process;
3. installs an audit hook (PEP 578) that refuses, by declaration, what the run was not
   granted: reading outside the run folder, the tool's environment and an opted-in
   workspace; writing outside `out/` (and a workspace opted in for writing), SQLite files
   included; starting processes; opening network sockets and DNS lookups; and the
   introspection that would let the tool reach or rewrite the hook itself.

The hook keeps nothing the tool can change: it is a method bound to an exact tuple of
frozen rules and the interpreter's own C functions, and it reads no module global,
builtin or closure cell. Patching `builtins`, `os.path` or this module, or finding the hook
through a traceback, changes nothing it checks; `gc` walks, tracing and swapping a
function's code are refused.

Honest limits: Python has no permission model like Node's. The audit hook is defence in
depth for reviewed code, not a sandbox: native code (extension modules, `ctypes`, which
common wheels such as pypdfium2 and torch need) and crafted bytecode can go around it,
links are not resolved, and checking whether a path exists raises no event. Review, and the
PC owner's consent to each tool version, stay the boundary (ADR-0015, connector.md). The
job object is enforced by Windows; on Linux and macOS the supervising parent enforces the
memory limit from outside the tool's interpreter; on Linux nothing at OS level stops a child
process, because `RLIMIT_NPROC` counts threads there too.

    DMW_RUN_FOLDER               the run folder
    DMW_MEMORY_LIMIT_MEGABYTES   the run's memory limit
    DMW_READ_PATHS               JSON list of folders the tool may read besides Python's own
    DMW_WRITE_PATHS              JSON list of folders the tool may write
"""

from __future__ import annotations

import asyncio  # noqa: F401 - types.coroutine sets __code__ on import, before the guard.
import json
import os
import runpy
import signal
import sys
import threading
import time
import types
from collections.abc import Callable
from typing import Final

ACCESS_DENIED_MARKER: Final = "DMW_ACCESS_DENIED"
"""In every refusal's message, so the connector reports `access_denied`."""
TOOL_REFUSAL_MARKER: Final = "DMW_TOOL_REFUSAL: "  # the one stderr line the Run sees (E13)
CONNECTOR_GONE_EXIT_CODE: Final = 70
MEMORY_LIMIT_EXIT_CODE: Final = 71
MEMORY_UNCHECKED_EXIT_CODE: Final = 72
MEMORY_CHECK_SECONDS: Final = 0.05
ENDING_SECONDS: Final = 2.0
"""How long a child whose memory reading failed may take to end before it counts as unchecked."""
TOOL_PROCESS_FLAG: Final = "--tool-process"  # this process is the tool's, under its supervisor
_MAXRSS_BYTES: Final = 1 if sys.platform == "darwin" else 1024
"""`ru_maxrss` is in bytes on macOS and in KiB on Linux."""
_WRITE_FLAGS: Final = os.O_WRONLY | os.O_RDWR | os.O_APPEND | os.O_CREAT | os.O_TRUNC
_DENIED_EVENTS: Final = {
    "starting a process": (
        "subprocess.Popen", "os.system", "os.exec", "os.spawn", "os.posix_spawn", "os.startfile",
        "os.fork", "os.forkpty", "_winapi.CreateProcess", "pty.spawn",
    ),
    "network access": (
        "socket.connect", "socket.bind", "socket.sendto", "socket.sendmsg", "socket.getaddrinfo",
        "socket.gethostbyname", "socket.gethostbyname_ex", "socket.gethostbyaddr", "socket.getnameinfo",
    ),
    "reaching the guard": (
        "gc.get_objects", "gc.get_referrers", "gc.get_referents", "sys._current_frames",
        "sys._current_exceptions", "sys.settrace", "sys.setprofile", "sys._settraceallthreads",
        "sys._setprofileallthreads", "sys.monitoring.register_callback",
    ),
    "loading native code into SQLite": ("sqlite3.enable_load_extension", "sqlite3.load_extension"),
}
"""What the run is never granted, by audit event."""
_GUARDED_FUNCTION_ATTRIBUTES: Final = frozenset({"__code__"})
"""Setting it swaps what a function does (`object.__setattr__`), the hook's own included.
Defaults stay settable: the standard library sets them (`namedtuple`), and the hook's
functions have none."""
_READ_EVENTS: Final = frozenset({"os.listdir", "os.scandir"})
_ONE_PATH_WRITE_EVENTS: Final = frozenset(
    {"os.mkdir", "os.remove", "os.rmdir", "os.truncate", "os.chmod", "os.utime", "shutil.rmtree"}
)
_TWO_PATH_WRITE_EVENTS: Final = frozenset(
    {"os.rename", "os.link", "os.symlink", "shutil.copyfile", "shutil.copytree", "shutil.move"}
)
"""Events that write their first two path arguments: source and target."""
_SQLITE_IN_MEMORY: Final = frozenset({":memory:", ""})
_STANDARD_DEVICES: Final = (
    ("/dev/null", True),
    ("/dev/zero", False),
    ("/dev/random", False),
    ("/dev/urandom", False),
)
"""The devices every sandbox gives a process (Docker's defaults, bubblewrap's `--dev`) and,
on POSIX, nothing else under /dev: they hold no user data, and Python reads randomness from
them when `getrandom()` is unusable. Each by its exact path, as a `str` spelled exactly so
(a normalised `/dev/fd/N/../../null` would write where the link leads), with whether it may
be written (only /dev/null)."""


def main() -> None:
    limit_bytes = int(os.environ["DMW_MEMORY_LIMIT_MEGABYTES"]) * 1024 * 1024
    if sys.platform != "win32" and sys.argv[1] != TOOL_PROCESS_FLAG:
        sys.exit(_supervise(sys.argv[1], limit_bytes))
    tool_file = sys.argv[-1]
    run_folder = os.environ["DMW_RUN_FOLDER"]
    _end_when_the_connector_goes()
    if sys.platform == "win32":
        _limit_with_a_job_object(limit_bytes)
    _refuse_new_processes()
    granted_reads = json.loads(os.environ["DMW_READ_PATHS"])
    granted_writes = json.loads(os.environ["DMW_WRITE_PATHS"])
    python_folders = {sys.prefix, sys.base_prefix, sys.exec_prefix, sys.base_exec_prefix}
    sys.path.insert(0, run_folder)
    sys.argv = [tool_file]
    sys.addaudithook(
        guard(reads=[*granted_reads, *granted_writes, run_folder, *python_folders], writes=granted_writes)
    )
    try:
        runpy.run_path(tool_file, run_name="__main__")
    except SystemExit as exit_request:  # SystemExit(message): the tool's own refusal
        if not isinstance(exit_request.code, str):
            raise
        sys.stderr.write(f"{TOOL_REFUSAL_MARKER}{' '.join(exit_request.code.split())}\n")
        sys.exit(1)


def _end_when_the_connector_goes() -> None:
    # The raw descriptor, not sys.stdin: a daemon thread blocked in a buffered read holds
    # the buffer's lock, and the interpreter then cannot shut down cleanly.
    descriptor = sys.stdin.fileno()
    if sys.platform == "win32":
        _watch_windows_pipe(descriptor)
        return

    def watch() -> None:
        try:
            while os.read(descriptor, 65536):
                pass
        finally:
            os._exit(CONNECTOR_GONE_EXIT_CODE)

    threading.Thread(target=watch, name="dmw-connector-watch", daemon=True).start()


def _watch_windows_pipe(descriptor: int) -> None:
    """Never block in the Windows CRT's read: it holds the stdin file lock while
    waiting. Numeric DLL initialisation also needs CRT file locks, so importing numpy
    deadlocks against that read. Peek first, then read only bytes already available."""
    import ctypes  # noqa: PLC0415 - Windows only
    import msvcrt  # noqa: PLC0415
    from ctypes import wintypes  # noqa: PLC0415

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    peek = kernel32.PeekNamedPipe
    peek.argtypes = [
        wintypes.HANDLE,
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.c_void_p,
        ctypes.POINTER(wintypes.DWORD),
        ctypes.c_void_p,
    ]
    peek.restype = wintypes.BOOL
    handle = msvcrt.get_osfhandle(descriptor)
    pause = threading.Event()

    def watch() -> None:
        available = wintypes.DWORD()
        while peek(handle, None, 0, None, ctypes.byref(available), None):
            if available.value:
                os.read(descriptor, min(available.value, 65536))
            pause.wait(0.1)
        os._exit(CONNECTOR_GONE_EXIT_CODE)

    threading.Thread(target=watch, name="dmw-connector-watch", daemon=True).start()


def _supervise(tool_file: str, limit_bytes: int) -> int:
    """Linux and macOS: runs the tool in a child interpreter (this file, `TOOL_PROCESS_FLAG`)
    and reads the child's memory from outside it every `MEMORY_CHECK_SECONDS`, and its peak
    from `wait4` at its end, so neither the tool nor a native call holding its GIL holds the
    check up. Past the limit the child is killed with Python's word for it on stderr
    (`memory_exhausted`). The check at the start proves this PC can report memory, so a child
    whose reading fails later is ending (on Linux `VmHWM` goes before `wait4` can reap it): it
    has `ENDING_SECONDS` to end; still alive then, it is killed as unchecked, so no tool runs
    longer than that without its limit. Returns the exit code to end with."""
    unchecked = b"The memory limit cannot be checked on this PC, so the tool was stopped.\n"
    try:
        _resident_bytes_reader(os.getpid())()
    except (OSError, ValueError):
        os.write(2, unchecked)
        return MEMORY_UNCHECKED_EXIT_CODE
    argv = [sys.executable, "-I", "-B", "-X", "utf8", os.path.abspath(__file__), TOOL_PROCESS_FLAG, tool_file]
    child = os.posix_spawn(sys.executable, argv, os.environ)
    reader: Callable[[], int] | None = None
    over = killed = False
    unreadable_since: float | None = None
    while not over and (unreadable_since is None or time.monotonic() - unreadable_since < ENDING_SECONDS):
        time.sleep(MEMORY_CHECK_SECONDS)
        ended, status, usage = os.wait4(child, os.WNOHANG)
        if ended:
            break
        try:
            reader = reader or _resident_bytes_reader(child)
            over, unreadable_since = reader() > limit_bytes, None
        except (OSError, ValueError):
            if unreadable_since is None:
                unreadable_since = time.monotonic()
    else:  # over, or unreadable and alive past ENDING_SECONDS: signalled, its status and peak read as it is reaped
        os.kill(child, signal.SIGKILL)
        status, usage = os.wait4(child, 0)[1:]
        # A child that ended on its own after the last look keeps its own status.
        killed = os.WIFSIGNALED(status) and os.WTERMSIG(status) == signal.SIGKILL
    if over or usage.ru_maxrss * _MAXRSS_BYTES > limit_bytes:
        os.write(2, f"MemoryError: the tool used more than its memory limit of {limit_bytes >> 20} MB and was stopped.\n".encode())
        return MEMORY_LIMIT_EXIT_CODE
    if killed:
        os.write(2, unchecked)
        return MEMORY_UNCHECKED_EXIT_CODE
    code = os.waitstatus_to_exitcode(status)
    return code if code >= 0 else 128 - code


def _resident_bytes_reader(process: int) -> Callable[[], int]:
    """A reader of a process's resident memory in bytes, raising where this PC cannot report
    it: on Linux its peak (`VmHWM`), on macOS what it holds now (`ri_phys_footprint`)."""
    if sys.platform == "darwin":
        import ctypes  # noqa: PLC0415 - macOS only

        libproc = ctypes.CDLL("/usr/lib/libproc.dylib", use_errno=True)
        info = (ctypes.c_uint64 * 16)()  # rusage_info_v0: a 16-byte UUID, then 12 counters

        def footprint() -> int:
            if libproc.proc_pid_rusage(process, 0, info) != 0:
                raise OSError(ctypes.get_errno(), "proc_pid_rusage")
            return info[9]  # ri_phys_footprint

        return footprint
    status = os.open(f"/proc/{process}/status", os.O_RDONLY)

    def peak() -> int:
        text = os.pread(status, 8192, 0)
        start = text.index(b"VmHWM:") + 6
        return int(text[start : text.index(b"kB", start)]) * 1024

    return peak


def _refuse_new_processes() -> None:
    """macOS: no new process for this user from here on (`RLIMIT_NPROC` 0). Windows does
    this in the job object. Linux counts threads against the same limit, so setting it
    there would stop the thread pools of numeric libraries; the audit hook stays alone."""
    if sys.platform != "darwin":
        return
    import resource  # noqa: PLC0415 - POSIX only

    resource.setrlimit(resource.RLIMIT_NPROC, (0, 0))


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


def guard(*, reads: list[str], writes: list[str]) -> types.MethodType:
    """The audit hook: `_check` bound to its rules, every part immutable."""
    paths = _path_primitives()
    denied = tuple(
        (frozenset(events), f"{ACCESS_DENIED_MARKER}: the run was not granted {what} ")
        for what, events in _DENIED_EVENTS.items()
    )
    devices = () if sys.platform == "win32" else _STANDARD_DEVICES
    rules = (
        denied,
        _GUARDED_FUNCTION_ATTRIBUTES,
        _READ_EVENTS,
        _ONE_PATH_WRITE_EVENTS,
        _TWO_PATH_WRITE_EVENTS,
        _SQLITE_IN_MEMORY,
        tuple(_root(paths, path) for path in reads),
        tuple(_root(paths, path) for path in writes),
        tuple(device for device, _writable in devices),
        tuple(device for device, writable in devices if writable),
        paths,
        _location,
        os.sep,
        _WRITE_FLAGS,
        f"{ACCESS_DENIED_MARKER}: the run was not granted ",
        PermissionError,
        type,
        str,
        int,
        str.startswith,
    )
    return types.MethodType(_check, rules)


def _path_primitives() -> tuple[object, ...]:
    """The C functions `_location` uses, captured now, so later patches of `os`, `os.path`
    or `builtins` do not reach the hook: (exact type, `str`, `bytes`, the path decoder and
    its arguments, the full-path function, the current folder or `None` where the
    full-path function resolves it, the normaliser, the case folding or `None`)."""
    if sys.platform == "win32":
        import nt  # noqa: PLC0415 - Windows only

        return (type, str, bytes, bytes.decode, "utf-8", "surrogatepass", nt._getfullpathname, None, str.__str__, str.lower)
    import posix  # noqa: PLC0415 - POSIX only
    import posixpath  # noqa: PLC0415

    # Python 3.12 and later normalise in C; older ones fall back to posixpath's Python code.
    normalise = getattr(posix, "_path_normpath", posixpath.normpath)
    encoding, errors = sys.getfilesystemencoding(), sys.getfilesystemencodeerrors()
    return (type, str, bytes, bytes.decode, encoding, errors, str.__str__, posix.getcwd, normalise, None)


def _root(paths: tuple[object, ...], path: str) -> str:
    """A granted folder as `_location` gives it, without a trailing separator (Windows'
    full-path function keeps one), so that `root + separator` prefixes what is inside."""
    location = _location(paths, path)
    if location is None:
        message = f"A granted path is not text: {path!r}"
        raise TypeError(message)
    trimmed = location.rstrip(os.sep)
    return trimmed if os.path.splitdrive(trimmed)[1] else location


def _location(paths, path):  # type: ignore[no-untyped-def]  # noqa: ANN001, ANN202 - see below
    """`path` absolute, normalised and case-folded as the platform compares paths, or
    `None` for anything but an exact `str` or `bytes`, whose conversion would run the
    caller's code inside the hook. Reads only its arguments: no global, builtin or cell."""
    exact_type, text, data, decode, encoding, errors, full_path, current_folder, normalise, fold_case = paths
    kind = exact_type(path)
    if kind is data:
        path = decode(path, encoding, errors)
    elif kind is not text:
        return None
    if current_folder is not None and path[:1] != "/":
        path = current_folder() + "/" + path
    location = normalise(full_path(path))
    return location if fold_case is None else fold_case(location)


def _check(rules, event, arguments):  # type: ignore[no-untyped-def]  # noqa: ANN001, ANN202, C901, PLR0912 - see below
    """The audit hook's body. It reads only `rules`, an exact tuple made before the tool's
    first line, and its arguments; no module global, builtin or closure cell. Everything it
    calls is a C function or `_location`, whose code cannot be swapped (`__code__` is
    refused); not even `len`. Never calls the tool's code: a path that is not exact text
    is refused, or, for `shutil`'s Python-level events, left to the `os` and `open` events
    beneath them."""
    (
        denied,
        guarded_attributes,
        read_events,
        one_path_writes,
        two_path_writes,
        sqlite_in_memory,
        reads,
        writes,
        device_reads,
        device_writes,
        paths,
        location_of,
        separator,
        write_flags,
        refusal,
        refuse,
        exact_type,
        text,
        integer,
        starts_with,
    ) = rules
    for events, message in denied:
        if event in events:
            raise refuse(message + "(" + event + ").")
    if event == "object.__setattr__":
        name = (*arguments, None, None)[1]
        if exact_type(name) is text and name in guarded_attributes:
            raise refuse(refusal + "changing a function's code (" + name + ").")
        return
    checked = ()
    write = True
    if event == "open":
        if not arguments:
            return
        mode, flags = (*arguments, None, None)[1:3]
        write = (exact_type(mode) is text and ("w" in mode or "a" in mode or "x" in mode or "+" in mode)) or (
            exact_type(flags) is integer and flags & write_flags != 0
        )
        if exact_type(arguments[0]) is integer:
            return  # a file descriptor: opened before, under these rules
        checked = (arguments[0],)
    elif event in read_events:
        write = False
        checked = arguments[:1]
    elif event in one_path_writes:
        checked = arguments[:1]
    elif event in two_path_writes:
        checked = arguments[:2]
    elif event == "sqlite3.connect":
        if arguments and exact_type(arguments[0]) is text and arguments[0] in sqlite_in_memory:
            return
        checked = arguments[:1]
    else:
        return
    allowed = writes if write else reads
    for path in checked:
        if exact_type(path) is integer:
            continue  # a file descriptor: opened before, under these rules
        location = location_of(paths, path)
        if location is None:
            if event.startswith("shutil."):
                continue
            raise refuse(refusal + "a path that is not text (" + event + ").")
        if event == "open" and exact_type(path) is text and path in (device_writes if write else device_reads):
            continue  # a standard device, spelled exactly; see `_STANDARD_DEVICES`
        inside = False
        for root in allowed:
            if location == root or starts_with(location, root + separator):
                inside = True
                break
        if not inside:
            what = "writing " if write else "reading "
            raise refuse(refusal + what + location + " (" + event + ").")


if __name__ == "__main__":
    main()
