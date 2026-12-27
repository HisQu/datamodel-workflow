"""`just sandbox`: disposable, seeded DMW stacks and headless walks as fleet jobs (README.md)."""

from typing import Final

# What a held job's session asks on its control port, each after the job's id, and the answer to
# END (held.answer_request, session.asked); SEED's is one JSON line: the job's id, the seed's files.
END: Final = b"end"
SEED: Final = b"seed"
ENDING: Final = b"ending\n"


class SandboxError(Exception):
    """A sandbox step failed, or could not run."""
