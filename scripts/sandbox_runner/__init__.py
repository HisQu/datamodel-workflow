"""`just sandbox`: disposable, seeded DMW stacks and headless walks as fleet jobs (README.md)."""

from typing import Final

# A hold step's answer to its session's request to end it (held.end_requests, session.asked_to_end).
ENDING: Final = b"ending\n"


class SandboxError(Exception):
    """A sandbox step failed, or could not run."""
