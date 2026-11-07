"""The client's idempotency key, as request bodies of several route packages take it: a retry
with the same key returns the first result. Outside the route packages, so none imports
another's routes."""

from typing import Annotated

from pydantic import StringConstraints

ClientKey = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_.:-]{1,100}$")]
"""The client's idempotency key: a retry with the same key returns the first result."""
