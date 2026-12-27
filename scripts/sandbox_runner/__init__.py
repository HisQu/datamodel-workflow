"""`just sandbox`: disposable, seeded DMW stacks and headless walks as fleet jobs (README.md)."""

from typing import Final

# What a held job's session asks on its control port, each after the run's key, and the answer to
# END (held.control_requests, session.asked); SEED is answered with the seed's files, one JSON line.
END: Final = b"end"
SEED: Final = b"seed"
ENDING: Final = b"ending\n"


class SandboxError(Exception):
    """A sandbox step failed, or could not run."""
