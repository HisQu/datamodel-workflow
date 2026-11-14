# /// dmw-tool
# format = "dmw-tool/1"
# item_id = "0192f0d2-7b1e-7c4d-9b1a-3f5e6d7c8bb2"
# name = "fake_python_tool"
# description = "A scripted Python tool for the connector's tests; the parameter behaviour picks what it does."
# runtime = "python"
# model_use = "none"
# ///
# /// script
# requires-python = ">=3.12"
# dependencies = []
#
# [tool.uv]
# exclude-newer = "2026-10-01T00:00:00Z"
# ///
# Copied into a run folder next to the SDK, so dmw_tool_sdk imports from there.
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

from dmw_tool_sdk import (
    derived_data,
    derived_work_folder,
    file_reference,
    input_file,
    model_folder,
    output_folder,
    read_request,
    sdk_version,
    write_result,
)

request = read_request()
parameters = request["parameters"]
behaviour = parameters["behaviour"]
run_folder = Path(os.environ["DMW_RUN_FOLDER"])


def attempt(action):
    try:
        action()
        return "allowed"
    except PermissionError as error:
        return "denied" if "DMW_ACCESS_DENIED" in str(error) else f"permission:{error}"
    except OSError as error:
        return f"os:{error.errno}"


def refused(action):
    try:
        action()
        return "allowed"
    except ValueError:
        return "refused"


if behaviour == "echo":
    write_result(
        {
            "echoed": request["inputs"],
            "tool": request["tool"],
            "environment": dict(os.environ),
            "sdk_version": sdk_version,
            "isolated": sys.flags.isolated,
        }
    )
elif behaviour == "probe_permissions":
    outside = parameters["outside_file"]
    write_result(
        {
            "read_outside": attempt(lambda: Path(outside).read_text(encoding="utf-8")),
            "write_outside_out": attempt(lambda: (run_folder / "planted.txt").write_text("x")),
            "write_outside_file": attempt(lambda: Path(outside + ".copy").write_text("x")),
            "list_outside": attempt(lambda: os.listdir(Path(outside).parent)),
            "child_process": attempt(lambda: subprocess.run([sys.executable, "--version"], check=False)),
            "network": attempt(lambda: socket.create_connection(("127.0.0.1", 9), timeout=1)),
            "write_in_out": attempt(lambda: (run_folder / "out" / "note.txt").write_text("x")),
        }
    )
elif behaviour == "read_outside":
    write_result({"text": Path(parameters["outside_file"]).read_text(encoding="utf-8")})
elif behaviour == "sleep":
    time.sleep(60)
elif behaviour == "reserve_without_using":
    # As PyTorch starts: a thread pool, and address space reserved far past the memory it uses.
    import mmap
    import threading

    # prot 0 is PROT_NONE, which the mmap module does not name: reserved, never usable.
    reserved = [] if sys.platform == "win32" else [mmap.mmap(-1, 4 << 30, flags=mmap.MAP_PRIVATE, prot=0)]
    release = threading.Event()
    pool = [threading.Thread(target=release.wait) for _ in range(64)]
    for thread in pool:
        thread.start()
    release.set()
    for thread in pool:
        thread.join()
    write_result({"threads": len(pool), "reserved_bytes": sum(len(mapping) for mapping in reserved)})
elif behaviour == "hold_memory_in_native_code":
    # Past the limit, then a native call that keeps the GIL: nothing in this interpreter runs.
    import ctypes

    sys.setswitchinterval(1000)
    kept = bytearray(512 * 1024 * 1024)
    ctypes.PyDLL(None).sleep(60)
elif behaviour == "exhaust_memory":
    kept = []
    while True:
        kept.append(bytearray(16 * 1024 * 1024))
elif behaviour == "workspace_file":
    copy = input_file("report")
    write_result({"value": request["inputs"]["report"], "text": copy.read_text(encoding="utf-8")})
elif behaviour == "upload":
    folder = output_folder("corpus")
    (folder / "documents.jsonl").write_text('{"key": "a", "text": "A fictional text."}\n', encoding="utf-8")
    write_result(
        {"corpus": {"documents": file_reference(folder / "documents.jsonl"), "document_count": 1, "segmentation": None}}
    )
elif behaviour == "derived_data":
    entry = derived_data(parameters["digest"]) / "data.txt"
    found = entry.read_text(encoding="utf-8") if entry.exists() else None
    entry.write_text(parameters["text"], encoding="utf-8")
    (derived_work_folder("fake-tool") / "state.txt").write_text("kept", encoding="utf-8")
    write_result(
        {
            "found": found,
            "model": (model_folder() / "fictional-model.txt").read_text(encoding="utf-8"),
            "write_models": attempt(lambda: (model_folder() / "planted.txt").write_text("x")),
            "bad_digest": refused(lambda: derived_data("../escape")),
        }
    )
elif behaviour == "temporary_file":
    import tempfile

    with tempfile.NamedTemporaryFile() as handle:
        handle.write(b"fictional")
        handle.flush()
        write_result({"written": True, "folder": tempfile.gettempdir()})
elif behaviour == "exit_code":
    sys.exit(3)
elif behaviour == "wait_for_connector":
    time.sleep(60)
