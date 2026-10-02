"""Translate record storage outages without leaking adapter details."""

from collections.abc import Iterator
from contextlib import contextmanager

from fastapi import HTTPException

from datamodel_workflow.http_errors import domain_errors
from datamodel_workflow.runtime.io_failures import STORAGE_FAILURES


@contextmanager
def record_errors() -> Iterator[None]:
    with domain_errors():
        try:
            yield
        except STORAGE_FAILURES:
            raise HTTPException(503, detail="Record storage is unavailable.") from None
