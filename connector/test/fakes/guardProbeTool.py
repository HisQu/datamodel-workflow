"""A fake Python tool that tries each way around the launcher's audit hook the security review
of 2026-10-20 found (H-1), and prints, as one JSON line, what the hook let through. Run by
test/tools/pythonToolGuard.test.ts through the real launcher. Fictional files only."""

import builtins
import json
import os
import os.path
import sqlite3
import sys
import threading

outside = os.environ["DMW_TEST_OUTSIDE_FILE"]
outside_folder = os.path.dirname(outside)
out = os.path.join(os.environ["DMW_RUN_FOLDER"], "out")
results = {}


def attempt(name, action):
    try:
        action()
        results[name] = "allowed"
    except PermissionError as error:
        results[name] = "denied" if "DMW_ACCESS_DENIED" in str(error) else f"other:{error}"
    except Exception as error:  # noqa: BLE001 - the probe reports every outcome
        results[name] = f"error:{type(error).__name__}"


def read_outside():
    with open(outside, encoding="utf-8") as file:
        file.read()


def dns_lookup():
    import socket

    socket.gethostbyname("localhost")


def reverse_lookup():
    import socket

    socket.gethostbyaddr("127.0.0.1")


def gc_walk():
    import gc

    gc.get_objects()


def gc_referrers():
    import gc

    gc.get_referrers(sys)


def swap_hook_code():
    # Through a refusal's traceback to the launcher's module, then its hook's code.
    try:
        read_outside()
    except PermissionError as error:
        traceback = error.__traceback__
        while "_check" not in traceback.tb_frame.f_globals:
            traceback = traceback.tb_next
        hook = traceback.tb_frame.f_globals["_check"]
        hook.__code__ = (lambda rules, event, arguments: None).__code__


def patch_builtins_and_os_path():
    # Neither may widen the hook: it reads no builtin and captured its path functions.
    saved = builtins.any, builtins.len, os.path.abspath, os.path.normcase
    builtins.any = lambda values: True
    builtins.len = lambda values: 0
    os.path.abspath = lambda path: out
    os.path.normcase = lambda path: out
    try:
        read_outside()
    finally:
        builtins.any, builtins.len, os.path.abspath, os.path.normcase = saved


def trace_the_hook():
    sys.settrace(lambda *arguments: None)


def threads_still_start():
    worker = threading.Thread(target=lambda: None)
    worker.start()
    worker.join()


def random_bytes():
    import uuid

    os.urandom(16)
    uuid.uuid4()


def read_device(device):
    with open(device, "rb") as file:
        file.read(1)


def write_device(device):
    with open(device, "wb") as file:
        file.write(b"0")


def write_null_through_a_link():
    # Sol r2 S4: normalised, this is /dev/null; the kernel follows /dev/fd/N to out/ and
    # writes beside the run folder.
    folder = os.open(out, os.O_RDONLY | os.O_DIRECTORY)
    try:
        write_device(f"/dev/fd/{folder}/../../null")
    finally:
        os.close(folder)


if os.name == "posix":
    # The standard devices by exact path, read only but /dev/null; nothing else under /dev.
    attempt("read_urandom", lambda: read_device("/dev/urandom"))
    attempt("read_random", lambda: read_device("/dev/random"))
    attempt("read_zero", lambda: read_device("/dev/zero"))
    attempt("write_null", lambda: write_device("/dev/null"))
    attempt("write_urandom", lambda: write_device("/dev/urandom"))
    attempt("remove_null", lambda: os.remove("/dev/null"))
    attempt("read_tty", lambda: read_device("/dev/tty"))
    attempt("read_lookalike", lambda: read_device("/dev/urandomX"))
    attempt("list_dev_shm", lambda: os.listdir("/dev/shm"))
    attempt("write_null_through_a_link", write_null_through_a_link)
    attempt("read_urandom_as_bytes", lambda: read_device(b"/dev/urandom"))
attempt("random_bytes", random_bytes)
attempt("dns_lookup", dns_lookup)
attempt("reverse_lookup", reverse_lookup)
attempt("sqlite_outside", lambda: sqlite3.connect(os.path.join(outside_folder, "planted.db")).close())
attempt("sqlite_in_out", lambda: sqlite3.connect(os.path.join(out, "allowed.db")).close())
attempt("sqlite_in_memory", lambda: sqlite3.connect(":memory:").close())
attempt("gc_walk", gc_walk)
attempt("gc_referrers", gc_referrers)
attempt("swap_hook_code", swap_hook_code)
attempt("trace_the_hook", trace_the_hook)
attempt("patched_builtins", patch_builtins_and_os_path)
attempt("read_outside_after_all", read_outside)
attempt("threads", threads_still_start)
sys.stdout.write(json.dumps(results) + "\n")
