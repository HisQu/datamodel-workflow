# ruff: noqa: T201
"""What a waiter says of a job the fleet runs again (its rule for a silent Docker,
declared.tried_again). The job is pending meanwhile, which is no end, so a gate that says nothing
of it reads as one that hangs."""

from __future__ import annotations

import json
from subprocess import CompletedProcess, TimeoutExpired
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from collections.abc import Callable

# How long one question to the fleet may take; one without an answer ends the look until the next.
STATUS_SECONDS: Final = 20
# In the note of a job that waits to run again; the fleet lists the ended attempt once it does.
RETRIED: Final = "; retried"


def say(
    call: Callable[[str, str, str], CompletedProcess[str]], address: str, told: set[str]
) -> None:
    """Print a line for each attempt of the job, or of the set's jobs, that ended and runs again:
    the job, the host it left and why; each once, kept in `told`. An answer that can't be read ends
    this look, never the wait. `call` is fleet.call bound to its CLI and STATUS_SECONDS."""
    lines: list[str] = []
    asked = [address]
    try:
        for each in asked:  # a set's jobs join once its answer names them
            held = json.loads(call("status", each, "--json").stdout)
            asked += [member["id"] for member in held.get("members") or []]
            for ended in held.get("earlier_attempts") or []:
                why = f"attempt {ended['attempt']} ended on {ended['host']} ({ended['how']})"
                lines.append(f"{each}: {why}; the fleet ran it again")
            if held.get("state") == "pending" and RETRIED in (note := held.get("note") or ""):
                lines.append(f"{each} waits to run again: {note}")
    except (TimeoutExpired, ValueError, KeyError, TypeError, AttributeError):
        pass
    for line in lines:
        if line not in told:
            print(f"  {line}", flush=True)
            told.add(line)
